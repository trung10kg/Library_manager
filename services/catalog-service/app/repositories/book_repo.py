"""Bang books + book_authors. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb, like_pattern, set_clause

# Cot tom tat dung chung cho danh sach va chi tiet. WITHDRAWN (da thanh ly)
# khong tinh vao tong so ban.
_SUMMARY_COLUMNS = """
    b.id, b.title, b.subtitle, b.isbn13, b.publish_year, b.language,
    b.category_id, c.name AS category_name,
    b.publisher_id, p.name AS publisher_name,
    (SELECT COUNT(*) FROM book_copies bc
      WHERE bc.book_id = b.id AND bc.status <> 'WITHDRAWN') AS total_copies,
    (SELECT COUNT(*) FROM book_copies bc
      WHERE bc.book_id = b.id AND bc.status = 'AVAILABLE') AS available_copies
"""

_FROM = """
    FROM books b
    LEFT JOIN categories c ON c.id = b.category_id
    LEFT JOIN publishers p ON p.id = b.publisher_id
"""

_GET = text(
    f"SELECT {_SUMMARY_COLUMNS}, b.edition, b.page_count, b.description, "
    f"b.cover_image_url, b.created_at, b.updated_at {_FROM} WHERE b.id = :book_id"
)

_EXISTS = text("SELECT 1 FROM books WHERE id = :book_id")

_AUTHORS_OF = text(
    "SELECT ba.book_id, a.id, a.full_name, ba.role, ba.author_order "
    "FROM book_authors ba JOIN authors a ON a.id = ba.author_id "
    "WHERE ba.book_id IN :book_ids "
    "ORDER BY ba.book_id, ba.author_order, a.id"
).bindparams(bindparam("book_ids", expanding=True))

_COPIES_BY_STATUS = text(
    "SELECT status, COUNT(*) AS n FROM book_copies WHERE book_id = :book_id GROUP BY status"
)

_INSERT = text(
    "INSERT INTO books (title, subtitle, isbn13, category_id, publisher_id, publish_year, "
    "edition, language, page_count, description, cover_image_url) "
    "VALUES (:title, :subtitle, :isbn13, :category_id, :publisher_id, :publish_year, "
    ":edition, :language, :page_count, :description, :cover_image_url)"
)

_INSERT_AUTHOR = text(
    "INSERT INTO book_authors (book_id, author_id, author_order, role) "
    "VALUES (:book_id, :author_id, :author_order, :role)"
)

_DELETE_AUTHORS = text("DELETE FROM book_authors WHERE book_id = :book_id")

_DELETE = text("DELETE FROM books WHERE id = :book_id")

UPDATABLE = (
    "title",
    "subtitle",
    "isbn13",
    "category_id",
    "publisher_id",
    "publish_year",
    "edition",
    "language",
    "page_count",
    "description",
    "cover_image_url",
)


class BookRepository:
    """Truy van bang books. Khong chua nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    # --- Doc -----------------------------------------------------------------

    async def get(self, book_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"book_id": book_id})

    async def exists(self, book_id: int) -> bool:
        return await self.db.fetch_one(_EXISTS, {"book_id": book_id}) is not None

    async def search(
        self,
        *,
        q: str | None,
        category_id: int | None,
        author_id: int | None,
        publisher_id: int | None,
        language: str | None,
        available_only: bool,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        # Chi ghep cac doan WHERE viet san; gia tri luon di qua tham so :ten.
        conditions: list[str] = []
        params: dict[str, Any] = {}
        if q:
            conditions.append(
                "(b.title LIKE :q ESCAPE '!' OR b.isbn13 LIKE :q ESCAPE '!' "
                "OR EXISTS (SELECT 1 FROM book_authors ba JOIN authors a ON a.id = ba.author_id "
                "WHERE ba.book_id = b.id "
                "AND (a.full_name LIKE :q ESCAPE '!' OR a.pen_name LIKE :q ESCAPE '!')))"
            )
            params["q"] = like_pattern(q)
        if category_id is not None:
            # Danh muc toi da 3 cap: lay chinh no, con, va chau.
            conditions.append(
                "b.category_id IN ("
                "SELECT id FROM categories WHERE id = :category_id OR parent_id = :category_id "
                "OR parent_id IN (SELECT id FROM categories WHERE parent_id = :category_id))"
            )
            params["category_id"] = category_id
        if author_id is not None:
            conditions.append(
                "EXISTS (SELECT 1 FROM book_authors ba "
                "WHERE ba.book_id = b.id AND ba.author_id = :author_id)"
            )
            params["author_id"] = author_id
        if publisher_id is not None:
            conditions.append("b.publisher_id = :publisher_id")
            params["publisher_id"] = publisher_id
        if language:
            conditions.append("b.language = :language")
            params["language"] = language
        if available_only:
            conditions.append(
                "EXISTS (SELECT 1 FROM book_copies bc "
                "WHERE bc.book_id = b.id AND bc.status = 'AVAILABLE')"
            )
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM books b {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_SUMMARY_COLUMNS} {_FROM} {where} "
            "ORDER BY b.title, b.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def authors_of(self, book_ids: Iterable[int]) -> dict[int, list[Row]]:
        """book_id -> danh sach tac gia theo author_order."""
        ids = list(book_ids)
        if not ids:
            return {}
        result: dict[int, list[Row]] = {book_id: [] for book_id in ids}
        for row in await self.db.fetch_all(_AUTHORS_OF, {"book_ids": ids}):
            result[row.pop("book_id")].append(row)
        return result

    async def copies_by_status(self, book_id: int) -> dict[str, int]:
        rows = await self.db.fetch_all(_COPIES_BY_STATUS, {"book_id": book_id})
        return {row["status"]: int(row["n"]) for row in rows}

    # --- Ghi: chua commit ----------------------------------------------------

    async def insert(self, values: Mapping[str, Any]) -> int:
        """Moi cot trong _INSERT phai co mat trong values (None neu bo trong)."""
        return await self.db.insert(_INSERT, values)

    async def update(self, book_id: int, values: Mapping[str, Any]) -> int:
        """UPDATE cac cot co trong values. Tra ve so dong khop (0 = khong co sach)."""
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE books SET {sets}, updated_at = CURRENT_TIMESTAMP WHERE id = :book_id",
            {**values, "book_id": book_id},
        )

    async def touch(self, book_id: int) -> int:
        return await self.db.execute(
            "UPDATE books SET updated_at = CURRENT_TIMESTAMP WHERE id = :book_id",
            {"book_id": book_id},
        )

    async def replace_authors(self, book_id: int, authors: list[tuple[int, str]]) -> None:
        """Xoa het roi chen lai. Thu tu trong list = author_order (1, 2, ...)."""
        await self.db.execute(_DELETE_AUTHORS, {"book_id": book_id})
        rows = [
            {"book_id": book_id, "author_id": author_id, "author_order": order, "role": role}
            for order, (author_id, role) in enumerate(authors, start=1)
        ]
        if rows:
            await self.db.execute(_INSERT_AUTHOR, rows)

    async def delete(self, book_id: int) -> int:
        """Con ban sao / dat cho -> IntegrityError (FK RESTRICT)."""
        return await self.db.execute(_DELETE, {"book_id": book_id})
