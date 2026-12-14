"""Dependency dung trong router cua billing-service."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.services.fine_service import FineService
from app.services.payment_service import PaymentService
from common.security import CurrentUser, Role, build_get_current_user, make_require_roles
from common.sql import SqlDb, get_db

get_current_user = build_get_current_user(settings.jwt_public_key)
require_roles = make_require_roles(get_current_user)

DbDep = Annotated[SqlDb, Depends(get_db)]
AnyUser = Annotated[CurrentUser, Depends(get_current_user)]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.LIBRARIAN))]
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def get_fine_service(db: DbDep) -> FineService:
    return FineService(db)


def get_payment_service(db: DbDep) -> PaymentService:
    return PaymentService(db)


FineServiceDep = Annotated[FineService, Depends(get_fine_service)]
PaymentServiceDep = Annotated[PaymentService, Depends(get_payment_service)]
