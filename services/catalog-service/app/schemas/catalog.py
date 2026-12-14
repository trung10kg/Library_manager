"""Schema vao/ra cua catalog-service.

Khong co ORM: repository tra dict, schema Out nhan dict qua model_validate.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from common.datetime_utils import UtcDatetime

_CENT = Decimal("0.01")


def _not_future_year(year: int | None) -> int | None:
    # Khop trigger trg_books_year_*: 1000 <= nam <= nam hien tai. Kiem o day
    # de tra 422 ro rang thay vi loi SIGNAL tu trigger.
    if year is not None and not 1000 <= year <= date.today().year:
        raise ValueError(f"Nam xuat ban phai tu 1000 den {date.today().year}")
    return year


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Name150 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Name200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Code30 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Notes300 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Isbn13 = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{10}(\d{3})?$")]
PublishYear = Annotated[int, AfterValidator(_not_future_year)]
# Gia ban sao: DECIMAL(12,2), duoc phep 0 (sach tang).
PriceIn = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
MoneyOut = Annotated[Decimal, AfterValidator(lambda v: v.quantize(_CENT))]


# --- Trang thai ban sao --------------------------------------------------------


class CopyStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    ON_LOAN = "ON_LOAN"
    RESERVED = "RESERVED"
    DAMAGED = "DAMAGED"
    LOST = "LOST"
    WITHDRAWN = "WITHDRAWN"


class ManualCopyStatus(StrEnum):
    """Trang thai thu thu duoc dat tay. ON_LOAN/RESERVED chi di qua circulation."""

    AVAILABLE = "AVAILABLE"
    DAMAGED = "DAMAGED"
    LOST = "LOST"
    WITHDRAWN = "WITHDRAWN"


class ReturnCondition(StrEnum):
    GOOD = "GOOD"
    DAMAGED = "DAMAGED"
    LOST = "LOST"


class AuthorRole(StrEnum):
    AUTHOR = "AUTHOR"
    TRANSLATOR = "TRANSLATOR"
    EDITOR = "EDITOR"
    ILLUSTRATOR = "ILLUSTRATOR"


# --- Tac gia -----------------------------------------------------------------


class AuthorCreate(BaseModel):
    full_name: Name150
    pen_name: Name150 | None = None
    nationality: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )
    birth_year: int | None = Field(default=None, ge=1, le=9999)
    death_year: int | None = Field(default=None, ge=1, le=9999)
    biography: Text | None = None

    @model_validator(mode="after")
    def _years(self) -> AuthorCreate:
        if self.birth_year and self.death_year and self.death_year < self.birth_year:
            raise ValueError("death_year phai >= birth_year")
        return self


class AuthorUpdate(BaseModel):
    full_name: Name150 | None = None
    pen_name: Name150 | None = None
    nationality: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )
    birth_year: int | None = Field(default=None, ge=1, le=9999)
    death_year: int | None = Field(default=None, ge=1, le=9999)
    biography: Text | None = None


class AuthorOut(BaseModel):
    id: int
    full_name: str
    pen_name: str | None
    nationality: str | None
    birth_year: int | None
    death_year: int | None
    biography: str | None
    book_count: int
    created_at: UtcDatetime


# --- Nha xuat ban ------------------------------------------------------------


class PublisherCreate(BaseModel):
    name: Name200
    address: Notes300 | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] | None = None
    website: Name200 | None = None


class PublisherUpdate(BaseModel):
    name: Name200 | None = None
    address: Notes300 | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] | None = None
    website: Name200 | None = None


class PublisherOut(BaseModel):
    id: int
    name: str
    address: str | None
    phone: str | None
    email: str | None
    website: str | None
    book_count: int
    created_at: UtcDatetime


# --- Danh muc ----------------------------------------------------------------


class CategoryCreate(BaseModel):
    name: Name150
    code: Code30 | None = None
    parent_id: int | None = Field(default=None, gt=0)
    description: Text | None = None


class CategoryUpdate(BaseModel):
    """Khong cho doi parent_id: doi cha keo theo tinh lai level ca nhanh con."""

    name: Name150 | None = None
    code: Code30 | None = None
    description: Text | None = None


class CategoryOut(BaseModel):
    id: int
    parent_id: int | None
    code: str | None
    name: str
    level: int
    description: str | None
    book_count: int
    children: list[CategoryOut] = []


# --- Ke ----------------------------------------------------------------------


class ShelfCreate(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    location: Name200 | None = None
    capacity: int | None = Field(default=None, gt=0)


class ShelfUpdate(BaseModel):
    code: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)] | None
    ) = None
    location: Name200 | None = None
    capacity: int | None = Field(default=None, gt=0)


class ShelfOut(BaseModel):
    id: int
    code: str
    location: str | None
    capacity: int | None
    copy_count: int
    created_at: UtcDatetime


# --- Dau sach ----------------------------------------------------------------


class BookAuthorIn(BaseModel):
    author_id: int = Field(gt=0)
    role: AuthorRole = AuthorRole.AUTHOR


class _BookFields(BaseModel):
    subtitle: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    isbn13: Isbn13 | None = None
    category_id: int | None = Field(default=None, gt=0)
    publisher_id: int | None = Field(default=None, gt=0)
    publish_year: PublishYear | None = None
    edition: Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] | None = None
    page_count: int | None = Field(default=None, gt=0)
    description: Text | None = None
    cover_image_url: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None
    ) = None

    @field_validator("authors", check_fields=False)
    @classmethod
    def _unique_authors(cls, value: list[BookAuthorIn] | None) -> list[BookAuthorIn] | None:
        if value is not None:
            ids = [a.author_id for a in value]
            if len(ids) != len(set(ids)):
                raise ValueError("Mot tac gia chi xuat hien mot lan")
        return value


class BookCreate(_BookFields):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    language: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=50)
    ] = "vi"
    # Thu tu trong danh sach = author_order.
    authors: list[BookAuthorIn] = Field(default_factory=list, max_length=20)


class BookUpdate(_BookFields):
    title: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
        | None
    ) = None
    language: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=50)] | None
    ) = None
    # Gui len thi THAY TOAN BO danh sach tac gia; khong gui thi giu nguyen.
    authors: list[BookAuthorIn] | None = Field(default=None, max_length=20)


class BookAuthorOut(BaseModel):
    id: int
    full_name: str
    role: AuthorRole
    author_order: int


class BookOut(BaseModel):
    id: int
    title: str
    subtitle: str | None
    isbn13: str | None
    publish_year: int | None
    language: str
    category_id: int | None
    category_name: str | None
    publisher_id: int | None
    publisher_name: str | None
    authors: list[BookAuthorOut]
    # Khong tinh WITHDRAWN (da thanh ly khoi kho).
    total_copies: int
    available_copies: int


class BookDetailOut(BookOut):
    edition: str | None
    page_count: int | None
    description: str | None
    cover_image_url: str | None
    # So ban sao theo tung trang thai, du 6 khoa (0 neu khong co).
    copies_by_status: dict[CopyStatus, int]
    created_at: UtcDatetime
    updated_at: UtcDatetime


# --- Ban sao -----------------------------------------------------------------


class CopyCreate(BaseModel):
    barcode: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    shelf_id: int | None = Field(default=None, gt=0)
    price: PriceIn | None = None
    acquired_date: date | None = None
    condition_note: Notes300 | None = None


class CopyUpdate(BaseModel):
    shelf_id: int | None = Field(default=None, gt=0)
    price: PriceIn | None = None
    condition_note: Notes300 | None = None


class CopyStatusIn(BaseModel):
    status: ManualCopyStatus
    note: Notes300 | None = None


class CheckoutIn(BaseModel):
    # circulation da xac nhan ban sao dang giu cho dung ban doc nay.
    allow_reserved: bool = False


class CheckinIn(BaseModel):
    condition: ReturnCondition = ReturnCondition.GOOD
    # Co nguoi dang cho dau sach nay: giu lai (RESERVED) thay vi ve ke.
    hold: bool = False

    @model_validator(mode="after")
    def _hold_only_good(self) -> CheckinIn:
        if self.hold and self.condition != ReturnCondition.GOOD:
            raise ValueError("Chi giu cho duoc ban sao tra ve con tot")
        return self


class CopyOut(BaseModel):
    id: int
    book_id: int
    book_title: str
    barcode: str
    shelf_id: int | None
    shelf_code: str | None
    status: CopyStatus
    condition_note: str | None
    acquired_date: date
    price: MoneyOut | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
