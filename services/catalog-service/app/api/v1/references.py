"""Tac gia, nha xuat ban, danh muc, ke."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import (
    AnyUser,
    AuthorServiceDep,
    CategoryServiceDep,
    PublisherServiceDep,
    ShelfServiceDep,
    StaffUser,
)
from app.schemas.catalog import (
    AuthorCreate,
    AuthorOut,
    AuthorUpdate,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    PublisherCreate,
    PublisherOut,
    PublisherUpdate,
    ShelfCreate,
    ShelfOut,
    ShelfUpdate,
)
from common.pagination import Page, PageParams

Q = Annotated[str | None, Query(max_length=100)]

# --- Tac gia -------------------------------------------------------------------

authors = APIRouter(prefix="/authors", tags=["authors"])


@authors.get("", response_model=Page[AuthorOut], summary="Danh sach tac gia (da dang nhap)")
async def list_authors(
    user: AnyUser,
    service: AuthorServiceDep,
    params: Annotated[PageParams, Depends()],
    q: Q = None,
) -> Page[AuthorOut]:
    return await service.search(params, q.strip() if q else None)


@authors.get("/{author_id}", response_model=AuthorOut, summary="Chi tiet tac gia")
async def get_author(author_id: int, user: AnyUser, service: AuthorServiceDep) -> AuthorOut:
    return await service.get(author_id)


@authors.post("", response_model=AuthorOut, status_code=status.HTTP_201_CREATED)
async def create_author(
    body: AuthorCreate, user: StaffUser, service: AuthorServiceDep
) -> AuthorOut:
    return await service.create(body)


@authors.patch("/{author_id}", response_model=AuthorOut)
async def update_author(
    author_id: int, body: AuthorUpdate, user: StaffUser, service: AuthorServiceDep
) -> AuthorOut:
    return await service.update(author_id, body)


@authors.delete(
    "/{author_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xoa tac gia chua gan voi dau sach nao",
)
async def delete_author(author_id: int, user: StaffUser, service: AuthorServiceDep) -> None:
    await service.delete(author_id)


# --- Nha xuat ban --------------------------------------------------------------

publishers = APIRouter(prefix="/publishers", tags=["publishers"])


@publishers.get("", response_model=Page[PublisherOut], summary="Danh sach NXB (da dang nhap)")
async def list_publishers(
    user: AnyUser,
    service: PublisherServiceDep,
    params: Annotated[PageParams, Depends()],
    q: Q = None,
) -> Page[PublisherOut]:
    return await service.search(params, q.strip() if q else None)


@publishers.get("/{publisher_id}", response_model=PublisherOut)
async def get_publisher(
    publisher_id: int, user: AnyUser, service: PublisherServiceDep
) -> PublisherOut:
    return await service.get(publisher_id)


@publishers.post("", response_model=PublisherOut, status_code=status.HTTP_201_CREATED)
async def create_publisher(
    body: PublisherCreate, user: StaffUser, service: PublisherServiceDep
) -> PublisherOut:
    return await service.create(body)


@publishers.patch("/{publisher_id}", response_model=PublisherOut)
async def update_publisher(
    publisher_id: int, body: PublisherUpdate, user: StaffUser, service: PublisherServiceDep
) -> PublisherOut:
    return await service.update(publisher_id, body)


@publishers.delete(
    "/{publisher_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xoa NXB chua co dau sach nao",
)
async def delete_publisher(
    publisher_id: int, user: StaffUser, service: PublisherServiceDep
) -> None:
    await service.delete(publisher_id)


# --- Danh muc ------------------------------------------------------------------

categories = APIRouter(prefix="/categories", tags=["categories"])


@categories.get(
    "", response_model=list[CategoryOut], summary="Ca cay danh muc, toi da 3 cap (da dang nhap)"
)
async def category_tree(user: AnyUser, service: CategoryServiceDep) -> list[CategoryOut]:
    return await service.tree()


@categories.get("/{category_id}", response_model=CategoryOut)
async def get_category(category_id: int, user: AnyUser, service: CategoryServiceDep) -> CategoryOut:
    return await service.get(category_id)


@categories.post(
    "",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Them danh muc; level tu tinh tu danh muc cha",
)
async def create_category(
    body: CategoryCreate, user: StaffUser, service: CategoryServiceDep
) -> CategoryOut:
    return await service.create(body)


@categories.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: int, body: CategoryUpdate, user: StaffUser, service: CategoryServiceDep
) -> CategoryOut:
    return await service.update(category_id, body)


@categories.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xoa danh muc khong con danh muc con va dau sach",
)
async def delete_category(category_id: int, user: StaffUser, service: CategoryServiceDep) -> None:
    await service.delete(category_id)


# --- Ke ------------------------------------------------------------------------

shelves = APIRouter(prefix="/shelves", tags=["shelves"])


@shelves.get("", response_model=list[ShelfOut], summary="Danh sach ke (thu thu)")
async def list_shelves(user: StaffUser, service: ShelfServiceDep) -> list[ShelfOut]:
    return await service.all()


@shelves.get("/{shelf_id}", response_model=ShelfOut)
async def get_shelf(shelf_id: int, user: StaffUser, service: ShelfServiceDep) -> ShelfOut:
    return await service.get(shelf_id)


@shelves.post("", response_model=ShelfOut, status_code=status.HTTP_201_CREATED)
async def create_shelf(body: ShelfCreate, user: StaffUser, service: ShelfServiceDep) -> ShelfOut:
    return await service.create(body)


@shelves.patch("/{shelf_id}", response_model=ShelfOut)
async def update_shelf(
    shelf_id: int, body: ShelfUpdate, user: StaffUser, service: ShelfServiceDep
) -> ShelfOut:
    return await service.update(shelf_id, body)


@shelves.delete(
    "/{shelf_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Xoa ke khong con ban sao"
)
async def delete_shelf(shelf_id: int, user: StaffUser, service: ShelfServiceDep) -> None:
    await service.delete(shelf_id)
