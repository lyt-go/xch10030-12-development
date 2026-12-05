"""授权工作台的存储访问：所有读写都走全局 store，写操作在同一多模块事务内完成。"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from app.services.authorization.constants import BATCH_MODULE
from app.store import store


def rows(module: str) -> list[dict[str, Any]]:
    return store.rows(module)


def find(module: str, entry_id: int) -> dict[str, Any] | None:
    return next((row for row in rows(module) if row["id"] == entry_id), None)


def next_id(module: str) -> int:
    return max((int(row.get("id", 0)) for row in rows(module)), default=0) + 1


def insert(module: str, record: dict[str, Any]) -> dict[str, Any]:
    record["id"] = next_id(module)
    rows(module).append(record)
    return record


@contextmanager
def transaction() -> Iterator[dict[str, list[dict[str, Any]]]]:
    """跨授权表事务：期间所有 store.rows 读取共享同一快照，提交时统一落库。"""
    with store.edit_many(BATCH_MODULE) as snapshots:
        yield snapshots
