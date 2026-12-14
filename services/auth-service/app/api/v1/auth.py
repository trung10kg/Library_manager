from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.v1.deps import AnyUser, AuthServiceDep
from app.schemas.auth import LogoutIn, RefreshIn, TokenPair
from app.schemas.user import RegisterIn, UserOut

router = APIRouter(tags=["auth"])


@router.post("/login", response_model=TokenPair, summary="Dang nhap (public)")
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: AuthServiceDep,
) -> TokenPair:
    """Form `username` + `password` - dang form de nut Authorize cua Swagger dung duoc."""
    return await service.login(form.username, form.password)


@router.post("/refresh", response_model=TokenPair, summary="Doi refresh token lay cap moi (public)")
async def refresh(body: RefreshIn, service: AuthServiceDep) -> TokenPair:
    return await service.refresh(body.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Dang xuat - thu hoi refresh token (da dang nhap)",
)
async def logout(body: LogoutIn, user: AnyUser, service: AuthServiceDep) -> None:
    await service.logout(user, body.refresh_token)


@router.get("/me", response_model=UserOut, summary="Tai khoan cua toi (da dang nhap)")
async def me(user: AnyUser, service: AuthServiceDep) -> UserOut:
    return await service.me(user)


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ban doc tu dang ky tai khoan (public)",
)
async def register(body: RegisterIn, service: AuthServiceDep) -> UserOut:
    return await service.register(body)
