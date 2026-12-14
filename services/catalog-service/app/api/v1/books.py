from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import AnyUser, BookServiceDep, CopyServiceDep, StaffUser
from app.schemas.catalog import (
    BookCreate,
    BookDetailOut,
    BookOut,
    BookUpdate,
    CopyCreate,
    CopyOut,
    CopyStatus,
)
from common.pagination import Page, PageParams

router = APIRouter(prefix="/books", tags=["books"])


@router.get("", response_model=Page[BookOut], summary="Tra cuu dau sach (da dang nhap)")
async def search_books(
    user: AnyUser,
    service: BookServiceDep,
    params: Annotated[PageParams, Depends()],
    q: Annotated[
        str | None, Query(max_length=100, description="Tim theo ten sach, ISBN, ten tac gia")
    ] = None,
    category_id: Annotated[
        int | None, Query(gt=0, description="Gom ca danh muc con va chau")
    ] = None,
    author_id: Annotated[int | None, Query(gt=0)] = None,
    publisher_id: Annotated[int | None, Query(gt=0)] = None,
    language: Annotated[str | None, Query(max_length=50)] = None,
    available_only: bool = False,
) -> Page[BookOut]:
    return await service.search(
        params,
        q=q.strip() if q else None,
        category_id=category_id,
        author_id=author_id,
        publisher_id=publisher_id,
        language=language,
        available_only=available_only,
    )


@router.get(
    "/{book_id}",
    response_model=BookDetailOut,
    summary="Chi tiet dau sach kem so ban sao theo trang thai (da dang nhap)",
)
async def get_book(book_id: int, user: AnyUser, service: BookServiceDep) -> BookDetailOut:
    return await service.get(book_id)


@router.post(
    "",
    response_model=BookDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Them dau sach (thu thu / admin)",
)
async def create_book(body: BookCreate, user: StaffUser, service: BookServiceDep) -> BookDetailOut:
    return await service.create(body)


@router.patch(
    "/{book_id}",
    response_model=BookDetailOut,
    summary="Sua dau sach; gui authors thi thay toan bo danh sach tac gia (thu thu / admin)",
)
async def update_book(
    book_id: int, body: BookUpdate, user: StaffUser, service: BookServiceDep
) -> BookDetailOut:
    return await service.update(book_id, body)


@router.delete(
    "/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xoa dau sach chua co ban sao va dat cho nao (thu thu / admin)",
)
async def delete_book(book_id: int, user: StaffUser, service: BookServiceDep) -> None:
    await service.delete(book_id)


# --- Ban sao cua mot dau sach --------------------------------------------------


@router.get(
    "/{book_id}/copies",
    response_model=Page[CopyOut],
    summary="Cac ban sao cua dau sach (thu thu / admin)",
)
async def list_book_copies(
    book_id: int,
    user: StaffUser,
    service: CopyServiceDep,
    params: Annotated[PageParams, Depends()],
    status_: Annotated[CopyStatus | None, Query(alias="status")] = None,
) -> Page[CopyOut]:
    return await service.list_for_book(book_id, params, status_)


@router.post(
    "/{book_id}/copies",
    response_model=CopyOut,
    status_code=status.HTTP_201_CREATED,
    summary="Nhap mot ban sao moi vao kho (thu thu / admin)",
)
async def create_copy(
    book_id: int, body: CopyCreate, user: StaffUser, service: CopyServiceDep
) -> CopyOut:
    return await service.create(book_id, body)
