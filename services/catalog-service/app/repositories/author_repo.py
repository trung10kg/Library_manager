"""Bang authors. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from common.sql import Row, SqlDb, like_pattern, set_clause

_COLUMNS = """
    a.id, a.full_name, a.pen_name, a.nationality, a.birth_year, a.death_year, a.biography,
    a.created_at,
    (SELECT COUNT(*) FROM book_authors ba WHERE ba.author_id = a.id) AS book_count
"""

_GET = text(f"SELECT {_COLUMNS} FROM authors a WHERE a.id = :author_id")

_INSERT = text(
    "INSERT INTO authors (full_name, pen_name, nationality, birth_year, death_year, biography) "
    "VALUES (:full_name, :pen_name, :nationality, :birth_year, :death_year, :biography)"
)

# book_authors co ON DELETE CASCADE: xoa thang se lang le go tac gia khoi sach.
# Chan bang NOT EXISTS ngay trong cau DELETE.
_DELETE_IF_UNUSED = text(
    "DELETE FROM authors WHERE id = :author_id "
    "AND NOT EXISTS (SELECT 1 FROM book_authors WHERE author_id = :author_id)"
)

UPDATABLE = ("full_name", "pen_name", "nationality", "birth_year", "death_year", "biography")


class AuthorRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get(self, author_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"author_id": author_id})

    async def search(self, *, q: str | None, offset: int, limit: int) -> tuple[list[Row], int]:
        where, params = "", {}
        if q:
            where = "WHERE a.full_name LIKE :q ESCAPE '!' OR a.pen_name LIKE :q ESCAPE '!'"
            params = {"q": like_pattern(q)}
        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM authors a {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_COLUMNS} FROM authors a {where} "
            "ORDER BY a.full_name, a.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def insert(self, values: Mapping[str, Any]) -> int:
        return await self.db.insert(_INSERT, values)

    async def update(self, author_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE authors SET {sets} WHERE id = :author_id", {**values, "author_id": author_id}
        )

    async def delete_if_unused(self, author_id: int) -> bool:
        return await self.db.execute(_DELETE_IF_UNUSED, {"author_id": author_id}) == 1
