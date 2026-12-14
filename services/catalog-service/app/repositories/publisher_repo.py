"""Bang publishers. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from common.sql import Row, SqlDb, like_pattern, set_clause

_COLUMNS = """
    p.id, p.name, p.address, p.phone, p.email, p.website, p.created_at,
    (SELECT COUNT(*) FROM books b WHERE b.publisher_id = p.id) AS book_count
"""

_GET = text(f"SELECT {_COLUMNS} FROM publishers p WHERE p.id = :publisher_id")

_INSERT = text(
    "INSERT INTO publishers (name, address, phone, email, website) "
    "VALUES (:name, :address, :phone, :email, :website)"
)

# books.publisher_id la ON DELETE SET NULL: xoa thang se lang le xoa NXB khoi
# sach. Chan bang NOT EXISTS.
_DELETE_IF_UNUSED = text(
    "DELETE FROM publishers WHERE id = :publisher_id "
    "AND NOT EXISTS (SELECT 1 FROM books WHERE publisher_id = :publisher_id)"
)

UPDATABLE = ("name", "address", "phone", "email", "website")


class PublisherRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get(self, publisher_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"publisher_id": publisher_id})

    async def search(self, *, q: str | None, offset: int, limit: int) -> tuple[list[Row], int]:
        where, params = "", {}
        if q:
            where = "WHERE p.name LIKE :q ESCAPE '!'"
            params = {"q": like_pattern(q)}
        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM publishers p {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_COLUMNS} FROM publishers p {where} "
            "ORDER BY p.name, p.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def insert(self, values: Mapping[str, Any]) -> int:
        """Trung ten -> IntegrityError (ux_publishers_name)."""
        return await self.db.insert(_INSERT, values)

    async def update(self, publisher_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE publishers SET {sets} WHERE id = :publisher_id",
            {**values, "publisher_id": publisher_id},
        )

    async def delete_if_unused(self, publisher_id: int) -> bool:
        return await self.db.execute(_DELETE_IF_UNUSED, {"publisher_id": publisher_id}) == 1
