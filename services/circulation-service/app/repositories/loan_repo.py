"""Bang loans, loan_items, loan_renewals. SQL thuan, ket qua la dict.

loans = phieu muon (mot lan ra quay), loan_items = tung cuon trong phieu. Han
tra, ngay tra, gia han deu tinh tren TUNG CUON.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from typing import Any

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb

# --- Khoa theo ban doc --------------------------------------------------------

# circulation khong so huu bang readers nen khong SELECT ... FOR UPDATE dong ban
# doc duoc. Dung khoa ten cua MySQL: hai thu thu cung cho mot nguoi muon thi
# xep hang, khong vuot gioi han so cuon. Khoa gan voi connection, phai nha.
_GET_LOCK = text("SELECT GET_LOCK(CONCAT('circulation:reader:', :reader_id), :timeout)")
_RELEASE_LOCK = text("SELECT RELEASE_LOCK(CONCAT('circulation:reader:', :reader_id))")

# --- Phieu muon -----------------------------------------------------------------

_LOAN_COLUMNS = """
    l.id, l.reader_id, l.library_card_id, l.policy_id, l.staff_id, l.loan_date, l.status,
    l.notes, l.created_at, l.updated_at
"""

_GET_LOAN = text(f"SELECT {_LOAN_COLUMNS} FROM loans l WHERE l.id = :loan_id")

_INSERT_LOAN = text(
    "INSERT INTO loans (reader_id, library_card_id, policy_id, staff_id, loan_date, status, notes) "
    "VALUES (:reader_id, :library_card_id, :policy_id, :staff_id, :loan_date, 'OPEN', :notes)"
)

# Tinh lai trang thai phieu tu cac cuon: tra het -> CLOSED, tra mot phan ->
# PARTIAL. Truoc migration 09 viec nay do trigger lam.
_REFRESH_LOAN_STATUS = text(
    "UPDATE loans SET "
    "  status = CASE "
    "    WHEN (SELECT COUNT(*) FROM loan_items WHERE loan_id = :loan_id "
    "          AND returned_at IS NULL) = 0 THEN 'CLOSED' "
    "    ELSE 'PARTIAL' END, "
    "  updated_at = CURRENT_TIMESTAMP "
    "WHERE id = :loan_id AND status IN ('OPEN', 'PARTIAL')"
)

# --- Tung cuon ------------------------------------------------------------------

# Kem chinh sach cua phieu: tinh phat, gia han ma khong can query them.
_ITEM_COLUMNS = """
    li.id, li.loan_id, li.copy_id, li.due_date, li.returned_at, li.return_condition, li.notes,
    li.created_at, l.reader_id, l.policy_id, p.fine_per_day, p.max_renewals,
    p.renewal_period_days,
    (SELECT COUNT(*) FROM loan_renewals r WHERE r.loan_item_id = li.id) AS renewal_count
"""

_ITEM_FROM = """
    FROM loan_items li
    JOIN loans l ON l.id = li.loan_id
    JOIN loan_policies p ON p.id = l.policy_id
"""

_GET_ITEM = text(f"SELECT {_ITEM_COLUMNS} {_ITEM_FROM} WHERE li.id = :item_id")
# FOR UPDATE OF li: chi khoa dong loan_items, khong khoa loans / loan_policies
# (khoa dong chinh sach se bat moi luot muon tra cung loai ban doc xep hang).
_GET_ITEM_FOR_UPDATE = text(
    f"SELECT {_ITEM_COLUMNS} {_ITEM_FROM} WHERE li.id = :item_id FOR UPDATE OF li"
)

# Mot ban sao chi co toi da mot dong chua tra (ux_items_open_copy).
_OPEN_ITEM_BY_COPY = text(
    f"SELECT {_ITEM_COLUMNS} {_ITEM_FROM} "
    "WHERE li.copy_id = :copy_id AND li.returned_at IS NULL FOR UPDATE OF li"
)

_ITEMS_OF = text(
    f"SELECT {_ITEM_COLUMNS} {_ITEM_FROM} WHERE li.loan_id IN :loan_ids ORDER BY li.id"
).bindparams(bindparam("loan_ids", expanding=True))

_COUNT_OPEN_ITEMS = text(
    "SELECT COUNT(*) FROM loan_items li JOIN loans l ON l.id = li.loan_id "
    "WHERE l.reader_id = :reader_id AND li.returned_at IS NULL"
)

_INSERT_ITEM = text(
    "INSERT INTO loan_items (loan_id, copy_id, due_date) VALUES (:loan_id, :copy_id, :due_date)"
)

# Chi danh dau tra khi CHUA tra: hai thu thu cung bam tra thi mot nguoi khop 0 dong.
_MARK_RETURNED = text(
    "UPDATE loan_items SET returned_at = :returned_at, return_condition = :condition, "
    "notes = COALESCE(:notes, notes) "
    "WHERE id = :item_id AND returned_at IS NULL"
)

# Gia han nguyen tu: chi doi khi han cu van dung nhu luc doc.
_EXTEND_DUE = text(
    "UPDATE loan_items SET due_date = :new_due "
    "WHERE id = :item_id AND due_date = :old_due AND returned_at IS NULL"
)

_INSERT_RENEWAL = text(
    "INSERT INTO loan_renewals (loan_item_id, old_due_date, new_due_date, staff_id) "
    "VALUES (:item_id, :old_due, :new_due, :staff_id)"
)

_RENEWALS_OF = text(
    "SELECT id, loan_item_id, old_due_date, new_due_date, renewed_at, staff_id "
    "FROM loan_renewals WHERE loan_item_id = :item_id ORDER BY id"
)

# --- Bao cao qua han ------------------------------------------------------------

_OVERDUE_FROM = """
    FROM loan_items li
    JOIN loans l ON l.id = li.loan_id
    JOIN loan_policies p ON p.id = l.policy_id
    WHERE li.returned_at IS NULL AND li.due_date < :today
"""


class LoanRepository:
    """Truy van bang loans / loan_items / loan_renewals. Khong nghiep vu."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    # --- Khoa ----------------------------------------------------------------

    async def lock_reader(self, reader_id: int, timeout_seconds: int = 10) -> bool:
        got = await self.db.fetch_value(
            _GET_LOCK, {"reader_id": reader_id, "timeout": timeout_seconds}
        )
        return got == 1

    async def unlock_reader(self, reader_id: int) -> None:
        await self.db.fetch_value(_RELEASE_LOCK, {"reader_id": reader_id})

    # --- Phieu muon ----------------------------------------------------------

    async def get_loan(self, loan_id: int) -> Row | None:
        return await self.db.fetch_one(_GET_LOAN, {"loan_id": loan_id})

    async def search_loans(
        self,
        *,
        reader_id: int | None,
        status: str | None,
        overdue_only: bool,
        today: date,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        conditions: list[str] = []
        params: dict[str, Any] = {"today": today}
        if reader_id is not None:
            conditions.append("l.reader_id = :reader_id")
            params["reader_id"] = reader_id
        if status:
            conditions.append("l.status = :status")
            params["status"] = status
        if overdue_only:
            conditions.append(
                "EXISTS (SELECT 1 FROM loan_items li WHERE li.loan_id = l.id "
                "AND li.returned_at IS NULL AND li.due_date < :today)"
            )
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM loans l {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_LOAN_COLUMNS} FROM loans l {where} "
            "ORDER BY l.loan_date DESC, l.id DESC LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def insert_loan(
        self,
        *,
        reader_id: int,
        library_card_id: int,
        policy_id: int,
        staff_id: int,
        loan_date: date,
        notes: str | None,
    ) -> int:
        return await self.db.insert(
            _INSERT_LOAN,
            {
                "reader_id": reader_id,
                "library_card_id": library_card_id,
                "policy_id": policy_id,
                "staff_id": staff_id,
                "loan_date": loan_date,
                "notes": notes,
            },
        )

    async def refresh_loan_status(self, loan_id: int) -> None:
        await self.db.execute(_REFRESH_LOAN_STATUS, {"loan_id": loan_id})

    # --- Tung cuon -----------------------------------------------------------

    async def get_item(self, item_id: int, *, for_update: bool = False) -> Row | None:
        sql = _GET_ITEM_FOR_UPDATE if for_update else _GET_ITEM
        return await self.db.fetch_one(sql, {"item_id": item_id})

    async def open_item_by_copy(self, copy_id: int) -> Row | None:
        """Dong dang muon cua ban sao, khoa toi het transaction."""
        return await self.db.fetch_one(_OPEN_ITEM_BY_COPY, {"copy_id": copy_id})

    async def items_of(self, loan_ids: Iterable[int]) -> dict[int, list[Row]]:
        ids = list(loan_ids)
        result: dict[int, list[Row]] = {loan_id: [] for loan_id in ids}
        if ids:
            for row in await self.db.fetch_all(_ITEMS_OF, {"loan_ids": ids}):
                result[row["loan_id"]].append(row)
        return result

    async def count_open_items(self, reader_id: int) -> int:
        return int(await self.db.fetch_value(_COUNT_OPEN_ITEMS, {"reader_id": reader_id}) or 0)

    async def insert_item(self, *, loan_id: int, copy_id: int, due_date: date) -> int:
        """Ban sao dang co dong chua tra khac -> IntegrityError (ux_items_open_copy)."""
        return await self.db.insert(
            _INSERT_ITEM, {"loan_id": loan_id, "copy_id": copy_id, "due_date": due_date}
        )

    async def mark_returned(
        self, item_id: int, *, returned_at: datetime, condition: str, notes: str | None
    ) -> bool:
        changed = await self.db.execute(
            _MARK_RETURNED,
            {
                "item_id": item_id,
                "returned_at": returned_at,
                "condition": condition,
                "notes": notes,
            },
        )
        return changed == 1

    async def extend_due(self, item_id: int, *, old_due: date, new_due: date) -> bool:
        changed = await self.db.execute(
            _EXTEND_DUE, {"item_id": item_id, "old_due": old_due, "new_due": new_due}
        )
        return changed == 1

    async def insert_renewal(
        self, *, item_id: int, old_due: date, new_due: date, staff_id: int
    ) -> int:
        return await self.db.insert(
            _INSERT_RENEWAL,
            {"item_id": item_id, "old_due": old_due, "new_due": new_due, "staff_id": staff_id},
        )

    async def renewals_of(self, item_id: int) -> list[Row]:
        return await self.db.fetch_all(_RENEWALS_OF, {"item_id": item_id})

    # --- Bao cao -------------------------------------------------------------

    async def overdue(
        self, *, today: date, reader_id: int | None, min_days: int, offset: int, limit: int
    ) -> tuple[list[Row], int, Any]:
        """(trang ket qua, tong so cuon, tong tien phat uoc tinh cua MOI dong khop)."""
        params: dict[str, Any] = {"today": today, "min_days": min_days}
        extra = " AND DATEDIFF(:today, li.due_date) >= :min_days"
        if reader_id is not None:
            extra += " AND l.reader_id = :reader_id"
            params["reader_id"] = reader_id
        summary = (
            await self.db.fetch_all(
                "SELECT COUNT(*) AS n, "
                "COALESCE(SUM(DATEDIFF(:today, li.due_date) * p.fine_per_day), 0) AS amount "
                f"{_OVERDUE_FROM}{extra}",
                params,
            )
        )[0]
        rows = await self.db.fetch_all(
            "SELECT li.id AS loan_item_id, li.loan_id, l.reader_id, li.copy_id, l.loan_date, "
            "li.due_date, DATEDIFF(:today, li.due_date) AS days_overdue, p.fine_per_day, "
            "DATEDIFF(:today, li.due_date) * p.fine_per_day AS estimated_fine "
            f"{_OVERDUE_FROM}{extra} "
            "ORDER BY li.due_date, li.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(summary["n"]), summary["amount"]
