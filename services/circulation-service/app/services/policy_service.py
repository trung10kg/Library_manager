"""Chinh sach muon (loan_policies) va bao cao qua han."""

from __future__ import annotations

from app.repositories.loan_repo import LoanRepository
from app.repositories.policy_repo import PolicyRepository
from app.schemas.circulation import OverdueItemOut, OverduePage, PolicyOut, PolicyUpdate
from app.services._common import today
from common.errors import AppError
from common.pagination import PageParams
from common.patch import patch_values
from common.sql import SqlDb


class PolicyService:
    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.policies = PolicyRepository(db)

    async def all(self) -> list[PolicyOut]:
        return [PolicyOut.model_validate(r) for r in await self.policies.all()]

    async def get(self, policy_id: int) -> PolicyOut:
        row = await self.policies.get(policy_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay chinh sach")
        return PolicyOut.model_validate(row)

    async def update(self, policy_id: int, data: PolicyUpdate) -> PolicyOut:
        """Doi chinh sach chi anh huong phieu muon MOI - phieu cu da chot han tra."""
        values = patch_values(
            data,
            not_null=(
                "max_loan_items",
                "loan_period_days",
                "max_renewals",
                "renewal_period_days",
                "fine_per_day",
                "max_reservations",
                "is_active",
            ),
        )
        if values:
            if not await self.policies.update(policy_id, values):
                raise AppError(404, "not_found", "Khong tim thay chinh sach")
            await self.db.commit()
        return await self.get(policy_id)


class ReportService:
    def __init__(self, db: SqlDb) -> None:
        self.loans = LoanRepository(db)

    async def overdue(
        self, params: PageParams, *, reader_id: int | None, min_days: int
    ) -> OverduePage:
        as_of = today()
        rows, total, amount = await self.loans.overdue(
            today=as_of,
            reader_id=reader_id,
            min_days=min_days,
            offset=params.offset,
            limit=params.limit,
        )
        return OverduePage(
            items=[OverdueItemOut.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            size=params.size,
            total_estimated_fine=amount,
            as_of=as_of,
        )
