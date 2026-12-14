"""Truy cap DB bang SQL thuan - KHONG ORM.

Tuong tu SqlConnection + SqlCommand ben ADO.NET: viet cau SQL bang tay, tham
so di qua `:ten` (khong bao gio noi chuoi gia tri vao SQL), ket qua tra ve la
dict. Khong co model, khong co identity map, khong co session.add.

Moi request mot SqlDb (mot connection, mot transaction). Tang service goi
commit()/rollback(); repository chi goi fetch_*/execute/insert.

    _GET = text("SELECT id, title FROM books WHERE id = :book_id")
    row = await db.fetch_one(_GET, {"book_id": 5})   # -> {"id": 5, "title": ...} | None
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Collection, Mapping, Sequence
from typing import Any

from sqlalchemy import CursorResult, TextClause, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncTransaction

from common.db import get_engine

Params = Mapping[str, Any] | Sequence[Mapping[str, Any]] | None
Row = dict[str, Any]


def _sql(statement: str | TextClause) -> TextClause:
    return text(statement) if isinstance(statement, str) else statement


def like_pattern(value: str) -> str:
    """Chuoi nguoi dung go -> mau LIKE '%...%', dung voi `LIKE :q ESCAPE '!'`.

    % va _ nguoi dung go vao la ky tu thuong, khong phai wildcard.
    """
    escaped = value.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def set_clause(values: Mapping[str, Any], allowed: Collection[str]) -> str:
    """'col_a = :col_a, col_b = :col_b' cho UPDATE mot phan (PATCH).

    Ten cot chi lay tu `allowed` - danh sach viet san trong repository, khong
    bao gio tu du lieu nguoi dung. Gia tri van di qua tham so :ten.
    """
    unknown = set(values) - set(allowed)
    if unknown:
        raise ValueError(f"Cot khong duoc phep cap nhat: {', '.join(sorted(unknown))}")
    return ", ".join(f"{column} = :{column}" for column in values)


def violates(exc: IntegrityError, constraint: str) -> bool:
    """IntegrityError cua MySQL co nhac ten constraint nay khong.

    MySQL ghi ten constraint trong thong diep: "Duplicate entry ... for key
    'books.ux_books_isbn13'", "... CONSTRAINT `fk_copies_book` FOREIGN KEY ...".
    """
    return constraint in str(exc.orig)


class SqlDb:
    """Mot connection va transaction cua no.

    savepoint=True chi dung trong test: test mo san mot transaction ngoai,
    commit() cua service chi release savepoint, het test thi rollback ca
    transaction ngoai - DB sach cho test sau.
    """

    def __init__(self, conn: AsyncConnection, *, savepoint: bool = False) -> None:
        self.conn = conn
        self._savepoint_mode = savepoint
        self._nested: AsyncTransaction | None = None

    async def _begin(self) -> None:
        # Che do thuong: AsyncConnection tu BEGIN o cau lenh dau tien.
        if self._savepoint_mode and (self._nested is None or not self._nested.is_active):
            self._nested = await self.conn.begin_nested()

    # --- Doc -----------------------------------------------------------------

    async def fetch_all(self, statement: str | TextClause, params: Params = None) -> list[Row]:
        """Moi dong la mot dict {ten_cot: gia_tri}."""
        await self._begin()
        result = await self.conn.execute(_sql(statement), params or {})
        return [dict(row) for row in result.mappings()]

    async def fetch_one(self, statement: str | TextClause, params: Params = None) -> Row | None:
        """Dong dau tien, hoac None neu khong co dong nao."""
        await self._begin()
        result = await self.conn.execute(_sql(statement), params or {})
        row = result.mappings().first()
        return dict(row) if row is not None else None

    async def fetch_value(self, statement: str | TextClause, params: Params = None) -> Any:
        """Cot dau tien cua dong dau tien (COUNT, SUM, EXISTS...)."""
        await self._begin()
        result = await self.conn.execute(_sql(statement), params or {})
        return result.scalar()

    # --- Ghi -----------------------------------------------------------------

    async def execute(self, statement: str | TextClause, params: Params = None) -> int:
        """UPDATE/DELETE/INSERT. Tra ve so dong bi anh huong (rowcount).

        params la list -> executemany (chen nhieu dong mot lan).
        """
        await self._begin()
        result: CursorResult[Any] = await self.conn.execute(_sql(statement), params or {})
        return result.rowcount

    async def insert(self, statement: str | TextClause, params: Params = None) -> int:
        """INSERT mot dong, tra ve id AUTO_INCREMENT vua sinh (LAST_INSERT_ID)."""
        await self._begin()
        result: CursorResult[Any] = await self.conn.execute(_sql(statement), params or {})
        return int(result.lastrowid)

    # --- Transaction ---------------------------------------------------------

    async def commit(self) -> None:
        if self._savepoint_mode:
            if self._nested is not None and self._nested.is_active:
                await self._nested.commit()
            self._nested = None
            return
        await self.conn.commit()

    async def rollback(self) -> None:
        if self._savepoint_mode:
            if self._nested is not None and self._nested.is_active:
                await self._nested.rollback()
            self._nested = None
            return
        await self.conn.rollback()


async def get_db() -> AsyncIterator[SqlDb]:
    """Dependency FastAPI: moi request mot connection rieng.

    Khong commit o day - transaction do tang service quan ly. Request ket thuc
    ma chua commit thi dong connection se rollback.
    """
    async with get_engine().connect() as conn:
        yield SqlDb(conn)
