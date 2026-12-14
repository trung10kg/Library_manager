"""Dependency dung trong router cua catalog-service.

Khong ORM: moi request nhan mot SqlDb (connection + transaction), service
chay SQL thuan qua repository.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.services.book_service import BookService
from app.services.copy_service import CopyService
from app.services.reference_service import (
    AuthorService,
    CategoryService,
    PublisherService,
    ShelfService,
)
from common.security import CurrentUser, Role, build_get_current_user, make_require_roles
from common.sql import SqlDb, get_db

get_current_user = build_get_current_user(settings.jwt_public_key)
require_roles = make_require_roles(get_current_user)

DbDep = Annotated[SqlDb, Depends(get_db)]
AnyUser = Annotated[CurrentUser, Depends(get_current_user)]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.LIBRARIAN))]
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def get_book_service(db: DbDep) -> BookService:
    return BookService(db)


def get_copy_service(db: DbDep) -> CopyService:
    return CopyService(db)


def get_author_service(db: DbDep) -> AuthorService:
    return AuthorService(db)


def get_publisher_service(db: DbDep) -> PublisherService:
    return PublisherService(db)


def get_category_service(db: DbDep) -> CategoryService:
    return CategoryService(db)


def get_shelf_service(db: DbDep) -> ShelfService:
    return ShelfService(db)


BookServiceDep = Annotated[BookService, Depends(get_book_service)]
CopyServiceDep = Annotated[CopyService, Depends(get_copy_service)]
AuthorServiceDep = Annotated[AuthorService, Depends(get_author_service)]
PublisherServiceDep = Annotated[PublisherService, Depends(get_publisher_service)]
CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
ShelfServiceDep = Annotated[ShelfService, Depends(get_shelf_service)]
