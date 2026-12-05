"""端到端业务场景：通过 HTTP 接口复现题述授权流转，校验每一步的可分辨结果与回执。"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000/api/authorization"
PASS, FAIL = [], []


def call(method: str, path: str, payload: dict | None = None) -> dict:
    query = ""
    if "?" in path:
        route, raw_query = path.split("?", 1)
        query = "?" + urllib.parse.urlencode(urllib.parse.parse_qsl(raw_query))
        path = route
    path = "/".join(urllib.parse.quote(seg) for seg in path.split("/")) + query
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return {"ok": False, "http_error": exc.code, "detail": exc.read().decode()}


def check(label: str, condition: bool, detail: str = "") -> None:
    (PASS if condition else FAIL).append(label)
    print(f"[{'PASS' if condition else 'FAIL'}] {label} {detail}")


# 0. 概览与常量
ov = call("GET", "/overview")
check("概览含三态稿件统计", set(ov["稿件"]) == {"总数", "可发表", "等待", "本次不能用图", "已发表"})
consts = call("GET", "/constants")
check("两刊均在许可名单", consts["journals"] == ["主刊", "副刊"])

# 1. 母版/衍生件分开授权：新建授权单（标明具体素材范围）→ 生效 → 衍生授权书拒绝母版
form = call("POST", "/forms", {"values": {
    "授权单号": "KY-E2E-001", "数字化项目": "DIGI-E2E", "关联藏品": "ARTI-TEST",
    "素材范围": "ME1,ME2", "科研用途": "数字人文科研", "许可刊物": "主刊,副刊"}})
check("登记科研授权单", form["ok"], form.get("message", ""))
form_id = form["entry"]["id"]
activated = call("POST", f"/forms/{form_id}/activate")
check("授权单签发生效", activated["ok"] and activated["entry"]["状态"] == "生效中")
bad_master = call("POST", "/licenses", {"values": {
    "授权书编号": "YS-BAD-E2E", "授权单号": "KY-E2E-001", "素材编号": "ME1",
    "素材层级": "母版", "授权用途": "学术论文配图", "授权内容": "ME1", "许可刊物": "主刊"}})
check("母版不向外开放（母版授权被拒）", not bad_master["ok"], bad_master.get("message", ""))
lic = call("POST", "/licenses", {"values": {
    "授权书编号": "YS-E2E-01", "授权单号": "KY-E2E-001", "素材编号": "ME1",
    "素材层级": "低清衍生件", "授权用途": "学术论文配图", "授权内容": "ME1",
    "许可刊物": "主刊,副刊"}})
check("低清衍生件授权书签发", lic["ok"], lic.get("message", ""))

# 2. 主刊持馆方取件凭据；凭据签发受授权书范围约束
cred = call("POST", "/credentials", {"values": {
    "凭据编号": "QJ-E2E-01", "授权书编号": "YS-E2E-01", "素材编号": "ME1",
    "持有刊物": "主刊", "持有编辑": "主刊编辑"}})
check("主刊取得取件凭据", cred["ok"], cred.get("message", ""))

# 3. 种子场景：主刊迟到清样确认在途 → 确认后正式刊出（GAO-2026-118, id=2）
main_waiting = call("GET", "/module/auth_manuscript/2")
check("主刊稿处于等待且持原取件凭据",
      main_waiting["处理结果"] == "等待" and main_waiting["凭据编号"] == "QJ-2026-201")
main_confirmed = call("POST", "/manuscripts/2/confirm", {"note": "迟到清样确认到达"})
check("清样回传后主刊可正式用图刊出",
      main_confirmed["ok"] and main_confirmed["entry"]["状态"] == "已发表",
      main_confirmed.get("message", ""))
basis = call("GET", "/manuscripts/2/basis")
check("已发表稿件可查当时独立授权依据",
      basis["依据可查"] and basis["授权依据"]["授权书编号"] == "YS-2026-031")

# 4. 副刊同素材待确认稿（id=3）确认时首发位已被主刊占用 → 本次不能用图
supp = call("POST", "/manuscripts/3/confirm", {"note": "副刊确认"})
check("副刊未取得首发位，本次不能用图",
      supp["entry"]["处理结果"] == "本次不能用图" and supp["entry"]["原因码"] == "debut_slot_taken",
      supp.get("message", ""))
supp_decisions = call("GET", "/journals/副刊/decisions?issue=2026年第4辑")
check("副刊那一期的实际决定可查",
      supp_decisions["稿件数"] >= 1 and supp_decisions["决定明细"][0]["处理结果"] in
      ("本次不能用图", "等待", "可发表"))

# 5. 撤回覆盖素材的待确认稿（id=4）不能办成已发表
withdrawn_try = call("POST", "/manuscripts/4/confirm", {"note": "尝试确认"})
check("撤回涉及素材时待确认稿不得无授权发表",
      withdrawn_try["entry"]["处理结果"] == "本次不能用图"
      and withdrawn_try["entry"]["原因码"] == "material_withdrawn")
mat_view = call("GET", "/materials/MAT-003-C")
check("素材视角可查撤回与失效授权", mat_view["撤回覆盖"] and mat_view["授权书"][0]["状态"] == "失效")
mat_a = call("GET", "/materials/MAT-003-A")
check("撤回范围外素材低清授权仍有效", not mat_a["撤回覆盖"] and mat_a["授权书"][0]["状态"] == "有效")

# 6. 旧稿保留原授权：种子已发表稿 GAO-2025-090（id=1）依据仍可查
old = call("GET", "/manuscripts/1/basis")
check("旧稿原授权依据保留可查", old["依据可查"] and old["授权依据"]["授权单号"] == "KY-2025-044")

# 7. 已发凭据不可继续办理时出明确回执，凭据仍供查回（种子凭据 id=2 已有回执；再验新停用）
trace_before = call("GET", "/credentials/1/trace")
check("主刊原凭据仍可供查回", trace_before["可供查回"] and trace_before["凭据"]["凭据编号"] == "QJ-2026-201")
old_cred_trace = call("GET", "/credentials/2/trace")
check("停用凭据带明确回执", old_cred_trace["回执"] is not None
      and old_cred_trace["回执"]["回执编号"] == "HZ-20260620-2")

# 8. 同时提交批次：主刊回传清样 + 副刊确认，同素材唯一首发，持凭据的主刊仲裁胜出
lic2 = call("POST", "/licenses", {"values": {
    "授权书编号": "YS-E2E-02", "授权单号": "KY-E2E-001", "素材编号": "ME2",
    "素材层级": "低清衍生件", "授权用途": "学术论文配图", "授权内容": "ME2",
    "许可刊物": "主刊,副刊"}})
check("第二素材授权书签发", lic2["ok"])
cred2 = call("POST", "/credentials", {"values": {
    "凭据编号": "QJ-E2E-02", "授权书编号": "YS-E2E-02", "素材编号": "ME2",
    "持有刊物": "主刊", "持有编辑": "主刊编辑"}})
check("主刊第二素材凭据签发", cred2["ok"])
batch = call("POST", "/batches", {"batch_no": "PC-E2E-1", "items": [
    {"稿件编号": "G-MAIN", "刊物": "主刊", "期号": "2026年第12期", "素材编号": "ME2",
     "申请用途": "学术论文配图", "申请内容": "ME2", "凭据编号": "QJ-E2E-02", "确认材料齐备": True},
    {"稿件编号": "G-SUPP", "刊物": "副刊", "期号": "2026年第4辑", "素材编号": "ME2",
     "申请用途": "学术论文配图", "申请内容": "ME2", "确认材料齐备": True},
    {"稿件编号": "G-DUP", "刊物": "主刊", "期号": "2026年第12期", "素材编号": "ME2",
     "申请用途": "学术论文配图", "申请内容": "ME2", "凭据编号": "QJ-E2E-02", "确认材料齐备": True},
]})
check("同时提交批次受理并仲裁", batch["ok"], batch.get("message", ""))
detail = {row["稿件编号"]: row for row in batch["entry"]["处理明细"]}
check("持凭据主刊仲裁胜出并刊出", detail["G-MAIN"]["处理结果"] == "可发表")
check("副刊落选首发本次不能用图",
      detail["G-SUPP"]["处理结果"] == "本次不能用图"
      and detail["G-SUPP"]["原因码"] == "debut_lost_arbitration")
check("同刊重复申请被合并", len(batch["entry"]["重复合并"]) == 1
      and batch["entry"]["重复合并"][0]["稿件编号"] == "G-DUP")

# 9. 仲裁落选副刊稿件若持凭据应自动停用并出回执：构造持凭据落选场景
cred3 = call("POST", "/credentials", {"values": {
    "凭据编号": "QJ-E2E-03", "授权书编号": "YS-E2E-02", "素材编号": "ME2",
    "持有刊物": "副刊", "持有编辑": "副刊编辑"}})
# ME2 首发已被 G-MAIN 占用，新副刊稿登记即不能用图 → 凭据停用出回执
late = call("POST", "/manuscripts", {"values": {
    "稿件编号": "G-LATE", "刊物": "副刊", "期号": "2026年第5辑", "素材编号": "ME2",
    "申请用途": "学术论文配图", "申请内容": "ME2", "凭据编号": "QJ-E2E-03",
    "确认材料齐备": True}})
check("迟来副刊稿判定不能用图", late["entry"]["处理结果"] == "本次不能用图")
trace3 = call("GET", f"/credentials/{cred3['entry']['id']}/trace")
check("不可续办凭据拿到明确回执且仍可查回",
      trace3["可供查回"] and trace3["回执"] is not None
      and trace3["凭据"]["状态"] == "已停用")

# 10. 用途越界拒绝
scope_violation = call("POST", "/manuscripts", {"values": {
    "稿件编号": "G-SCOPE", "刊物": "主刊", "期号": "X", "素材编号": "ME1",
    "申请用途": "商业广告", "申请内容": "ME1", "确认材料齐备": True}})
check("授权书外用途被拒绝",
      scope_violation["entry"]["原因码"] == "license_scope_use_mismatch")

print(f"\n汇总：通过 {len(PASS)} 项，失败 {len(FAIL)} 项")
if FAIL:
    print("失败项：", FAIL)
    raise SystemExit(1)
