"""Tra reader_id cua mot tai khoan.

NGOAI LE DOC CHEO DUY NHAT CUA HE THONG. Bang readers thuoc reader-service;
auth-service chi DOC dung cot id theo user_id de dua reader_id vao JWT ngay
luc dang nhap. Goi HTTP sang reader-service thi reader-service chet la khong
ai dang nhap duoc.

Duoc liet ke trong ALLOWED_CROSS_READS cua
libs/common/tests/test_table_ownership.py. Khong khai bao model cho readers,
khong ghi, khong doc them cot nao khac.

db/07_readers_user_unique.sql dam bao moi user co toi da mot reader.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import bindparam, text

from common.sql import SqlDb

_ONE = text("SELECT id FROM readers WHERE user_id = :user_id")
_MANY = text("SELECT user_id, id FROM readers WHERE user_id IN :user_ids").bindparams(
    bindparam("user_ids", expanding=True)
)


class ReaderLinkRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get_reader_id(self, user_id: int) -> int | None:
        return await self.db.fetch_value(_ONE, {"user_id": user_id})

    async def get_reader_ids(self, user_ids: Iterable[int]) -> dict[int, int]:
        ids = list(user_ids)
        if not ids:
            return {}
        rows = await self.db.fetch_all(_MANY, {"user_ids": ids})
        return {row["user_id"]: row["id"] for row in rows}
