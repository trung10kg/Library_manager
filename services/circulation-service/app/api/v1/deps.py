"""Dependency dung trong router cua circulation-service.

Khong ORM: moi request nhan mot SqlDb. Upstreams (HTTP client sang catalog /
reader / billing) va EventBus tao mot lan trong lifespan, nam o app.state.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.clients import Upstreams
from app.core.config import settings
from app.events.publisher import EventBus
from app.services.loan_service import LoanService
from app.services.policy_service import PolicyService, ReportService
from app.services.reservation_service import ReservationService
from common.security import CurrentUser, Role, build_get_current_user, make_require_roles
from common.sql import SqlDb, get_db

get_current_user = build_get_current_user(settings.jwt_public_key)
require_roles = make_require_roles(get_current_user)

DbDep = Annotated[SqlDb, Depends(get_db)]
AnyUser = Annotated[CurrentUser, Depends(get_current_user)]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.LIBRARIAN))]
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def get_upstreams(request: Request) -> Upstreams:
    return request.app.state.upstreams


def get_bus(request: Request) -> EventBus:
    return request.app.state.bus


UpstreamsDep = Annotated[Upstreams, Depends(get_upstreams)]
BusDep = Annotated[EventBus, Depends(get_bus)]


def get_loan_service(db: DbDep, upstreams: UpstreamsDep, bus: BusDep) -> LoanService:
    return LoanService(db, upstreams, bus)


def get_reservation_service(db: DbDep, upstreams: UpstreamsDep) -> ReservationService:
    return ReservationService(db, upstreams)


def get_policy_service(db: DbDep) -> PolicyService:
    return PolicyService(db)


def get_report_service(db: DbDep) -> ReportService:
    return ReportService(db)


LoanServiceDep = Annotated[LoanService, Depends(get_loan_service)]
ReservationServiceDep = Annotated[ReservationService, Depends(get_reservation_service)]
PolicyServiceDep = Annotated[PolicyService, Depends(get_policy_service)]
ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]
