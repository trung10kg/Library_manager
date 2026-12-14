"""Dependency dung trong router cua reader-service.

Khong ORM: moi request nhan mot SqlDb (connection + transaction), service
chay SQL thuan qua repository.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.services.card_service import CardService
from app.services.reader_service import ReaderService
from common.security import CurrentUser, Role, build_get_current_user, make_require_roles
from common.sql import SqlDb, get_db

get_current_user = build_get_current_user(settings.jwt_public_key)
require_roles = make_require_roles(get_current_user)

DbDep = Annotated[SqlDb, Depends(get_db)]
AnyUser = Annotated[CurrentUser, Depends(get_current_user)]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.LIBRARIAN))]
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def get_reader_service(db: DbDep) -> ReaderService:
    return ReaderService(db)


def get_card_service(db: DbDep) -> CardService:
    return CardService(db)


ReaderServiceDep = Annotated[ReaderService, Depends(get_reader_service)]
CardServiceDep = Annotated[CardService, Depends(get_card_service)]
