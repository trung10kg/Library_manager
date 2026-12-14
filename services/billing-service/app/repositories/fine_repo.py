"""Bang fines (+ doc payments cua khoan phat). SQL thuan, ket qua la dict - khong ORM."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb

_FINE_COLUMNS = (
    "fines.id, fines.loan_item_id, fines.reader_id, fines.fine_type, fines.amount, "
    "fines.status, fines.issued_at, fines.notes"
)

_GET = text(f"SELECT {_FINE_COLUMNS} FROM fines WHERE fines.id = :fine_id")

# Khoa dong fine toi het transaction: moi thao tac doi tien (nop, mien) deu di
# qua day, nen hai thu thu thao tac cung luc tren mot khoan se chay noi tiep.
_GET_FOR_UPDATE = text(f"SELECT {_FINE_COLUMNS} FROM fines WHERE fines.id = :fine_id FOR UPDATE")

_PAYMENTS_OF = text(
    "SELECT id, fine_id, amount, paid_at, method, staff_id, notes FROM payments "
    "WHERE fine_id = :fine_id ORDER BY id"
)

_PAID_TOTALS = text(
    "SELECT fine_id, SUM(amount) AS paid FROM payments WHERE fine_id IN :fine_ids GROUP BY fine_id"
).bindparams(bindparam("fine_ids", expanding=True))

# Chi khoan UNPAID con no. Subquery tuong quan dung idx_payments_fine thay vi
# gom nhom ca bang payments.
_OUTSTANDING = text(
    "SELECT COUNT(*) AS unpaid_count, "
    "COALESCE(SUM(fines.amount - COALESCE("
    "(SELECT SUM(p.amount) FROM payments p WHERE p.fine_id = fines.id), 0)), 0) AS outstanding "
    "FROM fines WHERE fines.reader_id = :reader_id AND fines.status = 'UNPAID'"
)

_INSERT = text(
    "INSERT INTO fines (reader_id, loan_item_id, fine_type, amount, status, notes) "
    "VALUES (:reader_id, :loan_item_id, :fine_type, :amount, :status, :notes)"
)

_SET_STATUS = text("UPDATE fines SET status = :status WHERE id = :fine_id")

_SET_STATUS_AND_NOTES = text(
    "UPDATE fines SET status = :status, notes = :notes WHERE id = :fine_id"
)


class FineRepository:
    """Truy van bang fines. Khong chua nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get(
        self, fine_id: int, *, with_payments: bool = False, for_update: bool = False
    ) -> Row | None:
        """Mot khoan phat (dict). with_payments: them khoa "payments" = cac lan nop."""
        row = await self.db.fetch_one(_GET_FOR_UPDATE if for_update else _GET, {"fine_id": fine_id})
        if row is not None and with_payments:
            row["payments"] = await self.db.fetch_all(_PAYMENTS_OF, {"fine_id": fine_id})
        return row

    async def search(
        self,
        *,
        reader_id: int | None,
        status: str | None,
        fine_type: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        # Chi ghep cac doan WHERE viet san; gia tri luon di qua tham so :ten.
        conditions: list[str] = []
        params: dict[str, object] = {}
        if reader_id is not None:
            conditions.append("fines.reader_id = :reader_id")
            params["reader_id"] = reader_id
        if status:
            conditions.append("fines.status = :status")
            params["status"] = status
        if fine_type:
            conditions.append("fines.fine_type = :fine_type")
            params["fine_type"] = fine_type
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM fines {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_FINE_COLUMNS} FROM fines {where} "
            "ORDER BY fines.issued_at DESC, fines.id DESC LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def paid_totals(self, fine_ids: Iterable[int]) -> dict[int, Decimal]:
        """fine_id -> tong da nop. Khoan chua nop dong nao khong co trong dict."""
        ids = list(fine_ids)
        if not ids:
            return {}
        rows = await self.db.fetch_all(_PAID_TOTALS, {"fine_ids": ids})
        return {int(r["fine_id"]): r["paid"] for r in rows}

    # --- Ghi: chua commit, service quyet dinh transaction --------------------

    async def insert(
        self,
        *,
        reader_id: int,
        loan_item_id: int | None,
        fine_type: str,
        amount: Decimal,
        status: str,
        notes: str | None,
    ) -> int:
        """INSERT mot khoan phat, tra ve id moi. Sai reader/loan_item -> IntegrityError."""
        return await self.db.insert(
            _INSERT,
            {
                "reader_id": reader_id,
                "loan_item_id": loan_item_id,
                "fine_type": fine_type,
                "amount": amount,
                "status": status,
                "notes": notes,
            },
        )

    async def set_status(self, fine_id: int, status: str) -> None:
        await self.db.execute(_SET_STATUS, {"fine_id": fine_id, "status": status})

    async def set_status_and_notes(self, fine_id: int, status: str, notes: str | None) -> None:
        await self.db.execute(
            _SET_STATUS_AND_NOTES, {"fine_id": fine_id, "status": status, "notes": notes}
        )

    async def outstanding(self, reader_id: int) -> tuple[int, Decimal]:
        """(so khoan UNPAID, tong con no) cua mot ban doc."""
        row = await self.db.fetch_one(_OUTSTANDING, {"reader_id": reader_id})
        assert row is not None  # COUNT/SUM luon tra mot dong
        return int(row["unpaid_count"]), Decimal(row["outstanding"])
