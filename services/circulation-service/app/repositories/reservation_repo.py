"""Bang reservations - dat cho theo DAU SACH. SQL thuan, ket qua la dict.

PENDING  : dang xep hang cho sach ve.
READY    : da co ban sao giu cho (copy_id), het han luc expires_at.
FULFILLED: nguoi dat da muon ban duoc giu.
CANCELLED / EXPIRED: ket thuc.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb

_COLUMNS = """
    r.id, r.reader_id, r.book_id, r.copy_id, r.reserved_at, r.status, r.expires_at, r.notes,
    (SELECT COUNT(*) FROM reservations q
      WHERE q.book_id = r.book_id AND q.status = 'PENDING'
        AND (q.reserved_at < r.reserved_at OR (q.reserved_at = r.reserved_at AND q.id < r.id))
    ) + 1 AS queue_position
"""

_GET = text(f"SELECT {_COLUMNS} FROM reservations r WHERE r.id = :reservation_id")
_GET_FOR_UPDATE = text(
    "SELECT id, reader_id, book_id, copy_id, status, expires_at "
    "FROM reservations WHERE id = :reservation_id FOR UPDATE"
)

_INSERT = text(
    "INSERT INTO reservations (reader_id, book_id, status, notes) "
    "VALUES (:reader_id, :book_id, 'PENDING', :notes)"
)

_COUNT_ACTIVE_OF_READER = text(
    "SELECT COUNT(*) FROM reservations "
    "WHERE reader_id = :reader_id AND status IN ('PENDING', 'READY')"
)

_COUNT_PENDING_OF_BOOK = text(
    "SELECT COUNT(*) FROM reservations WHERE book_id = :book_id AND status = 'PENDING'"
)

# Nguoi dat som nhat dang cho dau sach - khoa dong de hai lan tra sach cung
# luc khong giao cung mot luot dat cho cho hai ban sao.
_OLDEST_PENDING = text(
    "SELECT id, reader_id, book_id FROM reservations "
    "WHERE book_id = :book_id AND status = 'PENDING' "
    "ORDER BY reserved_at, id LIMIT 1 FOR UPDATE"
)

_READY_FOR = text(
    "SELECT id, reader_id, book_id, copy_id FROM reservations "
    "WHERE reader_id = :reader_id AND copy_id = :copy_id AND status = 'READY' FOR UPDATE"
)

_SET_READY = text(
    "UPDATE reservations SET status = 'READY', copy_id = :copy_id, expires_at = :expires_at "
    "WHERE id = :reservation_id AND status = 'PENDING'"
)

_TRANSITION = text(
    "UPDATE reservations SET status = :to_status "
    "WHERE id = :reservation_id AND status IN :from_statuses"
).bindparams(bindparam("from_statuses", expanding=True))

_EXPIRED_READY = text(
    "SELECT id FROM reservations "
    "WHERE status = 'READY' AND expires_at < :now ORDER BY expires_at, id"
)


class ReservationRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get(self, reservation_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"reservation_id": reservation_id})

    async def get_for_update(self, reservation_id: int) -> Row | None:
        return await self.db.fetch_one(_GET_FOR_UPDATE, {"reservation_id": reservation_id})

    async def search(
        self,
        *,
        reader_id: int | None,
        book_id: int | None,
        status: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        conditions: list[str] = []
        params: dict[str, Any] = {}
        if reader_id is not None:
            conditions.append("r.reader_id = :reader_id")
            params["reader_id"] = reader_id
        if book_id is not None:
            conditions.append("r.book_id = :book_id")
            params["book_id"] = book_id
        if status:
            conditions.append("r.status = :status")
            params["status"] = status
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM reservations r {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_COLUMNS} FROM reservations r {where} "
            "ORDER BY r.reserved_at DESC, r.id DESC LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, int(total or 0)

    async def insert(self, *, reader_id: int, book_id: int, notes: str | None) -> int:
        """Da co luot PENDING/READY cung dau sach -> IntegrityError (ux_reservations_active)."""
        return await self.db.insert(
            _INSERT, {"reader_id": reader_id, "book_id": book_id, "notes": notes}
        )

    async def count_active_of_reader(self, reader_id: int) -> int:
        return int(
            await self.db.fetch_value(_COUNT_ACTIVE_OF_READER, {"reader_id": reader_id}) or 0
        )

    async def count_pending_of_book(self, book_id: int) -> int:
        return int(await self.db.fetch_value(_COUNT_PENDING_OF_BOOK, {"book_id": book_id}) or 0)

    async def oldest_pending(self, book_id: int) -> Row | None:
        return await self.db.fetch_one(_OLDEST_PENDING, {"book_id": book_id})

    async def ready_for(self, reader_id: int, copy_id: int) -> Row | None:
        """Luot dat READY cua dung ban doc nay, dang giu dung ban sao nay."""
        return await self.db.fetch_one(_READY_FOR, {"reader_id": reader_id, "copy_id": copy_id})

    async def set_ready(self, reservation_id: int, *, copy_id: int, expires_at: datetime) -> bool:
        changed = await self.db.execute(
            _SET_READY,
            {"reservation_id": reservation_id, "copy_id": copy_id, "expires_at": expires_at},
        )
        return changed == 1

    async def transition(
        self, reservation_id: int, *, to_status: str, from_statuses: Collection[str]
    ) -> bool:
        changed = await self.db.execute(
            _TRANSITION,
            {
                "reservation_id": reservation_id,
                "to_status": to_status,
                "from_statuses": list(from_statuses),
            },
        )
        return changed == 1

    async def expired_ready_ids(self, now: datetime) -> list[int]:
        return [row["id"] for row in await self.db.fetch_all(_EXPIRED_READY, {"now": now})]
