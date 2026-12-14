"""Bang readers. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from common.sql import Row, SqlDb, like_pattern, set_clause

_COLUMNS = """
    r.id, r.full_name, r.date_of_birth, r.gender, r.id_number, r.address, r.phone, r.email,
    r.reader_type, r.user_id, r.created_at, r.updated_at
"""

_GET = text(f"SELECT {_COLUMNS} FROM readers r WHERE r.id = :reader_id")

# Khoa dong ban doc toi het transaction: moi thao tac co the dung toi rang
# buoc "mot the ACTIVE" cua cung ban doc (cap, gia han, mo khoa) xep hang
# noi tiep thay vi deadlock giua UPDATE va INSERT vao unique index.
_LOCK = text("SELECT id FROM readers WHERE id = :reader_id FOR UPDATE")

_INSERT = text(
    "INSERT INTO readers (full_name, date_of_birth, gender, id_number, address, phone, email, "
    "reader_type, user_id) "
    "VALUES (:full_name, :date_of_birth, :gender, :id_number, :address, :phone, :email, "
    ":reader_type, :user_id)"
)

UPDATABLE = (
    "full_name",
    "date_of_birth",
    "gender",
    "id_number",
    "address",
    "phone",
    "email",
    "reader_type",
    "user_id",
)


class ReaderRepository:
    """Truy van bang readers. Khong chua nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get(self, reader_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"reader_id": reader_id})

    async def lock(self, reader_id: int) -> bool:
        """SELECT ... FOR UPDATE. False neu khong co ban doc."""
        return await self.db.fetch_one(_LOCK, {"reader_id": reader_id}) is not None

    async def search(
        self,
        *,
        q: str | None,
        reader_type: str | None,
        has_valid_card: bool | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        # Chi ghep cac doan WHERE viet san; gia tri luon di qua tham so :ten.
        conditions: list[str] = []
        params: dict[str, Any] = {}
        if q:
            conditions.append(
                "(r.full_name LIKE :q ESCAPE '!' OR r.phone LIKE :q ESCAPE '!' "
                "OR r.email LIKE :q ESCAPE '!' OR r.id_number LIKE :q ESCAPE '!' "
                "OR EXISTS (SELECT 1 FROM library_cards c "
                "WHERE c.reader_id = r.id AND c.card_number LIKE :q ESCAPE '!'))"
            )
            params["q"] = like_pattern(q)
        if reader_type:
            conditions.append("r.reader_type = :reader_type")
            params["reader_type"] = reader_type
        if has_valid_card is not None:
            valid = (
                "EXISTS (SELECT 1 FROM library_cards c WHERE c.reader_id = r.id "
                "AND c.status = 'ACTIVE' AND c.expiry_date >= CURRENT_DATE)"
            )
            conditions.append(valid if has_valid_card else f"NOT {valid}")
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM readers r {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_COLUMNS} FROM readers r {where} "
            "ORDER BY r.full_name, r.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def insert(self, values: Mapping[str, Any]) -> int:
        """Trung CCCD / user_id da gan / user khong ton tai -> IntegrityError."""
        return await self.db.insert(_INSERT, values)

    async def update(self, reader_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        # Schema khong co ON UPDATE CURRENT_TIMESTAMP: tu bump updated_at.
        return await self.db.execute(
            f"UPDATE readers SET {sets}, updated_at = CURRENT_TIMESTAMP WHERE id = :reader_id",
            {**values, "reader_id": reader_id},
        )
