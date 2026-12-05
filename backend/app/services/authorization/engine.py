"""授权规则引擎：母版/衍生件分开授权、撤回影响、首发位仲裁、发表核对与凭据回执。

所有写方法都在 repository.transaction() 多模块事务内执行，规则判断只依赖事务快照。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.services.authorization import constants as C
from app.services.authorization import repository as repo


def _today() -> str:
    return date.today().isoformat()


def _split(value: Any) -> list[str]:
    """授权范围字段支持列表或逗号/顿号分隔字符串，统一成去空白后的列表。"""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).replace("，", ",").replace("、", ",").replace(";", ",").replace("；", ",")
    return [part.strip() for part in text.split(",") if part.strip()]


class AuthorizationEngine:
    # ── 科研授权单 ────────────────────────────────────────────────────

    def create_form(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        required = ["授权单号", "数字化项目", "关联藏品", "素材范围", "科研用途", "许可刊物"]
        missing = [field for field in required if not str(values.get(field) or "").strip()]
        if missing:
            return None, missing
        journals = _split(values.get("许可刊物"))
        bad_journals = [j for j in journals if j not in C.ALLOWED_JOURNALS]
        if bad_journals:
            return None, [f"许可刊物仅支持主刊、副刊，收到：{'、'.join(bad_journals)}"]
        with repo.transaction():
            if any(row.get("授权单号") == values["授权单号"] for row in repo.rows(C.FORM_MODULE)):
                return None, [f"授权单号 {values['授权单号']} 已存在"]
            record = {
                "授权单号": values["授权单号"],
                "数字化项目": values["数字化项目"],
                "关联藏品": values["关联藏品"],
                "素材范围": _split(values.get("素材范围")),
                "科研用途": values["科研用途"],
                "使用课题": values.get("使用课题", ""),
                "许可刊物": journals,
                "母版开放范围": values.get("母版开放范围", "母版仅限馆内科研，不向外开放"),
                "签发日期": values.get("签发日期") or _today(),
                "状态": C.FORM_DRAFT,
                "pending": True,
                "abnormal": False,
                "流转记录": [f"{_today()} 登记草拟，素材范围逐项列明"],
            }
            return repo.insert(C.FORM_MODULE, record), []

    def activate_form(self, form_id: int) -> tuple[dict[str, Any] | None, str]:
        with repo.transaction():
            form = repo.find(C.FORM_MODULE, form_id)
            if form is None:
                return None, f"科研授权单 {form_id} 不存在"
            if form["状态"] != C.FORM_DRAFT:
                return None, f"授权单当前状态为{form['状态']}，不能重复签发"
            form["状态"] = C.FORM_ACTIVE
            form["pending"] = False
            form["流转记录"].append(f"{_today()} 授权单签发生效，母版仍仅限馆内科研")
            return form, "科研授权单已签发生效"

    def close_form(self, form_id: int) -> tuple[dict[str, Any] | None, str]:
        with repo.transaction():
            form = repo.find(C.FORM_MODULE, form_id)
            if form is None:
                return None, f"科研授权单 {form_id} 不存在"
            form["状态"] = C.FORM_CLOSED
            form["pending"] = False
            form["流转记录"].append(f"{_today()} 授权单关闭")
            return form, "科研授权单已关闭"

    # ── 低清衍生件授权书 ──────────────────────────────────────────────

    def create_license(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        required = ["授权书编号", "授权单号", "素材编号", "素材层级", "授权用途", "授权内容", "许可刊物"]
        missing = [field for field in required if not str(values.get(field) or "").strip()]
        if missing:
            return None, missing
        if values["素材层级"] != C.DERIVATIVE:
            # 母版不因此向外开放：衍生授权书只能覆盖低清衍生件
            return None, ["衍生授权书只能授予低清衍生件，馆内母版不向外开放"]
        with repo.transaction():
            form = next(
                (row for row in repo.rows(C.FORM_MODULE)
                 if row.get("授权单号") == values["授权单号"]),
                None,
            )
            if form is None:
                return None, [f"授权单号 {values['授权单号']} 不存在"]
            if form["状态"] != C.FORM_ACTIVE:
                return None, [f"授权单 {values['授权单号']} 尚未生效，不能签发衍生授权书"]
            if values["素材编号"] not in form["素材范围"]:
                return None, ["素材不在科研授权单标明的具体素材范围内"]
            journals = _split(values.get("许可刊物"))
            if any(j not in form["许可刊物"] for j in journals):
                return None, ["授权书刊物超出科研授权单许可刊物名单"]
            if any(row.get("授权书编号") == values["授权书编号"]
                   for row in repo.rows(C.LICENSE_MODULE)):
                return None, [f"授权书编号 {values['授权书编号']} 已存在"]
            record = {
                "授权书编号": values["授权书编号"],
                "授权单号": values["授权单号"],
                "素材编号": values["素材编号"],
                "素材名称": values.get("素材名称", ""),
                "素材层级": C.DERIVATIVE,
                "授权用途": _split(values.get("授权用途")),
                "授权内容": _split(values.get("授权内容")),
                "许可刊物": journals,
                "签发日期": values.get("签发日期") or _today(),
                "状态": C.LICENSE_ACTIVE,
                "失效原因": "",
                "失效日期": "",
                "pending": False,
                "abnormal": False,
            }
            return repo.insert(C.LICENSE_MODULE, record), []

    # ── 母版撤回 ──────────────────────────────────────────────────────

    def record_withdrawal(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        required = ["撤回单号", "数字化项目", "覆盖素材"]
        missing = [field for field in required if not str(values.get(field) or "").strip()]
        if missing:
            return None, missing
        with repo.transaction():
            if any(row.get("撤回单号") == values["撤回单号"]
                   for row in repo.rows(C.WITHDRAWAL_MODULE)):
                return None, [f"撤回单号 {values['撤回单号']} 已存在"]
            covered = _split(values.get("覆盖素材"))
            record = {
                "撤回单号": values["撤回单号"],
                "数字化项目": values["数字化项目"],
                "覆盖素材": covered,
                "撤回日期": values.get("撤回日期") or _today(),
                "说明": values.get("说明", ""),
                "状态": C.WITHDRAWAL_RECORDED,
                "pending": False,
                "abnormal": True,
            }
            repo.insert(C.WITHDRAWAL_MODULE, record)
            # 仅撤回范围覆盖的衍生素材对应的授权书失效；未覆盖的低清单独授权继续有效。
            # 已发表旧稿不在此处理，发表时已固化独立授权依据，撤回不溯及既往。
            invalidated: list[str] = []
            for license_row in repo.rows(C.LICENSE_MODULE):
                if license_row["状态"] == C.LICENSE_ACTIVE and license_row["素材编号"] in covered:
                    license_row["状态"] = C.LICENSE_INVALID
                    license_row["失效原因"] = f"母版撤回覆盖该衍生素材（{values['撤回单号']}）"
                    license_row["失效日期"] = record["撤回日期"]
                    license_row["abnormal"] = True
                    invalidated.append(license_row["授权书编号"])
            record["失效授权书"] = invalidated
            return record, []

    def _withdrawn_materials(self) -> set[str]:
        covered: set[str] = set()
        for withdrawal in repo.rows(C.WITHDRAWAL_MODULE):
            covered.update(_split(withdrawal.get("覆盖素材")))
        return covered

    # ── 取件凭据与回执 ────────────────────────────────────────────────

    def issue_credential(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        required = ["凭据编号", "授权书编号", "素材编号", "持有刊物", "持有编辑"]
        missing = [field for field in required if not str(values.get(field) or "").strip()]
        if missing:
            return None, missing
        if values["持有刊物"] not in C.ALLOWED_JOURNALS:
            return None, ["刊物不在许可名单（仅主刊、副刊）"]
        with repo.transaction():
            license_row = next(
                (row for row in repo.rows(C.LICENSE_MODULE)
                 if row.get("授权书编号") == values["授权书编号"]),
                None,
            )
            if license_row is None:
                return None, [f"授权书 {values['授权书编号']} 不存在"]
            if license_row["状态"] != C.LICENSE_ACTIVE:
                return None, ["授权书已失效，不能签发取件凭据"]
            if values["素材编号"] != license_row["素材编号"]:
                return None, ["凭据素材与授权书列明素材不一致"]
            if values["持有刊物"] not in license_row["许可刊物"]:
                return None, ["该刊物不在授权书许可刊物名单内"]
            if any(row.get("凭据编号") == values["凭据编号"]
                   for row in repo.rows(C.CREDENTIAL_MODULE)):
                return None, [f"凭据编号 {values['凭据编号']} 已存在"]
            record = {
                "凭据编号": values["凭据编号"],
                "授权书编号": values["授权书编号"],
                "素材编号": values["素材编号"],
                "持有刊物": values["持有刊物"],
                "持有编辑": values.get("持有编辑", ""),
                "签发日期": values.get("签发日期") or _today(),
                "状态": C.CREDENTIAL_ISSUED,
                "回执编号": "",
                "pending": True,
                "abnormal": False,
            }
            return repo.insert(C.CREDENTIAL_MODULE, record), []

    def suspend_credential(self, credential_id: int, reason: str) -> tuple[dict[str, Any] | None, str]:
        with repo.transaction():
            credential = repo.find(C.CREDENTIAL_MODULE, credential_id)
            if credential is None:
                return None, f"取件凭据 {credential_id} 不存在"
            if credential["状态"] == C.CREDENTIAL_SUSPENDED:
                return credential, "凭据已停用，回执仍可供查回"
            credential["状态"] = C.CREDENTIAL_SUSPENDED
            credential["pending"] = False
            credential["abnormal"] = True
            receipt = {
                "回执编号": f"HZ-{_today().replace('-', '')}-{credential_id}",
                "凭据编号": credential["凭据编号"],
                "授权书编号": credential["授权书编号"],
                "素材编号": credential["素材编号"],
                "持有刊物": credential["持有刊物"],
                "停用原因": reason or "该凭据已不可继续办理",
                "出具日期": _today(),
                "状态": C.RECEIPT_ISSUED,
                "pending": False,
                "abnormal": False,
            }
            repo.insert(C.RECEIPT_MODULE, receipt)
            credential["回执编号"] = receipt["回执编号"]
            return credential, f"凭据已停用并出具明确回执 {receipt['回执编号']}"

    # ── 稿件规则判断 ──────────────────────────────────────────────────

    def _active_license_for(self, material: str, journal: str, use: str, content: str):
        """按授权书列明的用途/内容/刊物逐项核对，返回(授权书, 失败原因码)。"""
        license_row = next(
            (row for row in repo.rows(C.LICENSE_MODULE)
             if row.get("素材编号") == material and row.get("状态") == C.LICENSE_ACTIVE),
            None,
        )
        if license_row is None:
            invalid = next(
                (row for row in repo.rows(C.LICENSE_MODULE)
                 if row.get("素材编号") == material and row.get("状态") == C.LICENSE_INVALID),
                None,
            )
            if invalid is not None:
                return None, C.REASON_WITHDRAWN
            return None, C.REASON_NO_LICENSE
        if material not in _split(license_row.get("授权内容")) and \
                content not in _split(license_row.get("授权内容")):
            return None, C.REASON_LICENSE_SCOPE_CONTENT
        if use not in _split(license_row.get("授权用途")):
            return None, C.REASON_LICENSE_SCOPE_USE
        if journal not in _split(license_row.get("许可刊物")):
            return None, C.REASON_JOURNAL_NOT_ALLOWED
        return license_row, ""

    def _published_debut(self, material: str) -> dict[str, Any] | None:
        return next(
            (row for row in repo.rows(C.MANUSCRIPT_MODULE)
             if row.get("素材编号") == material and row.get("状态") == C.MS_PUBLISHED),
            None,
        )

    def evaluate_manuscript(self, draft: dict[str, Any]) -> dict[str, Any]:
        """对一份稿件草稿做完整规则核对，返回处理结果与原因（不写库）。"""
        journal = draft["刊物"]
        material = draft["素材编号"]
        if journal not in C.ALLOWED_JOURNALS:
            return self._decision(C.MS_CANNOT_USE, C.REASON_JOURNAL_NOT_ALLOWED)
        debut = self._published_debut(material)
        if debut is not None:
            return self._decision(
                C.MS_CANNOT_USE, C.REASON_DEBUT_TAKEN,
                extra={"首发刊物": debut["刊物"], "首发稿件": debut.get("稿件编号", "")},
            )
        license_row, reason = self._active_license_for(
            material, journal, draft.get("申请用途", ""), draft.get("申请内容", ""))
        if license_row is None:
            return self._decision(C.MS_CANNOT_USE, reason)
        if not draft.get("确认材料齐备", False):
            return self._decision(
                C.MS_WAITING, C.REASON_CONFIRMATION_PENDING,
                extra={"授权书编号": license_row["授权书编号"]},
            )
        return self._decision(
            C.MS_PUBLISHABLE, C.REASON_PUBLISHABLE,
            extra={"授权书编号": license_row["授权书编号"]},
        )

    @staticmethod
    def _decision(result: str, reason: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        decision = {"处理结果": result, "原因码": reason, "原因说明": C.REASON_TEXT[reason]}
        if extra:
            decision.update(extra)
        return decision

    # ── 稿件登记与确认 ────────────────────────────────────────────────

    def submit_manuscript(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        required = ["稿件编号", "刊物", "期号", "素材编号", "申请用途", "申请内容"]
        missing = [field for field in required if not str(values.get(field) or "").strip()]
        if missing:
            return None, missing
        with repo.transaction():
            if any(row.get("稿件编号") == values["稿件编号"]
                   for row in repo.rows(C.MANUSCRIPT_MODULE)):
                return None, [f"稿件编号 {values['稿件编号']} 已存在"]
            draft = self._build_draft(values)
            decision = self.evaluate_manuscript(draft)
            manuscript = self._persist_manuscript(draft, decision, batch_no="")
            # 判定为不能用图且稿件持凭据时，凭据停用并出回执；等待/可发表的凭据保留查回
            if decision["处理结果"] == C.MS_CANNOT_USE and draft.get("凭据编号"):
                self._suspend_by_number(draft["凭据编号"], decision["原因说明"])
            return manuscript, []

    def _build_draft(self, values: dict[str, Any]) -> dict[str, Any]:
        return {
            "稿件编号": values["稿件编号"],
            "刊物": values["刊物"],
            "期号": values["期号"],
            "素材编号": values["素材编号"],
            "申请用途": values["申请用途"],
            "申请内容": values["申请内容"],
            "凭据编号": values.get("凭据编号", ""),
            "确认材料齐备": bool(values.get("确认材料齐备", False)),
            "确认材料说明": values.get("确认材料说明", ""),
        }

    def _persist_manuscript(self, draft: dict[str, Any], decision: dict[str, Any],
                            batch_no: str) -> dict[str, Any]:
        result = decision["处理结果"]
        status = C.MS_DRAFT
        if result == C.MS_PUBLISHABLE:
            status = C.MS_DRAFT  # 可发表仍需确认发表动作固化授权依据
        record = {
            **draft,
            "批次号": batch_no,
            "处理结果": result,
            "状态": status,
            "原因码": decision["原因码"],
            "原因说明": decision["原因说明"],
            "授权依据": {},
            "首发刊物": "",
            "pending": result != C.MS_CANNOT_USE,
            "abnormal": result == C.MS_CANNOT_USE,
            "流转记录": [f"{_today()} 登记稿件，初判：{result}（{decision['原因说明']}）"],
        }
        return repo.insert(C.MANUSCRIPT_MODULE, record)

    def confirm_manuscript(self, manuscript_id: int, confirmation_note: str = "") -> tuple[dict[str, Any] | None, str]:
        """清样回传/副刊确认到达后重新核对：可发表则固化授权依据并刊出，否则出不能用图决定。"""
        with repo.transaction():
            manuscript = repo.find(C.MANUSCRIPT_MODULE, manuscript_id)
            if manuscript is None:
                return None, f"稿件 {manuscript_id} 不存在"
            if manuscript["状态"] == C.MS_PUBLISHED:
                return manuscript, "稿件已正式刊出，原独立授权依据保留可查"
            manuscript["确认材料齐备"] = True
            if confirmation_note:
                manuscript["确认材料说明"] = confirmation_note
            decision = self.evaluate_manuscript(manuscript)
            manuscript["处理结果"] = decision["处理结果"]
            manuscript["原因码"] = decision["原因码"]
            manuscript["原因说明"] = decision["原因说明"]
            manuscript["流转记录"].append(
                f"{_today()} 确认材料到达，复核：{decision['处理结果']}（{decision['原因说明']}）")
            if decision["处理结果"] == C.MS_PUBLISHABLE:
                self._publish(manuscript, decision)
                return manuscript, "授权核对通过，稿件已正式用图刊出，授权依据已固化"
            if decision["处理结果"] == C.MS_CANNOT_USE:
                manuscript["状态"] = C.MS_REJECTED
                manuscript["pending"] = False
                manuscript["abnormal"] = True
                if manuscript.get("凭据编号"):
                    self._suspend_by_number(manuscript["凭据编号"], decision["原因说明"])
                return manuscript, f"稿件本次不能用图：{decision['原因说明']}"
            return manuscript, "材料仍不齐备，稿件保持等待"

    def _publish(self, manuscript: dict[str, Any], decision: dict[str, Any]) -> None:
        license_row = next(
            row for row in repo.rows(C.LICENSE_MODULE)
            if row.get("授权书编号") == decision["授权书编号"]
        )
        form = next(
            row for row in repo.rows(C.FORM_MODULE)
            if row.get("授权单号") == license_row["授权单号"]
        )
        # 固化当时的独立授权依据：已发表稿件此后只认这份快照，撤回不溯及既往
        manuscript["授权依据"] = {
            "授权单号": form["授权单号"],
            "授权书编号": license_row["授权书编号"],
            "素材编号": license_row["素材编号"],
            "素材层级": license_row["素材层级"],
            "授权用途": list(license_row["授权用途"]),
            "授权内容": list(license_row["授权内容"]),
            "许可刊物": list(license_row["许可刊物"]),
            "取件凭据编号": manuscript.get("凭据编号", ""),
            "刊物": manuscript["刊物"],
            "期号": manuscript["期号"],
            "确认发表日期": _today(),
        }
        manuscript["状态"] = C.MS_PUBLISHED
        manuscript["处理结果"] = C.MS_PUBLISHABLE
        manuscript["首发刊物"] = manuscript["刊物"]
        manuscript["pending"] = False
        manuscript["abnormal"] = False
        manuscript["流转记录"].append(
            f"{_today()} 凭科研授权单 {form['授权单号']} 与授权书 {license_row['授权书编号']} "
            f"核对通过，{manuscript['刊物']}{manuscript['期号']} 正式用图刊出")

    def _suspend_by_number(self, credential_number: str, reason: str) -> None:
        credential = next(
            (row for row in repo.rows(C.CREDENTIAL_MODULE)
             if row.get("凭据编号") == credential_number),
            None,
        )
        if credential is None or credential["状态"] == C.CREDENTIAL_SUSPENDED:
            return
        credential["状态"] = C.CREDENTIAL_SUSPENDED
        credential["pending"] = False
        credential["abnormal"] = True
        receipt = {
            "回执编号": f"HZ-{_today().replace('-', '')}-{credential['id']}",
            "凭据编号": credential["凭据编号"],
            "授权书编号": credential["授权书编号"],
            "素材编号": credential["素材编号"],
            "持有刊物": credential["持有刊物"],
            "停用原因": reason,
            "出具日期": _today(),
            "状态": C.RECEIPT_ISSUED,
            "pending": False,
            "abnormal": False,
        }
        repo.insert(C.RECEIPT_MODULE, receipt)
        credential["回执编号"] = receipt["回执编号"]

    # ── 同时提交批次与首发位仲裁 ──────────────────────────────────────

    def submit_batch(self, batch_no: str, items: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, list[str]]:
        """主刊回传清样与副刊确认同时提交：去重同刊重复申请，并对唯一首发位仲裁。"""
        if not items:
            return None, ["批次内没有稿件"]
        required = ["稿件编号", "刊物", "期号", "素材编号", "申请用途", "申请内容"]
        for index, item in enumerate(items, start=1):
            missing = [field for field in required if not str(item.get(field) or "").strip()]
            if missing:
                return None, [f"第{index}条稿件缺少字段：{'、'.join(missing)}"]
        with repo.transaction():
            if any(row.get("批次号") == batch_no for row in repo.rows(C.BATCH_MODULE)):
                return None, [f"批次号 {batch_no} 已存在"]
            if any(row.get("稿件编号") in {i["稿件编号"] for i in items}
                   for row in repo.rows(C.MANUSCRIPT_MODULE)):
                return None, ["批次内存在已登记稿件编号，不能重复办理"]
            drafts = [self._build_draft(item) for item in items]
            # 1) 同刊+同素材重复申请合并，只办一件，其余记重复
            seen: dict[tuple[str, str], str] = {}
            unique_drafts: list[dict[str, Any]] = []
            duplicates: list[dict[str, str]] = []
            for draft in drafts:
                key = (draft["刊物"], draft["素材编号"])
                if key in seen:
                    duplicates.append({
                        "稿件编号": draft["稿件编号"], "刊物": draft["刊物"],
                        "素材编号": draft["素材编号"],
                        "处理结果": C.MS_CANNOT_USE, "原因码": C.REASON_DUPLICATE_BATCH,
                        "原因说明": C.REASON_TEXT[C.REASON_DUPLICATE_BATCH],
                        "并入稿件": seen[key],
                    })
                    continue
                seen[key] = draft["稿件编号"]
                unique_drafts.append(draft)

            decisions: dict[str, dict[str, Any]] = {}
            # 2) 逐条硬规则核对（刊物名单、授权书用途/内容、撤回、确认齐备）
            for draft in unique_drafts:
                decisions[draft["稿件编号"]] = self.evaluate_manuscript(draft)

            # 3) 同素材唯一首发位仲裁：只在仍有资格（可发表/等待）的稿件间进行
            materials = {draft["素材编号"] for draft in unique_drafts}
            arbitrations: list[dict[str, Any]] = []
            for material in sorted(materials):
                contenders = [
                    draft for draft in unique_drafts
                    if draft["素材编号"] == material
                    and decisions[draft["稿件编号"]]["处理结果"] in (C.MS_PUBLISHABLE, C.MS_WAITING)
                ]
                if len(contenders) <= 1:
                    continue
                ranked = sorted(contenders, key=lambda d: self._arbitration_key(d))
                winner = ranked[0]
                for loser in ranked[1:]:
                    decisions[loser["稿件编号"]] = self._decision(
                        C.MS_CANNOT_USE, C.REASON_DEBUT_LOST_ARBITRATION,
                        extra={"胜出稿件": winner["稿件编号"], "胜出刊物": winner["刊物"]},
                    )
                arbitrations.append({
                    "素材编号": material,
                    "胜出稿件": winner["稿件编号"],
                    "胜出刊物": winner["刊物"],
                    "落选稿件": [d["稿件编号"] for d in ranked[1:]],
                    "仲裁规则": C.ARBITRATION_RULE,
                })

            # 4) 落库每件稿件；可发表且确认齐备者直接固化授权依据刊出
            persisted: list[dict[str, Any]] = []
            for draft in unique_drafts:
                decision = decisions[draft["稿件编号"]]
                manuscript = self._persist_manuscript(draft, decision, batch_no=batch_no)
                if decision["处理结果"] == C.MS_PUBLISHABLE and draft.get("确认材料齐备"):
                    self._publish(manuscript, decision)
                if decision["处理结果"] == C.MS_CANNOT_USE and draft.get("凭据编号"):
                    self._suspend_by_number(draft["凭据编号"], decision["原因说明"])
                persisted.append(manuscript)
            for dup in duplicates:
                dup_record = {
                    **self._build_draft(next(i for i in items if i["稿件编号"] == dup["稿件编号"])),
                    "批次号": batch_no,
                    "处理结果": C.MS_CANNOT_USE,
                    "状态": C.MS_REJECTED,
                    "原因码": C.REASON_DUPLICATE_BATCH,
                    "原因说明": f"{C.REASON_TEXT[C.REASON_DUPLICATE_BATCH]}，并入{dup['并入稿件']}",
                    "授权依据": {},
                    "首发刊物": "",
                    "pending": False,
                    "abnormal": True,
                    "流转记录": [f"{_today()} 批次内重复申请，并入{dup['并入稿件']}"],
                }
                repo.insert(C.MANUSCRIPT_MODULE, dup_record)

            batch = {
                "批次号": batch_no,
                "提交日期": _today(),
                "稿件编号": [draft["稿件编号"] for draft in drafts],
                "仲裁记录": arbitrations,
                "重复合并": duplicates,
                "处理明细": [
                    {
                        "稿件编号": draft["稿件编号"],
                        "刊物": draft["刊物"],
                        "素材编号": draft["素材编号"],
                        **decisions[draft["稿件编号"]],
                    }
                    for draft in unique_drafts
                ],
                "状态": "已仲裁",
                "pending": False,
                "abnormal": any(
                    decisions[d["稿件编号"]]["处理结果"] == C.MS_CANNOT_USE
                    for d in unique_drafts
                ) or bool(duplicates),
            }
            repo.insert(C.BATCH_MODULE, batch)
            return batch, []

    def _arbitration_key(self, draft: dict[str, Any]) -> tuple[int, str, str]:
        credential = next(
            (row for row in repo.rows(C.CREDENTIAL_MODULE)
             if row.get("凭据编号") == draft.get("凭据编号")
             and row.get("状态") == C.CREDENTIAL_ISSUED),
            None,
        )
        # 持馆方已发出有效凭据者优先；同级按凭据签发日期、稿件编号兜底
        if credential is None:
            return (1, "9999-99-99", draft["稿件编号"])
        return (0, credential["签发日期"], draft["稿件编号"])

    # ── 查证接口 ──────────────────────────────────────────────────────

    def manuscript_basis(self, manuscript_id: int) -> dict[str, Any]:
        manuscript = repo.find(C.MANUSCRIPT_MODULE, manuscript_id)
        if manuscript is None:
            return {"found": False, "message": f"稿件 {manuscript_id} 不存在"}
        basis = {
            "found": True,
            "稿件编号": manuscript["稿件编号"],
            "刊物": manuscript["刊物"],
            "期号": manuscript["期号"],
            "素材编号": manuscript["素材编号"],
            "状态": manuscript["状态"],
            "处理结果": manuscript["处理结果"],
            "原因说明": manuscript["原因说明"],
            "授权依据": manuscript.get("授权依据", {}),
            "依据可查": bool(manuscript.get("授权依据")),
            "流转记录": manuscript.get("流转记录", []),
        }
        if manuscript.get("凭据编号"):
            credential = next(
                (row for row in repo.rows(C.CREDENTIAL_MODULE)
                 if row.get("凭据编号") == manuscript["凭据编号"]),
                None,
            )
            basis["凭据状态"] = credential["状态"] if credential else "未找到"
            basis["回执编号"] = credential.get("回执编号", "") if credential else ""
        return basis

    def journal_decisions(self, journal: str, issue: str | None = None) -> dict[str, Any]:
        """查某一刊（可按期号过滤）每件稿件的实际决定，副刊那一期也能查到实际决定。"""
        rows = [
            row for row in repo.rows(C.MANUSCRIPT_MODULE)
            if row.get("刊物") == journal and (issue is None or row.get("期号") == issue)
        ]
        return {
            "刊物": journal,
            "期号": issue or "全部",
            "稿件数": len(rows),
            "决定明细": [
                {
                    "稿件编号": row["稿件编号"],
                    "期号": row["期号"],
                    "素材编号": row["素材编号"],
                    "状态": row["状态"],
                    "处理结果": row["处理结果"],
                    "原因说明": row["原因说明"],
                    "批次号": row.get("批次号", ""),
                    "授权依据": row.get("授权依据", {}),
                }
                for row in rows
            ],
        }

    def credential_trace(self, credential_id: int) -> dict[str, Any]:
        credential = repo.find(C.CREDENTIAL_MODULE, credential_id)
        if credential is None:
            return {"found": False, "message": f"凭据 {credential_id} 不存在"}
        receipt = next(
            (row for row in repo.rows(C.RECEIPT_MODULE)
             if row.get("凭据编号") == credential["凭据编号"]),
            None,
        )
        return {
            "found": True,
            "凭据": credential,
            "可供查回": True,  # 已发凭据无论是否停用都保留查回
            "回执": receipt,
        }

    def material_authorization(self, material: str) -> dict[str, Any]:
        licenses = [row for row in repo.rows(C.LICENSE_MODULE) if row.get("素材编号") == material]
        withdrawals = [
            row for row in repo.rows(C.WITHDRAWAL_MODULE)
            if material in _split(row.get("覆盖素材"))
        ]
        return {
            "素材编号": material,
            "撤回覆盖": bool(withdrawals),
            "撤回记录": [row["撤回单号"] for row in withdrawals],
            "授权书": [
                {
                    "授权书编号": row["授权书编号"],
                    "状态": row["状态"],
                    "授权用途": row["授权用途"],
                    "授权内容": row["授权内容"],
                    "许可刊物": row["许可刊物"],
                    "失效原因": row.get("失效原因", ""),
                }
                for row in licenses
            ],
            "已发表占用": [
                {"稿件编号": row["稿件编号"], "刊物": row["刊物"], "期号": row["期号"]}
                for row in repo.rows(C.MANUSCRIPT_MODULE)
                if row.get("素材编号") == material and row.get("状态") == C.MS_PUBLISHED
            ],
        }

    def overview(self) -> dict[str, Any]:
        manuscripts = repo.rows(C.MANUSCRIPT_MODULE)
        return {
            "科研授权单": {
                "总数": len(repo.rows(C.FORM_MODULE)),
                "生效中": sum(1 for r in repo.rows(C.FORM_MODULE) if r["状态"] == C.FORM_ACTIVE),
            },
            "衍生授权书": {
                "总数": len(repo.rows(C.LICENSE_MODULE)),
                "有效": sum(1 for r in repo.rows(C.LICENSE_MODULE) if r["状态"] == C.LICENSE_ACTIVE),
                "失效": sum(1 for r in repo.rows(C.LICENSE_MODULE) if r["状态"] == C.LICENSE_INVALID),
            },
            "母版撤回": len(repo.rows(C.WITHDRAWAL_MODULE)),
            "取件凭据": {
                "总数": len(repo.rows(C.CREDENTIAL_MODULE)),
                "已签发": sum(1 for r in repo.rows(C.CREDENTIAL_MODULE) if r["状态"] == C.CREDENTIAL_ISSUED),
                "已停用": sum(1 for r in repo.rows(C.CREDENTIAL_MODULE) if r["状态"] == C.CREDENTIAL_SUSPENDED),
            },
            "回执": len(repo.rows(C.RECEIPT_MODULE)),
            "稿件": {
                "总数": len(manuscripts),
                "可发表": sum(1 for r in manuscripts if r["处理结果"] == C.MS_PUBLISHABLE),
                "等待": sum(1 for r in manuscripts if r["处理结果"] == C.MS_WAITING),
                "本次不能用图": sum(1 for r in manuscripts if r["处理结果"] == C.MS_CANNOT_USE),
                "已发表": sum(1 for r in manuscripts if r["状态"] == C.MS_PUBLISHED),
            },
            "批次": len(repo.rows(C.BATCH_MODULE)),
        }


engine = AuthorizationEngine()
