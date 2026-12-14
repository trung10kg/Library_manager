"""Bang categories - cay toi da 3 cap. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from common.sql import Row, SqlDb, set_clause

_COLUMNS = """
    c.id, c.parent_id, c.code, c.name, c.level, c.description,
    (SELECT COUNT(*) FROM books b WHERE b.category_id = c.id) AS book_count
"""

_ALL = text(f"SELECT {_COLUMNS} FROM categories c ORDER BY c.level, c.name, c.id")

_GET = text(f"SELECT {_COLUMNS} FROM categories c WHERE c.id = :category_id")

_INSERT = text(
    "INSERT INTO categories (parent_id, code, name, level, description) "
    "VALUES (:parent_id, :code, :name, :level, :description)"
)

# books.category_id la ON DELETE SET NULL: chan bang NOT EXISTS de khong lang
# le bo danh muc khoi sach. Con danh muc con -> FK fk_categories_parent
# (RESTRICT) nem IntegrityError.
_DELETE_IF_UNUSED = text(
    "DELETE FROM categories WHERE id = :category_id "
    "AND NOT EXISTS (SELECT 1 FROM books WHERE category_id = :category_id)"
)

UPDATABLE = ("code", "name", "description")


class CategoryRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def all(self) -> list[Row]:
        return await self.db.fetch_all(_ALL)

    async def get(self, category_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"category_id": category_id})

    async def insert(
        self,
        *,
        parent_id: int | None,
        code: str | None,
        name: str,
        level: int,
        description: str | None,
    ) -> int:
        """Trung code -> IntegrityError (ux_categories_code)."""
        return await self.db.insert(
            _INSERT,
            {
                "parent_id": parent_id,
                "code": code,
                "name": name,
                "level": level,
                "description": description,
            },
        )

    async def update(self, category_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE categories SET {sets} WHERE id = :category_id",
            {**values, "category_id": category_id},
        )

    async def delete_if_unused(self, category_id: int) -> bool:
        return await self.db.execute(_DELETE_IF_UNUSED, {"category_id": category_id}) == 1
