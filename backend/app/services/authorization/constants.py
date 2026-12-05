"""数字化素材科研授权工作台：馆内数字化母版与低清衍生件分开授权的全流程领域。

业务规则（与业务说明逐条对应）：
1. 母版与低清衍生件分开授权：科研授权单（research_auth_form）写明具体素材范围，
   母版仅限馆内科研，不向外开放；低清衍生件凭独立的衍生授权书使用。
2. 母版撤回（withdrawal）后，低清授权仍可有效；只有撤回范围覆盖所选衍生素材时，
   该素材才失去有效授权，待确认稿不得在无有效授权时办成已发表。
3. 衍生授权只允许授权书列出的用途与内容，用途/内容/刊物不在范围内一律拒绝。
4. 同一素材只允许在主刊、副刊中的一期首次亮相（唯一首发位），两刊均在许可名单。
5. 主刊回传清样与副刊确认同时提交时，按同一批次处理并对同一素材的首发位做仲裁，
   杜绝重复办同一刊/同一首发位的申请。
6. 已发表稿件必须留存当时的独立授权依据，可随时查证。
7. 已发取件凭据在不可继续办理时保留查回，并必须出具明确回执；副刊那一期的实际决定可查。
8. 旧稿保留原授权，撤回不溯及既往。
"""
from __future__ import annotations

# 存储模块表名（store 以模块名为键保存 JSON 记录）
FORM_MODULE = "auth_research_form"        # 科研授权单
LICENSE_MODULE = "auth_derivative_license"  # 低清衍生件授权书
WITHDRAWAL_MODULE = "auth_withdrawal"     # 母版撤回记录
CREDENTIAL_MODULE = "auth_credential"     # 低清取件凭据
MANUSCRIPT_MODULE = "auth_manuscript"     # 稿件与用图处理结果
RECEIPT_MODULE = "auth_receipt"           # 凭据停用回执
BATCH_MODULE = "auth_batch"               # 同时提交批次/仲裁记录

AUTH_MODULES = [
    FORM_MODULE,
    LICENSE_MODULE,
    WITHDRAWAL_MODULE,
    CREDENTIAL_MODULE,
    MANUSCRIPT_MODULE,
    RECEIPT_MODULE,
    BATCH_MODULE,
]

# 素材层级
MASTER = "母版"
DERIVATIVE = "低清衍生件"

# 授权单状态
FORM_DRAFT = "草拟"
FORM_ACTIVE = "生效中"
FORM_CLOSED = "已关闭"

# 衍生授权书状态
LICENSE_ACTIVE = "有效"
LICENSE_INVALID = "失效"

# 撤回记录状态
WITHDRAWAL_RECORDED = "已撤回"

# 取件凭据状态
CREDENTIAL_ISSUED = "已签发"      # 仍可查回
CREDENTIAL_SUSPENDED = "已停用"   # 不可继续办理，已出回执

# 稿件处理结果（三态可分辨）
MS_PUBLISHABLE = "可发表"
MS_WAITING = "等待"
MS_CANNOT_USE = "本次不能用图"
# 稿件生命周期状态
MS_DRAFT = "待确认"
MS_PUBLISHED = "已发表"
MS_REJECTED = "已驳回"

# 回执状态
RECEIPT_ISSUED = "已出具"

# 刊物类别（两刊均在许可名单）
JOURNAL_MAIN = "主刊"
JOURNAL_SUPPLEMENT = "副刊"
ALLOWED_JOURNALS = (JOURNAL_MAIN, JOURNAL_SUPPLEMENT)

# 决策原因码（供前端与审计精确区分）
REASON_ALREADY_PUBLISHED = "already_published"
REASON_JOURNAL_NOT_ALLOWED = "journal_not_allowed"
REASON_NO_LICENSE = "no_license"
REASON_LICENSE_SCOPE_MATERIAL = "license_scope_material_mismatch"
REASON_LICENSE_SCOPE_USE = "license_scope_use_mismatch"
REASON_LICENSE_SCOPE_CONTENT = "license_scope_content_mismatch"
REASON_WITHDRAWN = "material_withdrawn"
REASON_CONFIRMATION_PENDING = "confirmation_pending"
REASON_DEBUT_TAKEN = "debut_slot_taken"
REASON_DEBUT_LOST_ARBITRATION = "debut_lost_arbitration"
REASON_DUPLICATE_BATCH = "duplicate_in_batch"
REASON_PUBLISHABLE = "publishable"
REASON_HISTORICAL = "historical_authorization_preserved"

REASON_TEXT = {
    REASON_ALREADY_PUBLISHED: "稿件已正式刊出，保留原独立授权依据",
    REASON_JOURNAL_NOT_ALLOWED: "刊物不在许可名单（仅主刊、副刊）",
    REASON_NO_LICENSE: "素材没有有效的低清衍生件授权书",
    REASON_LICENSE_SCOPE_MATERIAL: "所选素材不在授权书列明的内容范围内",
    REASON_LICENSE_SCOPE_USE: "申请用途不在授权书列明的用途范围内",
    REASON_LICENSE_SCOPE_CONTENT: "申请内容与授权书列明的内容不一致",
    REASON_WITHDRAWN: "母版撤回范围覆盖所选衍生素材，授权已失效，不得无授权发表",
    REASON_CONFIRMATION_PENDING: "确认材料未齐（清样/确认在途），暂挂等待",
    REASON_DEBUT_TAKEN: "该素材首发位已由另一刊物占用，本刊不得重复亮相",
    REASON_DEBUT_LOST_ARBITRATION: "同批次竞争首发位仲裁未胜出",
    REASON_DUPLICATE_BATCH: "同一批次存在重复申请，已合并处理",
    REASON_PUBLISHABLE: "授权与确认齐备，可正式用图刊出",
    REASON_HISTORICAL: "旧稿保留原授权，撤回不溯及既往",
}

# 仲裁优先级依据：已持有馆方发出取件凭据的一方优先；同凭据时按签发时间、稿件编号兜底
ARBITRATION_RULE = (
    "同批次同时提交时，持有馆方已发出有效取件凭据的稿件优先取得首发位；"
    "均持有凭据时按凭据签发时间在先者优先，再按稿件编号确定；未持凭据一方本次不能用图。"
)
