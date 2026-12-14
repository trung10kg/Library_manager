"""Schema vao/ra cua circulation-service. Repository tra dict, schema nhan dict."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, field_validator

from common.datetime_utils import UtcDatetime
from common.pagination import Page

_CENT = Decimal("0.01")
MoneyOut = Annotated[Decimal, AfterValidator(lambda v: Decimal(v).quantize(_CENT))]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class LoanStatus(StrEnum):
    OPEN = "OPEN"
    PARTIAL = "PARTIAL"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class ReturnCondition(StrEnum):
    GOOD = "GOOD"
    DAMAGED = "DAMAGED"
    LOST = "LOST"


class ReservationStatus(StrEnum):
    PENDING = "PENDING"
    READY = "READY"
    FULFILLED = "FULFILLED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ReaderType(StrEnum):
    STUDENT = "STUDENT"
    TEACHER = "TEACHER"
    STAFF = "STAFF"
    PUBLIC = "PUBLIC"


# --- Muon -----------------------------------------------------------------------


class LoanCreate(BaseModel):
    reader_id: int = Field(gt=0)
    # Cac ban sao mang ra quay trong mot lan muon.
    copy_ids: list[Annotated[int, Field(gt=0)]] = Field(min_length=1, max_length=10)
    notes: Notes | None = None

    @field_validator("copy_ids")
    @classmethod
    def _unique(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("Mot ban sao chi xuat hien mot lan")
        return value


class LoanItemOut(BaseModel):
    id: int
    loan_id: int
    copy_id: int
    due_date: date
    returned_at: UtcDatetime | None
    return_condition: ReturnCondition | None
    notes: str | None
    renewal_count: int
    # Chua tra va da qua han.
    is_overdue: bool
    days_overdue: int


class LoanOut(BaseModel):
    id: int
    reader_id: int
    library_card_id: int
    policy_id: int
    staff_id: int | None
    loan_date: date
    status: LoanStatus
    notes: str | None
    created_at: UtcDatetime
    items: list[LoanItemOut]


# --- Tra ------------------------------------------------------------------------


class ReturnIn(BaseModel):
    # Thu thu quet ma vach -> id ban sao. Tim dong dang muon theo ban sao.
    copy_id: int = Field(gt=0)
    condition: ReturnCondition = ReturnCondition.GOOD
    notes: Notes | None = None


class ReturnOut(BaseModel):
    item: LoanItemOut
    loan_status: LoanStatus
    days_late: int
    # Tien phat billing se lap qua event (0 = khong phat).
    overdue_fine: MoneyOut
    lost_fine: MoneyOut
    # Ban sao duoc giu lai cho luot dat cho nay (None = ve ke).
    held_for_reservation_id: int | None


# --- Gia han ----------------------------------------------------------------------


class RenewalOut(BaseModel):
    id: int
    loan_item_id: int
    old_due_date: date
    new_due_date: date
    renewed_at: UtcDatetime
    staff_id: int | None


class RenewOut(BaseModel):
    item: LoanItemOut
    renewal: RenewalOut
    renewals_left: int


# --- Dat cho --------------------------------------------------------------------


class ReservationCreate(BaseModel):
    book_id: int = Field(gt=0)
    # Thu thu dat ho; READER bo trong (lay tu token).
    reader_id: int | None = Field(default=None, gt=0)
    notes: Notes | None = None


class ReservationOut(BaseModel):
    id: int
    reader_id: int
    book_id: int
    copy_id: int | None
    reserved_at: UtcDatetime
    status: ReservationStatus
    expires_at: UtcDatetime | None
    notes: str | None
    # Vi tri trong hang cho (chi co nghia khi PENDING).
    queue_position: int | None


class ExpireResult(BaseModel):
    expired: int
    # Ban sao chuyen thang cho nguoi dat ke tiep.
    handed_over: int
    # Ban sao tra ve ke.
    released: int


# --- Chinh sach -------------------------------------------------------------------


class PolicyOut(BaseModel):
    id: int
    reader_type: ReaderType
    max_loan_items: int
    loan_period_days: int
    max_renewals: int
    renewal_period_days: int
    fine_per_day: MoneyOut
    max_reservations: int
    is_active: bool


class PolicyUpdate(BaseModel):
    max_loan_items: int | None = Field(default=None, gt=0, le=100)
    loan_period_days: int | None = Field(default=None, gt=0, le=365)
    max_renewals: int | None = Field(default=None, ge=0, le=20)
    renewal_period_days: int | None = Field(default=None, gt=0, le=365)
    fine_per_day: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    max_reservations: int | None = Field(default=None, ge=0, le=50)
    is_active: bool | None = None


# --- Bao cao ----------------------------------------------------------------------


class OverdueItemOut(BaseModel):
    loan_item_id: int
    loan_id: int
    reader_id: int
    copy_id: int
    loan_date: date
    due_date: date
    days_overdue: int
    fine_per_day: MoneyOut
    estimated_fine: MoneyOut


class OverduePage(Page[OverdueItemOut]):
    # Tong tien phat uoc tinh cua MOI dong khop bo loc, khong chi trang nay.
    total_estimated_fine: MoneyOut
    as_of: date
