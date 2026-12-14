"""Bang library_cards. SQL thuan, ket qua la dict."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from datetime import date

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb

# is_valid tinh ngay trong SQL: ACTIVE va chua qua ngay het han. Session MySQL
# chay UTC (common.db) nen CURRENT_DATE la ngay UTC.
_COLUMNS = """
    c.id, c.reader_id, c.card_number, c.issue_date, c.expiry_date, c.status, c.notes,
    c.created_at,
    (c.status = 'ACTIVE' AND c.expiry_date >= CURRENT_DATE) AS is_valid
"""

_GET = text(f"SELECT {_COLUMNS} FROM library_cards c WHERE c.id = :card_id")

_OF_READER = text(
    f"SELECT {_COLUMNS} FROM library_cards c WHERE c.reader_id = :reader_id ORDER BY c.id DESC"
)

_ACTIVE_OF = text(
    f"SELECT {_COLUMNS} FROM library_cards c "
    "WHERE c.reader_id IN :reader_ids AND c.status = 'ACTIVE'"
).bindparams(bindparam("reader_ids", expanding=True))

# card_number tam thoi (duy nhat) roi doi thanh TC-<id> ngay sau INSERT: id
# chi co sau khi chen. 'TMP-' + 26 ky tu = 30, vua cot VARCHAR(30).
_INSERT = text(
    "INSERT INTO library_cards (reader_id, card_number, issue_date, expiry_date, status, notes) "
    "VALUES (:reader_id, :card_number, CURRENT_DATE, :expiry_date, 'ACTIVE', :notes)"
)

_SET_GENERATED_NUMBER = text(
    "UPDATE library_cards SET card_number = CONCAT('TC-', LPAD(id, 4, '0')) WHERE id = :card_id"
)

# The ACTIVE da qua ngay het han -> EXPIRED. Chay truoc khi cap the moi de
# rang buoc "moi ban doc mot the ACTIVE" khong chan nham.
_EXPIRE_STALE = text(
    "UPDATE library_cards SET status = 'EXPIRED' "
    "WHERE reader_id = :reader_id AND status = 'ACTIVE' AND expiry_date < CURRENT_DATE"
)

_RENEW = text(
    "UPDATE library_cards SET status = 'ACTIVE', expiry_date = :expiry_date "
    "WHERE id = :card_id AND status IN ('ACTIVE', 'EXPIRED')"
)

# Doi trang thai NGUYEN TU tren trang thai cu - nhu book_copies ben catalog.
_TRANSITION = text(
    "UPDATE library_cards SET status = :to_status, notes = COALESCE(:notes, notes) "
    "WHERE id = :card_id AND status IN :from_statuses"
).bindparams(bindparam("from_statuses", expanding=True))


class CardRepository:
    """Truy van bang library_cards. Khong chua nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    # --- Doc -----------------------------------------------------------------

    async def get(self, card_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"card_id": card_id})

    async def of_reader(self, reader_id: int) -> list[Row]:
        """Moi the cua ban doc, moi nhat truoc."""
        return await self.db.fetch_all(_OF_READER, {"reader_id": reader_id})

    async def active_of(self, reader_ids: Iterable[int]) -> dict[int, Row]:
        """reader_id -> the ACTIVE (DB dam bao toi da mot)."""
        ids = list(reader_ids)
        if not ids:
            return {}
        rows = await self.db.fetch_all(_ACTIVE_OF, {"reader_ids": ids})
        return {row["reader_id"]: row for row in rows}

    # --- Ghi: chua commit ----------------------------------------------------

    async def expire_stale(self, reader_id: int) -> int:
        return await self.db.execute(_EXPIRE_STALE, {"reader_id": reader_id})

    async def insert(
        self, *, reader_id: int, card_number: str, expiry_date: date, notes: str | None
    ) -> int:
        """Da co the ACTIVE / trung so the / sai reader_id -> IntegrityError."""
        return await self.db.insert(
            _INSERT,
            {
                "reader_id": reader_id,
                "card_number": card_number,
                "expiry_date": expiry_date,
                "notes": notes,
            },
        )

    async def set_generated_number(self, card_id: int) -> None:
        await self.db.execute(_SET_GENERATED_NUMBER, {"card_id": card_id})

    async def renew(self, card_id: int, expiry_date: date) -> bool:
        changed = await self.db.execute(_RENEW, {"card_id": card_id, "expiry_date": expiry_date})
        return changed == 1

    async def transition(
        self,
        card_id: int,
        *,
        to_status: str,
        from_statuses: Collection[str],
        notes: str | None,
    ) -> bool:
        changed = await self.db.execute(
            _TRANSITION,
            {
                "card_id": card_id,
                "to_status": to_status,
                "from_statuses": list(from_statuses),
                "notes": notes,
            },
        )
        return changed == 1
