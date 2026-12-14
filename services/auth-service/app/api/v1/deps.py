"""Dependency dung trong router cua auth-service."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from common.security import CurrentUser, Role, build_get_current_user, make_require_roles
from common.sql import SqlDb, get_db

get_current_user = build_get_current_user(settings.jwt_public_key)
require_roles = make_require_roles(get_current_user)

DbDep = Annotated[SqlDb, Depends(get_db)]
AnyUser = Annotated[CurrentUser, Depends(get_current_user)]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.LIBRARIAN))]
# Loc theo token o day; UserService kiem lai trang thai that trong DB.
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def get_auth_service(db: DbDep) -> AuthService:
    return AuthService(db)


def get_user_service(db: DbDep) -> UserService:
    return UserService(db)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
