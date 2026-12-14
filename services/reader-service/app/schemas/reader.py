"""Schema vao/ra cua reader-service.

Khong co ORM: repository tra dict, schema Out nhan dict qua model_validate.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from common.datetime_utils import UtcDatetime


def _before_today(value: date | None) -> date | None:
    # Khop trigger trg_readers_dob_*: ngay sinh phai truoc hom nay.
    if value is not None and value >= date.today():
        raise ValueError("Ngay sinh phai truoc ngay hien tai")
    return value


FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
IdNumber = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9A-Za-z]{6,30}$")]
# Khop ck_readers_phone.
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9+() -]{8,20}$")]
# Khop ck_users_email ben auth.
_EMAIL_PATTERN = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=150, pattern=_EMAIL_PATTERN)
]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
CardNumber = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z0-9-]{3,30}$")]
BirthDate = Annotated[date, AfterValidator(_before_today)]


class ReaderType(StrEnum):
    STUDENT = "STUDENT"
    TEACHER = "TEACHER"
    STAFF = "STAFF"
    PUBLIC = "PUBLIC"


class Gender(StrEnum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"


class CardStatus(StrEnum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    LOCKED = "LOCKED"
    LOST = "LOST"


class CardAction(StrEnum):
    """Trang thai thu thu dat tay. EXPIRED do he thong tu dat."""

    ACTIVE = "ACTIVE"  # mo khoa
    LOCKED = "LOCKED"
    LOST = "LOST"


class IneligibleReason(StrEnum):
    NO_CARD = "no_card"
    CARD_EXPIRED = "card_expired"
    CARD_LOCKED = "card_locked"
    CARD_LOST = "card_lost"


# --- Ban doc -------------------------------------------------------------------


class ReaderCreate(BaseModel):
    full_name: FullName
    date_of_birth: BirthDate | None = None
    gender: Gender | None = None
    id_number: IdNumber | None = None
    address: Address | None = None
    phone: Phone | None = None
    email: Email | None = None
    reader_type: ReaderType = ReaderType.STUDENT
    # Gan voi tai khoan dang nhap (READER) - moi tai khoan toi da mot ho so.
    user_id: int | None = Field(default=None, gt=0)


class ReaderUpdate(BaseModel):
    full_name: FullName | None = None
    date_of_birth: BirthDate | None = None
    gender: Gender | None = None
    id_number: IdNumber | None = None
    address: Address | None = None
    phone: Phone | None = None
    email: Email | None = None
    reader_type: ReaderType | None = None
    # Gui null de go lien ket voi tai khoan.
    user_id: int | None = Field(default=None, gt=0)


class CardOut(BaseModel):
    id: int
    reader_id: int
    card_number: str
    issue_date: date
    expiry_date: date
    status: CardStatus
    notes: str | None
    created_at: UtcDatetime
    # ACTIVE va chua qua ngay het han.
    is_valid: bool


class ReaderOut(BaseModel):
    id: int
    full_name: str
    date_of_birth: date | None
    gender: Gender | None
    id_number: str | None
    address: str | None
    phone: str | None
    email: str | None
    reader_type: ReaderType
    user_id: int | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    # The ACTIVE hien tai (toi da mot), None neu khong co.
    active_card: CardOut | None


class ReaderDetailOut(ReaderOut):
    # Moi the tung cap, moi nhat truoc.
    cards: list[CardOut]


# --- The thu vien ----------------------------------------------------------------


class CardIssueIn(BaseModel):
    # Bo trong: he thong tu sinh TC-0011, TC-0012...
    card_number: CardNumber | None = None
    # Bo trong: hom nay + CARD_VALID_DAYS.
    expiry_date: date | None = None
    notes: Notes | None = None


class CardRenewIn(BaseModel):
    # Bo trong: hom nay + CARD_VALID_DAYS.
    expiry_date: date | None = None


class CardStatusIn(BaseModel):
    status: CardAction
    notes: Notes | None = None


class EligibilityOut(BaseModel):
    """circulation-service goi truoc khi cho muon / dat cho.

    eligible = false thi circulation tu choi voi card_invalid; reader_type de
    tra loan_policies.
    """

    reader_id: int
    full_name: str
    reader_type: ReaderType
    eligible: bool
    reason: IneligibleReason | None
    card_id: int | None
    card_number: str | None
    expiry_date: date | None
