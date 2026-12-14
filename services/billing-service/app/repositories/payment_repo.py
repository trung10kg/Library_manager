from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import text

from common.sql import Row, SqlDb

_PAYMENT_COLUMNS = (
    "payments.id, payments.fine_id, payments.amount, payments.paid_at, payments.method, "
    "payments.staff_id, payments.notes"
)

_PAID_TOTAL = text("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE fine_id = :fine_id")

_INSERT = text(
    "INSERT INTO payments (fine_id, amount, method, staff_id, notes) "
    "VALUES (:fine_id, :amount, :method, :staff_id, :notes)"
)


class PaymentRepository:
    """Truy van bang payments. SQL thuan, ket qua la dict. Khong nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def insert(
        self,
        *,
        fine_id: int,
        amount: Decimal,
        method: str,
        staff_id: int | None,
        notes: str | None,
    ) -> int:
        """INSERT mot lan nop tien, tra ve id moi. staff_id khong ton tai -> IntegrityError."""
        return await self.db.insert(
            _INSERT,
            {
                "fine_id": fine_id,
                "amount": amount,
                "method": method,
                "staff_id": staff_id,
                "notes": notes,
            },
        )

    async def paid_total(self, fine_id: int) -> Decimal:
        return Decimal(await self.db.fetch_value(_PAID_TOTAL, {"fine_id": fine_id}) or 0)

    async def search(
        self,
        *,
        paid_from: datetime | None,
        paid_before: datetime | None,
        method: str | None,
        staff_id: int | None,
        reader_id: int | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int, Decimal]:
        """(trang ket qua, tong so dong, tong tien cua moi dong khop).

        paid_from bao gom, paid_before khong bao gom - [paid_from, paid_before).
        """
        conditions: list[str] = []
        params: dict[str, object] = {}
        if paid_from is not None:
            conditions.append("payments.paid_at >= :paid_from")
            params["paid_from"] = paid_from
        if paid_before is not None:
            conditions.append("payments.paid_at < :paid_before")
            params["paid_before"] = paid_before
        if method:
            conditions.append("payments.method = :method")
            params["method"] = method
        if staff_id is not None:
            conditions.append("payments.staff_id = :staff_id")
            params["staff_id"] = staff_id
        if reader_id is not None:
            conditions.append("fines.reader_id = :reader_id")
            params["reader_id"] = reader_id
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        source = "payments JOIN fines ON fines.id = payments.fine_id"

        summary = await self.db.fetch_one(
            f"SELECT COUNT(*) AS n, COALESCE(SUM(payments.amount), 0) AS total "
            f"FROM {source} {where}",
            params,
        )
        assert summary is not None  # COUNT/SUM luon tra mot dong
        rows = await self.db.fetch_all(
            f"SELECT {_PAYMENT_COLUMNS} FROM {source} {where} "
            "ORDER BY payments.paid_at DESC, payments.id DESC LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(summary["n"]), Decimal(summary["total"])
