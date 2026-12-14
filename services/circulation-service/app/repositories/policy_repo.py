"""Bang loan_policies - noi quy muon theo loai ban doc. SQL thuan."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from common.sql import Row, SqlDb, set_clause

_COLUMNS = """
    id, reader_type, max_loan_items, loan_period_days, max_renewals,
    renewal_period_days, fine_per_day, max_reservations, is_active, created_at
"""

_ALL = text(f"SELECT {_COLUMNS} FROM loan_policies ORDER BY id")

_GET = text(f"SELECT {_COLUMNS} FROM loan_policies WHERE id = :policy_id")

_FOR_READER_TYPE = text(
    f"SELECT {_COLUMNS} FROM loan_policies WHERE reader_type = :reader_type AND is_active = TRUE"
)

UPDATABLE = (
    "max_loan_items",
    "loan_period_days",
    "max_renewals",
    "renewal_period_days",
    "fine_per_day",
    "max_reservations",
    "is_active",
)


class PolicyRepository:
    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def all(self) -> list[Row]:
        return await self.db.fetch_all(_ALL)

    async def get(self, policy_id: int) -> Row | None:
        return await self.db.fetch_one(_GET, {"policy_id": policy_id})

    async def for_reader_type(self, reader_type: str) -> Row | None:
        """Chinh sach dang ap dung cho loai ban doc (moi loai toi da mot - UNIQUE)."""
        return await self.db.fetch_one(_FOR_READER_TYPE, {"reader_type": reader_type})

    async def update(self, policy_id: int, values: Mapping[str, Any]) -> int:
        sets = set_clause(values, UPDATABLE)
        return await self.db.execute(
            f"UPDATE loan_policies SET {sets} WHERE id = :policy_id",
            {**values, "policy_id": policy_id},
        )
