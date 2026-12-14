from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import AdminUser, UserServiceDep
from app.schemas.user import UserCreate, UserOut, UserUpdate
from common.pagination import Page, PageParams
from common.security import Role

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserOut], summary="Danh sach tai khoan (ADMIN)")
async def list_users(
    admin: AdminUser,
    service: UserServiceDep,
    params: Annotated[PageParams, Depends()],
    q: Annotated[
        str | None, Query(max_length=100, description="Tim theo username, ten, email")
    ] = None,
    role: Role | None = None,
    is_active: bool | None = None,
) -> Page[UserOut]:
    return await service.list(admin, params, q=q, role=role, is_active=is_active)


@router.get("/{user_id}", response_model=UserOut, summary="Xem mot tai khoan (ADMIN)")
async def get_user(user_id: int, admin: AdminUser, service: UserServiceDep) -> UserOut:
    return await service.get(admin, user_id)


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tao tai khoan thu thu / admin (ADMIN)",
)
async def create_user(body: UserCreate, admin: AdminUser, service: UserServiceDep) -> UserOut:
    return await service.create(admin, body)


@router.patch(
    "/{user_id}",
    response_model=UserOut,
    summary="Khoa/mo, doi quyen, sua thong tin tai khoan (ADMIN)",
)
async def update_user(
    user_id: int, body: UserUpdate, admin: AdminUser, service: UserServiceDep
) -> UserOut:
    return await service.update(admin, user_id, body)
