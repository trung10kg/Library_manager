"""Bang book_copies - tung cuon sach vat ly. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb, set_clause

_COLUMNS = """
    bc.id, bc.book_id, b.title AS book_title, bc.barcode, bc.shelf_id, s.code AS shelf_code,
    bc.status, bc.condition_note, bc.acquired_date, bc.price, bc.created_at, bc.updated_at
"""

_FROM = """
    FROM book_copies bc
    JOIN books b ON b.id = bc.book_id
    LEFT JOIN shelves s ON s.id = bc.shelf_id
"""

_GET = text(f"SELECT {_COLUMNS} {_FROM} WHERE bc.id = :copy_id")

_STATUS_OF = text("SELECT status FROM book_copies WHERE id = :copy_id")

_INSERT = text(
    "INSERT INTO book_copies (book_id, barcode, shelf_id, status, condition_note, "
    "acquired_date, price) "
    "VALUES (:book_id, :barcode, :shelf_id, 'AVAILABLE', :condition_note, "
    "COALESCE(:acquired_date, CURRENT_DATE), :price)"
)

# Doi trang thai NGUYEN TU: chi doi khi trang thai hien tai nam trong
# from_statuses. Hai thu thu cung cho muon mot cuon: request sau khop 0 dong.
_TRANSITION = text(
    "UPDATE book_copies "
    "SET status = :to_status, "
    "    condition_note = COALESCE(:note, condition_note), "
    "    updated_at = CURRENT_TIMESTAMP "
    "WHERE id = :copy_id AND status IN :from_statuses"
).bindparams(bindparam("from_statuses", expanding=True))

UPDATABLE = ("shelf_id", "price", "condition_note")


class CopyRepository:
    """Truy van bang book_copies. Khong chua nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    # --- Doc -----------------------------------------------------------------

    async def get(self, copy_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"copy_id": copy_id})

    async def status_of(self, copy_id: int) -> str | None:
        return await self.db.fetch_value(_STATUS_OF, {"copy_id": copy_id})

    async def search(
        self,
        *,
        book_id: int | None,
        barcode: str | None,
        status: str | None,
        shelf_id: int | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        conditions: list[str] = []
        params: dict[str, Any] = {}
        if book_id is not None:
            conditions.append("bc.book_id = :book_id")
            params["book_id"] = book_id
        if barcode:
            # Quet ma vach o quay: khop chinh xac.
            conditions.append("bc.barcode = :barcode")
            params["barcode"] = barcode
        if status:
            conditions.append("bc.status = :status")
            params["status"] = status
        if shelf_id is not None:
            conditions.append("bc.shelf_id = :shelf_id")
            params["shelf_id"] = shelf_id
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM book_copies bc {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_COLUMNS} {_FROM} {where} ORDER BY bc.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    # --- Ghi: chua commit ----------------------------------------------------

    async def insert(
        self,
        *,
        book_id: int,
        barcode: str,
        shelf_id: int | None,
        condition_note: str | None,
        acquired_date: date | None,
        price: Decimal | None,
    ) -> int:
        """Trung barcode / sai book_id / sai shelf_id -> IntegrityError."""
        return await self.db.insert(
            _INSERT,
            {
                "book_id": book_id,
                "barcode": barcode,
                "shelf_id": shelf_id,
                "condition_note": condition_note,
                "acquired_date": acquired_date,
                "price": price,
            },
        )

    async def update(self, copy_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE book_copies SET {sets}, updated_at = CURRENT_TIMESTAMP WHERE id = :copy_id",
            {**values, "copy_id": copy_id},
        )

    async def transition(
        self,
        copy_id: int,
        *,
        to_status: str,
        from_statuses: Collection[str],
        note: str | None = None,
    ) -> bool:
        """True neu doi duoc. False: khong co ban sao, hoac trang thai khong khop."""
        changed = await self.db.execute(
            _TRANSITION,
            {
                "copy_id": copy_id,
                "to_status": to_status,
                "from_statuses": list(from_statuses),
                "note": note,
            },
        )
        return changed == 1
