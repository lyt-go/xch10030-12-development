"""数字化素材科研授权工作台：领域规则全量测试（标准库 unittest，无需第三方依赖）。

运行：cd backend && .venv/bin/python /workspace/tests/test_authorization.py
每用例重建临时 WORKBENCH_DB，避免与运行库互相污染。
"""
from __future__ import annotations

import os
import tempfile
import unittest

_TMP = tempfile.mkdtemp(prefix="auth-test-")
os.environ["WORKBENCH_DB"] = os.path.join(_TMP, "test.sqlite3")

from app.services.authorization import constants as C  # noqa: E402
from app.services.authorization import repository as repo  # noqa: E402
from app.services.authorization.engine import engine  # noqa: E402
from app.store import store  # noqa: E402


def fresh_db() -> None:
    if os.path.exists(store.path):
        os.remove(store.path)
    store.__init__()
    # 清空授权工作台种子数据，每个用例从空白授权台账开始
    with store.edit_many(C.BATCH_MODULE) as snapshots:
        for module in C.AUTH_MODULES:
            snapshots[module] = []


def setup_chain(*, restricted_main_only: bool = False) -> None:
    """标准授权链：授权单 KY-T-001 覆盖 M1/M2/M3，M1、M2 各一张低清授权书。"""
    entry, problems = engine.create_form({
        "授权单号": "KY-T-001", "数字化项目": "DIGI-T-1", "关联藏品": "ARTI-T-1",
        "素材范围": "M1,M2,M3", "科研用途": "书画病害科研",
        "许可刊物": "主刊,副刊",
    })
    assert not problems, problems
    engine.activate_form(entry["id"])
    for code, material in [("YS-T-01", "M1"), ("YS-T-02", "M2")]:
        entry, problems = engine.create_license({
            "授权书编号": code, "授权单号": "KY-T-001", "素材编号": material,
            "素材层级": C.DERIVATIVE, "授权用途": "学术论文配图",
            "授权内容": material, "许可刊物": "主刊,副刊",
        })
        assert not problems, problems


def manuscript_values(code: str, journal: str, material: str = "M1", *,
                      confirmed: bool = False, credential: str = "",
                      use: str = "学术论文配图", content: str | None = None,
                      issue: str = "2026年第12期") -> dict:
    return {
        "稿件编号": code, "刊物": journal, "期号": issue,
        "素材编号": material, "申请用途": use,
        "申请内容": content if content is not None else material,
        "凭据编号": credential, "确认材料齐备": confirmed,
    }


class SeparateAuthorizationTests(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_master_never_licensed_outward(self):
        # 母版/衍生件分开授权：衍生授权书拒绝母版层级
        setup_chain()
        entry, problems = engine.create_license({
            "授权书编号": "YS-BAD", "授权单号": "KY-T-001", "素材编号": "M1",
            "素材层级": C.MASTER, "授权用途": "学术论文配图",
            "授权内容": "M1", "许可刊物": "主刊",
        })
        self.assertIsNone(entry)
        self.assertIn("母版不向外开放", "".join(problems))

    def test_license_must_stay_inside_form_scope(self):
        # 授权书只能覆盖授权单标明的具体素材范围
        setup_chain()
        _, problems = engine.create_license({
            "授权书编号": "YS-OUT", "授权单号": "KY-T-001", "素材编号": "M9",
            "素材层级": C.DERIVATIVE, "授权用途": "学术论文配图",
            "授权内容": "M9", "许可刊物": "主刊,副刊",
        })
        self.assertTrue(problems)

    def test_draft_form_cannot_issue_license(self):
        entry, problems = engine.create_form({
            "授权单号": "KY-DRAFT", "数字化项目": "D", "关联藏品": "A",
            "素材范围": "M1", "科研用途": "科研", "许可刊物": "主刊",
        })
        self.assertFalse(problems)
        _, problems = engine.create_license({
            "授权书编号": "YS-X", "授权单号": "KY-DRAFT", "素材编号": "M1",
            "素材层级": C.DERIVATIVE, "授权用途": "科研",
            "授权内容": "M1", "许可刊物": "主刊",
        })
        self.assertIn("尚未生效", "".join(problems))


class WithdrawalTests(unittest.TestCase):
    def setUp(self):
        fresh_db()
        setup_chain()

    def test_withdrawal_only_invalidates_covered_material(self):
        # 母版撤回后，范围外低清单独授权仍有效
        record, problems = engine.record_withdrawal({
            "撤回单号": "CH-T-1", "数字化项目": "DIGI-T-1", "覆盖素材": "M2",
        })
        self.assertFalse(problems)
        self.assertEqual(record["失效授权书"], ["YS-T-02"])
        m1 = next(r for r in repo.rows(C.LICENSE_MODULE) if r["授权书编号"] == "YS-T-01")
        m2 = next(r for r in repo.rows(C.LICENSE_MODULE) if r["授权书编号"] == "YS-T-02")
        self.assertEqual(m1["状态"], C.LICENSE_ACTIVE)
        self.assertEqual(m2["状态"], C.LICENSE_INVALID)

    def test_pending_manuscript_on_withdrawn_material_cannot_publish(self):
        # 撤回确实涉及所选衍生素材：待确认稿不能在没有有效授权时办成已发表
        engine.record_withdrawal({
            "撤回单号": "CH-T-2", "数字化项目": "DIGI-T-1", "覆盖素材": "M2",
        })
        entry, problems = engine.submit_manuscript(
            manuscript_values("GAO-W1", "副刊", "M2", confirmed=True))
        self.assertFalse(problems)
        self.assertEqual(entry["处理结果"], C.MS_CANNOT_USE)
        self.assertEqual(entry["原因码"], C.REASON_WITHDRAWN)
        # 即便再走一次确认动作，也不能刊出
        again, message = engine.confirm_manuscript(entry["id"], "副刊确认到达")
        self.assertNotEqual(again["状态"], C.MS_PUBLISHED)
        self.assertEqual(again["处理结果"], C.MS_CANNOT_USE)
        self.assertIn("不得无授权发表", message)

    def test_credential_rejected_after_license_invalidated(self):
        engine.record_withdrawal({
            "撤回单号": "CH-T-3", "数字化项目": "DIGI-T-1", "覆盖素材": "M2",
        })
        _, problems = engine.issue_credential({
            "凭据编号": "QJ-BAD", "授权书编号": "YS-T-02", "素材编号": "M2",
            "持有刊物": "主刊", "持有编辑": "甲",
        })
        self.assertIn("授权书已失效", "".join(problems))


class LicenseScopeEnforcementTests(unittest.TestCase):
    def setUp(self):
        fresh_db()
        setup_chain()

    def test_use_outside_license_rejected(self):
        # 衍生件授权只能允许授权书列出的用途
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-U1", "主刊", use="商业海报"))
        self.assertEqual(entry["处理结果"], C.MS_CANNOT_USE)
        self.assertEqual(entry["原因码"], C.REASON_LICENSE_SCOPE_USE)

    def test_journal_outside_allowed_list_rejected(self):
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-J1", "网络期刊"))
        self.assertEqual(entry["原因码"], C.REASON_JOURNAL_NOT_ALLOWED)

    def test_journal_not_in_license_list_rejected(self):
        # 授权书只许可主刊时，副刊申请被拒
        entry, problems = engine.create_license({
            "授权书编号": "YS-MAIN", "授权单号": "KY-T-001", "素材编号": "M3",
            "素材层级": C.DERIVATIVE, "授权用途": "学术论文配图",
            "授权内容": "M3", "许可刊物": "主刊",
        })
        self.assertFalse(problems)
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-J2", "副刊", material="M3", content="M3"))
        self.assertEqual(entry["原因码"], C.REASON_JOURNAL_NOT_ALLOWED)

    def test_no_license_at_all_rejected(self):
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-N1", "主刊", material="M3", content="M3"))
        self.assertEqual(entry["原因码"], C.REASON_NO_LICENSE)


class WaitingConfirmPublishTests(unittest.TestCase):
    def setUp(self):
        fresh_db()
        setup_chain()

    def test_waiting_then_confirm_publishes_and_freezes_basis(self):
        # 清样在途 → 等待；回传确认后凭科研授权单核对，正式用图并固化独立授权依据
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-C1", "主刊", confirmed=False))
        self.assertEqual(entry["处理结果"], C.MS_WAITING)
        confirmed, message = engine.confirm_manuscript(entry["id"], "迟到清样确认到达")
        self.assertEqual(confirmed["状态"], C.MS_PUBLISHED)
        self.assertIn("授权依据已固化", message)
        basis = engine.manuscript_basis(entry["id"])
        self.assertTrue(basis["依据可查"])
        self.assertEqual(basis["授权依据"]["授权书编号"], "YS-T-01")
        self.assertEqual(basis["授权依据"]["刊物"], "主刊")

    def test_historical_published_keeps_authorization_after_withdrawal(self):
        # 旧稿保留原授权：发表后再撤回，已发表稿件的独立授权依据仍可查
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-C2", "主刊", confirmed=True))
        engine.confirm_manuscript(entry["id"])
        engine.record_withdrawal({
            "撤回单号": "CH-T-9", "数字化项目": "DIGI-T-1", "覆盖素材": "M1",
        })
        basis = engine.manuscript_basis(entry["id"])
        self.assertEqual(basis["状态"], C.MS_PUBLISHED)
        self.assertTrue(basis["依据可查"])
        self.assertEqual(basis["授权依据"]["授权书编号"], "YS-T-01")


class DebutArbitrationTests(unittest.TestCase):
    def setUp(self):
        fresh_db()
        setup_chain()
        # 主刊编辑持有馆方已发出的原低清取件凭据
        _, problems = engine.issue_credential({
            "凭据编号": "QJ-T-01", "授权书编号": "YS-T-01", "素材编号": "M1",
            "持有刊物": "主刊", "持有编辑": "主刊编辑周岚",
        })
        assert not problems, problems

    def test_simultaneous_batch_arbitrates_single_debut(self):
        # 主刊回传清样与副刊确认同时提交：同素材只能在一刊首发，持凭据的主刊胜出
        batch, problems = engine.submit_batch("PC-T-1", [
            manuscript_values("GAO-MAIN", "主刊", confirmed=True, credential="QJ-T-01"),
            manuscript_values("GAO-SUPP", "副刊", confirmed=True,
                              issue="2026年第4辑"),
        ])
        self.assertFalse(problems)
        self.assertEqual(len(batch["仲裁记录"]), 1)
        by_code = {row["稿件编号"]: row for row in repo.rows(C.MANUSCRIPT_MODULE)}
        self.assertEqual(by_code["GAO-MAIN"]["状态"], C.MS_PUBLISHED)
        self.assertEqual(by_code["GAO-MAIN"]["首发刊物"], "主刊")
        self.assertEqual(by_code["GAO-SUPP"]["处理结果"], C.MS_CANNOT_USE)
        self.assertEqual(by_code["GAO-SUPP"]["原因码"], C.REASON_DEBUT_LOST_ARBITRATION)

    def test_debut_slot_blocks_later_manuscript(self):
        engine.submit_batch("PC-T-2", [
            manuscript_values("GAO-MAIN", "主刊", confirmed=True, credential="QJ-T-01"),
        ])
        later, _ = engine.submit_manuscript(
            manuscript_values("GAO-LATE", "副刊", confirmed=True, issue="2026年第4辑"))
        self.assertEqual(later["原因码"], C.REASON_DEBUT_TAKEN)

    def test_duplicate_same_journal_application_merged(self):
        # 重复办同一刊的申请：同刊同素材只办一件
        batch, problems = engine.submit_batch("PC-T-3", [
            manuscript_values("GAO-D1", "主刊", confirmed=True, credential="QJ-T-01"),
            manuscript_values("GAO-D2", "主刊", confirmed=True, credential="QJ-T-01"),
        ])
        self.assertFalse(problems)
        self.assertEqual(len(batch["重复合并"]), 1)
        dup = next(r for r in repo.rows(C.MANUSCRIPT_MODULE) if r["稿件编号"] == "GAO-D2")
        self.assertEqual(dup["原因码"], C.REASON_DUPLICATE_BATCH)

    def test_journal_issue_decision_is_traceable(self):
        # 副刊也要查到它那一期的实际决定
        engine.submit_batch("PC-T-4", [
            manuscript_values("GAO-MAIN", "主刊", confirmed=True, credential="QJ-T-01"),
            manuscript_values("GAO-SUPP", "副刊", confirmed=True, issue="2026年第4辑"),
        ])
        decisions = engine.journal_decisions("副刊", "2026年第4辑")
        self.assertEqual(decisions["稿件数"], 1)
        self.assertEqual(decisions["决定明细"][0]["处理结果"], C.MS_CANNOT_USE)
        self.assertTrue(decisions["决定明细"][0]["原因说明"])


class CredentialReceiptTests(unittest.TestCase):
    def setUp(self):
        fresh_db()
        setup_chain()
        entry, problems = engine.issue_credential({
            "凭据编号": "QJ-T-09", "授权书编号": "YS-T-01", "素材编号": "M1",
            "持有刊物": "主刊", "持有编辑": "主刊编辑周岚",
        })
        assert not problems, problems
        self.credential_id = entry["id"]

    def test_suspension_issues_explicit_receipt_and_keeps_trace(self):
        # 凭据不可继续办理时须拿到明确回执，凭据本身仍供查回
        credential, message = engine.suspend_credential(self.credential_id, "停办")
        self.assertEqual(credential["状态"], C.CREDENTIAL_SUSPENDED)
        self.assertTrue(credential["回执编号"])
        self.assertIn("回执", message)
        trace = engine.credential_trace(self.credential_id)
        self.assertTrue(trace["可供查回"])
        self.assertEqual(trace["回执"]["状态"], C.RECEIPT_ISSUED)
        self.assertEqual(trace["回执"]["停用原因"], "停办")
        # 重复停用幂等，不重复出回执
        receipt_count = len(repo.rows(C.RECEIPT_MODULE))
        engine.suspend_credential(self.credential_id, "再次停办")
        self.assertEqual(len(repo.rows(C.RECEIPT_MODULE)), receipt_count)

    def test_manuscript_rejection_suspends_held_credential(self):
        # 持凭据稿件被判定不能用图时，凭据自动停用并出回执
        entry, _ = engine.submit_manuscript(
            manuscript_values("GAO-R1", "主刊", credential="QJ-T-09", confirmed=True))
        # 先让另一刊占用首发，制造不能用图
        engine.submit_batch("PC-T-5", [
            manuscript_values("GAO-OTHER", "副刊", material="M1", confirmed=True,
                              issue="2026年第4辑"),
        ])
        # 上面 GAO-R1 登记时首发位尚未占用，会进入等待/可发表；改为撤回场景验证联动
        engine.record_withdrawal({
            "撤回单号": "CH-T-10", "数字化项目": "DIGI-T-1", "覆盖素材": "M1",
        })
        confirmed, _ = engine.confirm_manuscript(entry["id"], "清样到达")
        self.assertEqual(confirmed["处理结果"], C.MS_CANNOT_USE)
        trace = engine.credential_trace(self.credential_id)
        self.assertEqual(trace["凭据"]["状态"], C.CREDENTIAL_SUSPENDED)
        self.assertIsNotNone(trace["回执"])


class TraceabilityTests(unittest.TestCase):
    def setUp(self):
        fresh_db()
        setup_chain()

    def test_material_authorization_view(self):
        engine.record_withdrawal({
            "撤回单号": "CH-T-20", "数字化项目": "DIGI-T-1", "覆盖素材": "M2",
        })
        view = engine.material_authorization("M2")
        self.assertTrue(view["撤回覆盖"])
        self.assertEqual(view["授权书"][0]["状态"], C.LICENSE_INVALID)
        view_m1 = engine.material_authorization("M1")
        self.assertFalse(view_m1["撤回覆盖"])
        self.assertEqual(view_m1["授权书"][0]["状态"], C.LICENSE_ACTIVE)

    def test_overview_counts_three_way_results(self):
        engine.submit_manuscript(manuscript_values("GAO-W", "主刊", confirmed=False))
        engine.submit_manuscript(manuscript_values("GAO-P", "副刊", material="M2", confirmed=True))
        engine.submit_manuscript(manuscript_values("GAO-X", "主刊", material="M3",
                                                   content="M3", confirmed=True))
        overview = engine.overview()
        self.assertEqual(overview["稿件"]["等待"], 1)
        self.assertEqual(overview["稿件"]["可发表"], 1)
        self.assertEqual(overview["稿件"]["本次不能用图"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
