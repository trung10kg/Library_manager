"""Bang shelves. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from common.sql import Row, SqlDb, set_clause

_COLUMNS = """
    s.id, s.code, s.location, s.capacity, s.created_at,
    (SELECT COUNT(*) FROM book_copies bc WHERE bc.shelf_id = s.id) AS copy_count
"""

_ALL = text(f"SELECT {_COLUMNS} FROM shelves s ORDER BY s.code")

_GET = text(f"SELECT {_COLUMNS} FROM shelves s WHERE s.id = :shelf_id")

_INSERT = text(
    "INSERT INTO shelves (code, location, capacity) VALUES (:code, :location, :capacity)"
)

# book_copies.shelf_id la ON DELETE SET NULL: chan de ban sao khong mat vi tri.
_DELETE_IF_EMPTY = text(
    "DELETE FROM shelves WHERE id = :shelf_id "
    "AND NOT EXISTS (SELECT 1 FROM book_copies WHERE shelf_id = :shelf_id)"
)

UPDATABLE = ("code", "location", "capacity")


class ShelfRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def all(self) -> list[Row]:
        return await self.db.fetch_all(_ALL)

    async def get(self, shelf_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"shelf_id": shelf_id})

    async def insert(self, values: Mapping[str, Any]) -> int:
        """Trung code -> IntegrityError (ux_shelves_code)."""
        return await self.db.insert(_INSERT, values)

    async def update(self, shelf_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE shelves SET {sets} WHERE id = :shelf_id", {**values, "shelf_id": shelf_id}
        )

    async def delete_if_empty(self, shelf_id: int) -> bool:
        return await self.db.execute(_DELETE_IF_EMPTY, {"shelf_id": shelf_id}) == 1
