"""Danh muc tham chieu: tac gia, nha xuat ban, danh muc (cay), ke."""

from __future__ import annotations

from typing import NoReturn

from sqlalchemy.exc import IntegrityError

from app.repositories.author_repo import AuthorRepository
from app.repositories.category_repo import CategoryRepository
from app.repositories.publisher_repo import PublisherRepository
from app.repositories.shelf_repo import ShelfRepository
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
from common.errors import AppError
from common.pagination import Page, PageParams
from common.patch import patch_values
from common.sql import SqlDb, violates

MAX_CATEGORY_LEVEL = 3  # ck_categories_level


class AuthorService:
    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.authors = AuthorRepository(db)

    async def search(self, params: PageParams, q: str | None) -> Page[AuthorOut]:
        rows, total = await self.authors.search(q=q, offset=params.offset, limit=params.limit)
        return Page.build([AuthorOut.model_validate(r) for r in rows], total, params)

    async def get(self, author_id: int) -> AuthorOut:
        row = await self.authors.get(author_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay tac gia")
        return AuthorOut.model_validate(row)

    async def create(self, data: AuthorCreate) -> AuthorOut:
        author_id = await self.authors.insert(data.model_dump())
        await self.db.commit()
        return await self.get(author_id)

    async def update(self, author_id: int, data: AuthorUpdate) -> AuthorOut:
        values = patch_values(data, not_null=("full_name",))
        current = await self.get(author_id)  # 404 neu khong ton tai
        # ck_authors_years tinh tren gia tri SAU khi ghep voi gia tri cu. Kiem
        # o day: MySQL bao vi pham CHECK bang OperationalError, kho phan biet.
        birth = values.get("birth_year", current.birth_year)
        death = values.get("death_year", current.death_year)
        if birth and death and death < birth:
            raise AppError(422, "validation_error", "death_year phai >= birth_year")
        if values:
            await self.authors.update(author_id, values)
            await self.db.commit()
        return await self.get(author_id)

    async def delete(self, author_id: int) -> None:
        if not await self.authors.delete_if_unused(author_id):
            await self.get(author_id)  # 404 neu khong ton tai
            raise AppError(409, "author_has_books", "Tac gia con gan voi dau sach")
        await self.db.commit()


class PublisherService:
    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.publishers = PublisherRepository(db)

    async def search(self, params: PageParams, q: str | None) -> Page[PublisherOut]:
        rows, total = await self.publishers.search(q=q, offset=params.offset, limit=params.limit)
        return Page.build([PublisherOut.model_validate(r) for r in rows], total, params)

    async def get(self, publisher_id: int) -> PublisherOut:
        row = await self.publishers.get(publisher_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay nha xuat ban")
        return PublisherOut.model_validate(row)

    async def create(self, data: PublisherCreate) -> PublisherOut:
        try:
            publisher_id = await self.publishers.insert(data.model_dump())
        except IntegrityError as exc:
            await self._name_taken(exc)
        await self.db.commit()
        return await self.get(publisher_id)

    async def update(self, publisher_id: int, data: PublisherUpdate) -> PublisherOut:
        values = patch_values(data, not_null=("name",))
        if values:
            try:
                found = await self.publishers.update(publisher_id, values)
            except IntegrityError as exc:
                await self._name_taken(exc)
            if not found:
                raise AppError(404, "not_found", "Khong tim thay nha xuat ban")
            await self.db.commit()
        return await self.get(publisher_id)

    async def delete(self, publisher_id: int) -> None:
        if not await self.publishers.delete_if_unused(publisher_id):
            await self.get(publisher_id)
            raise AppError(409, "publisher_has_books", "Nha xuat ban con dau sach")
        await self.db.commit()

    async def _name_taken(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        if violates(exc, "ux_publishers_name"):
            raise AppError(409, "publisher_name_taken", "Ten nha xuat ban da ton tai") from None
        raise exc


class CategoryService:
    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.categories = CategoryRepository(db)

    async def tree(self) -> list[CategoryOut]:
        """Ca cay danh muc: cac nut goc, moi nut mang children."""
        rows = await self.categories.all()  # sap theo level: cha luon truoc con
        nodes = {row["id"]: CategoryOut.model_validate({**row, "children": []}) for row in rows}
        roots: list[CategoryOut] = []
        for row in rows:
            node = nodes[row["id"]]
            parent = nodes.get(row["parent_id"]) if row["parent_id"] else None
            (parent.children if parent else roots).append(node)
        return roots

    async def get(self, category_id: int) -> CategoryOut:
        row = await self.categories.get(category_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay danh muc")
        return CategoryOut.model_validate(row)

    async def create(self, data: CategoryCreate) -> CategoryOut:
        level = 1
        if data.parent_id is not None:
            parent = await self.categories.get(data.parent_id)
            if parent is None:
                raise AppError(404, "parent_not_found", "Khong tim thay danh muc cha")
            level = parent["level"] + 1
            if level > MAX_CATEGORY_LEVEL:
                raise AppError(
                    422, "category_too_deep", f"Danh muc toi da {MAX_CATEGORY_LEVEL} cap"
                )
        try:
            category_id = await self.categories.insert(
                parent_id=data.parent_id,
                code=data.code,
                name=data.name,
                level=level,
                description=data.description,
            )
        except IntegrityError as exc:
            await self._code_taken(exc)
        await self.db.commit()
        return await self.get(category_id)

    async def update(self, category_id: int, data: CategoryUpdate) -> CategoryOut:
        values = patch_values(data, not_null=("name",))
        if values:
            try:
                found = await self.categories.update(category_id, values)
            except IntegrityError as exc:
                await self._code_taken(exc)
            if not found:
                raise AppError(404, "not_found", "Khong tim thay danh muc")
            await self.db.commit()
        return await self.get(category_id)

    async def delete(self, category_id: int) -> None:
        try:
            deleted = await self.categories.delete_if_unused(category_id)
        except IntegrityError as exc:
            await self.db.rollback()
            if violates(exc, "fk_categories_parent"):
                raise AppError(409, "category_has_children", "Danh muc con danh muc con") from None
            raise
        if not deleted:
            await self.get(category_id)
            raise AppError(409, "category_has_books", "Danh muc con dau sach")
        await self.db.commit()

    async def _code_taken(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        if violates(exc, "ux_categories_code"):
            raise AppError(409, "category_code_taken", "Ma danh muc da ton tai") from None
        raise exc


class ShelfService:
    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.shelves = ShelfRepository(db)

    async def all(self) -> list[ShelfOut]:
        return [ShelfOut.model_validate(r) for r in await self.shelves.all()]

    async def get(self, shelf_id: int) -> ShelfOut:
        row = await self.shelves.get(shelf_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay ke")
        return ShelfOut.model_validate(row)

    async def create(self, data: ShelfCreate) -> ShelfOut:
        try:
            shelf_id = await self.shelves.insert(data.model_dump())
        except IntegrityError as exc:
            await self._code_taken(exc)
        await self.db.commit()
        return await self.get(shelf_id)

    async def update(self, shelf_id: int, data: ShelfUpdate) -> ShelfOut:
        values = patch_values(data, not_null=("code",))
        if values:
            try:
                found = await self.shelves.update(shelf_id, values)
            except IntegrityError as exc:
                await self._code_taken(exc)
            if not found:
                raise AppError(404, "not_found", "Khong tim thay ke")
            await self.db.commit()
        return await self.get(shelf_id)

    async def delete(self, shelf_id: int) -> None:
        if not await self.shelves.delete_if_empty(shelf_id):
            await self.get(shelf_id)
            raise AppError(409, "shelf_not_empty", "Ke con ban sao, hay chuyen ban sao truoc")
        await self.db.commit()

    async def _code_taken(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        if violates(exc, "ux_shelves_code"):
            raise AppError(409, "shelf_code_taken", "Ma ke da ton tai") from None
        raise exc
