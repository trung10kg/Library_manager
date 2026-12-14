from __future__ import annotations

from typing import NoReturn

from sqlalchemy.exc import IntegrityError

from app.repositories.book_repo import BookRepository
from app.schemas.catalog import (
    BookAuthorIn,
    BookAuthorOut,
    BookCreate,
    BookDetailOut,
    BookOut,
    BookUpdate,
    CopyStatus,
)
from common.errors import AppError
from common.pagination import Page, PageParams
from common.patch import patch_values
from common.sql import Row, SqlDb, violates

# Rang buoc trong DB -> loi tra cho client. Thu tu khong quan trong: moi
# IntegrityError chi nhac mot constraint.
_WRITE_ERRORS = (
    ("ux_books_isbn13", 409, "isbn_taken", "ISBN da ton tai"),
    ("fk_books_category", 404, "category_not_found", "Khong tim thay danh muc"),
    ("fk_books_publisher", 404, "publisher_not_found", "Khong tim thay nha xuat ban"),
    ("fk_book_authors_author", 404, "author_not_found", "Khong tim thay tac gia"),
)


class BookService:
    """Dau sach: tra cuu (moi nguoi), them/sua/xoa (thu thu)."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.books = BookRepository(db)

    # --- Doc -----------------------------------------------------------------

    async def search(
        self,
        params: PageParams,
        *,
        q: str | None,
        category_id: int | None,
        author_id: int | None,
        publisher_id: int | None,
        language: str | None,
        available_only: bool,
    ) -> Page[BookOut]:
        rows, total = await self.books.search(
            q=q,
            category_id=category_id,
            author_id=author_id,
            publisher_id=publisher_id,
            language=language,
            available_only=available_only,
            offset=params.offset,
            limit=params.limit,
        )
        authors = await self.books.authors_of(row["id"] for row in rows)
        items = [BookOut.model_validate({**row, "authors": authors[row["id"]]}) for row in rows]
        return Page.build(items, total, params)

    async def get(self, book_id: int) -> BookDetailOut:
        row = await self.books.get(book_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay dau sach")
        return await self._detail(row)

    # --- Ghi (thu thu) -------------------------------------------------------

    async def create(self, data: BookCreate) -> BookDetailOut:
        values = data.model_dump(exclude={"authors"})
        try:
            book_id = await self.books.insert(values)
            await self.books.replace_authors(book_id, _author_pairs(data.authors))
        except IntegrityError as exc:
            await self._write_failed(exc)
        await self.db.commit()
        return await self.get(book_id)

    async def update(self, book_id: int, data: BookUpdate) -> BookDetailOut:
        values = patch_values(data, not_null=("title", "language"), exclude={"authors"})
        try:
            if values:
                found = await self.books.update(book_id, values)
            else:
                found = await self.books.touch(book_id)
            if not found:
                raise AppError(404, "not_found", "Khong tim thay dau sach")
            if data.authors is not None:
                await self.books.replace_authors(book_id, _author_pairs(data.authors))
        except IntegrityError as exc:
            await self._write_failed(exc)
        await self.db.commit()
        return await self.get(book_id)

    async def delete(self, book_id: int) -> None:
        try:
            deleted = await self.books.delete(book_id)
        except IntegrityError as exc:
            await self.db.rollback()
            if violates(exc, "fk_copies_book"):
                raise AppError(
                    409, "book_has_copies", "Dau sach con ban sao, hay thanh ly ban sao truoc"
                ) from None
            if violates(exc, "fk_reservations_book"):
                raise AppError(
                    409, "book_has_reservations", "Dau sach dang co luot dat cho"
                ) from None
            raise
        if not deleted:
            raise AppError(404, "not_found", "Khong tim thay dau sach")
        await self.db.commit()

    # --- Noi bo --------------------------------------------------------------

    async def _detail(self, row: Row) -> BookDetailOut:
        authors = await self.books.authors_of([row["id"]])
        counts = await self.books.copies_by_status(row["id"])
        return BookDetailOut.model_validate(
            {
                **row,
                "authors": [BookAuthorOut.model_validate(a) for a in authors[row["id"]]],
                "copies_by_status": {s: counts.get(s, 0) for s in CopyStatus},
            }
        )

    async def _write_failed(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        for constraint, status, code, detail in _WRITE_ERRORS:
            if violates(exc, constraint):
                raise AppError(status, code, detail) from None
        raise exc


def _author_pairs(authors: list[BookAuthorIn]) -> list[tuple[int, str]]:
    return [(a.author_id, a.role) for a in authors]
