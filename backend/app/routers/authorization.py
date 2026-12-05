"""数字化素材科研授权工作台接口。

固定路径，必须在通用 /api/{module} 资源路由之前注册，避免被动态路径抢先匹配。
路由层不做业务判断，全部规则交由 AuthorizationEngine 与各授权服务执行。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.authorization import constants as C
from app.services.authorization import repository as repo
from app.services.authorization.engine import engine

router = APIRouter(prefix="/api/authorization", tags=["科研授权工作台"])


class ValuesPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class NotePayload(BaseModel):
    reason: str = ""
    note: str = ""


class BatchPayload(BaseModel):
    batch_no: str
    items: list[dict[str, Any]]


def _require_module(module: str) -> None:
    if module not in C.AUTH_MODULES:
        raise HTTPException(status_code=404, detail=f"未知授权台账：{module}")


@router.get("/overview")
def authorization_overview() -> dict[str, Any]:
    return engine.overview()


@router.get("/constants")
def authorization_constants() -> dict[str, Any]:
    return {
        "journals": list(C.ALLOWED_JOURNALS),
        "results": [C.MS_PUBLISHABLE, C.MS_WAITING, C.MS_CANNOT_USE],
        "reasons": C.REASON_TEXT,
        "arbitration_rule": C.ARBITRATION_RULE,
        "modules": C.AUTH_MODULES,
    }


@router.get("/module/{module}")
def list_module(module: str, status: str | None = None) -> dict[str, Any]:
    _require_module(module)
    rows = repo.rows(module)
    if status:
        rows = [row for row in rows if row.get("状态") == status or row.get("status") == status]
    return {"items": rows, "total": len(rows), "page": 1, "size": len(rows)}


@router.get("/module/{module}/{entry_id}")
def get_module_entry(module: str, entry_id: int) -> dict[str, Any]:
    _require_module(module)
    row = repo.find(module, entry_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"记录 {entry_id} 不存在")
    return row


# ── 科研授权单 ───────────────────────────────────────────────────────


@router.post("/forms")
def create_form(payload: ValuesPayload) -> dict[str, Any]:
    entry, problems = engine.create_form(payload.values)
    if problems:
        return {"ok": False, "message": "；".join(problems), "entry": None}
    return {"ok": True, "message": "科研授权单已登记为草拟", "entry": entry}


@router.post("/forms/{entry_id}/activate")
def activate_form(entry_id: int) -> dict[str, Any]:
    entry, message = engine.activate_form(entry_id)
    return {"ok": entry is not None, "message": message, "entry": entry}


@router.post("/forms/{entry_id}/close")
def close_form(entry_id: int) -> dict[str, Any]:
    entry, message = engine.close_form(entry_id)
    return {"ok": entry is not None, "message": message, "entry": entry}


# ── 衍生授权书 ───────────────────────────────────────────────────────


@router.post("/licenses")
def create_license(payload: ValuesPayload) -> dict[str, Any]:
    entry, problems = engine.create_license(payload.values)
    if problems:
        return {"ok": False, "message": "；".join(problems), "entry": None}
    return {"ok": True, "message": "低清衍生件授权书已签发", "entry": entry}


# ── 母版撤回 ─────────────────────────────────────────────────────────


@router.post("/withdrawals")
def record_withdrawal(payload: ValuesPayload) -> dict[str, Any]:
    entry, problems = engine.record_withdrawal(payload.values)
    if problems:
        return {"ok": False, "message": "；".join(problems), "entry": None}
    return {
        "ok": True,
        "message": f"撤回已登记，失效授权书：{'、'.join(entry['失效授权书']) or '无'}",
        "entry": entry,
    }


# ── 取件凭据与回执 ───────────────────────────────────────────────────


@router.post("/credentials")
def issue_credential(payload: ValuesPayload) -> dict[str, Any]:
    entry, problems = engine.issue_credential(payload.values)
    if problems:
        return {"ok": False, "message": "；".join(problems), "entry": None}
    return {"ok": True, "message": "低清取件凭据已签发", "entry": entry}


@router.post("/credentials/{entry_id}/suspend")
def suspend_credential(entry_id: int, payload: NotePayload) -> dict[str, Any]:
    entry, message = engine.suspend_credential(entry_id, payload.reason)
    return {"ok": entry is not None, "message": message, "entry": entry}


@router.get("/credentials/{entry_id}/trace")
def credential_trace(entry_id: int) -> dict[str, Any]:
    return engine.credential_trace(entry_id)


# ── 稿件与发表核对 ───────────────────────────────────────────────────


@router.post("/manuscripts")
def submit_manuscript(payload: ValuesPayload) -> dict[str, Any]:
    entry, problems = engine.submit_manuscript(payload.values)
    if problems:
        return {"ok": False, "message": "；".join(problems), "entry": None}
    return {"ok": True, "message": f"稿件已登记，处理结果：{entry['处理结果']}", "entry": entry}


@router.post("/manuscripts/{entry_id}/confirm")
def confirm_manuscript(entry_id: int, payload: NotePayload) -> dict[str, Any]:
    entry, message = engine.confirm_manuscript(entry_id, payload.note)
    return {"ok": entry is not None, "message": message, "entry": entry}


@router.get("/manuscripts/{entry_id}/basis")
def manuscript_basis(entry_id: int) -> dict[str, Any]:
    return engine.manuscript_basis(entry_id)


# ── 同时提交批次与仲裁 ───────────────────────────────────────────────


@router.post("/batches")
def submit_batch(payload: BatchPayload) -> dict[str, Any]:
    entry, problems = engine.submit_batch(payload.batch_no, payload.items)
    if problems:
        return {"ok": False, "message": "；".join(problems), "entry": None}
    return {"ok": True, "message": f"批次 {payload.batch_no} 已完成仲裁", "entry": entry}


# ── 查证 ─────────────────────────────────────────────────────────────


@router.get("/journals/{journal}/decisions")
def journal_decisions(journal: str, issue: str | None = None) -> dict[str, Any]:
    if journal not in C.ALLOWED_JOURNALS:
        raise HTTPException(status_code=404, detail="刊物不在许可名单（仅主刊、副刊）")
    return engine.journal_decisions(journal, issue)


@router.get("/materials/{material}")
def material_authorization(material: str) -> dict[str, Any]:
    return engine.material_authorization(material)
