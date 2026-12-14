from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

from common.datetime_utils import UtcDatetime
from common.security import Role

# Khop dung CHECK trong db/01_schema_mysql.sql (ck_users_email, ck_users_phone):
# API va DB tu choi cung mot tap du lieu, khong co gia tri nao lot qua API roi
# moi vo o DB.
EMAIL_PATTERN = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
PHONE_PATTERN = r"^[0-9+() -]{8,20}$"
USERNAME_PATTERN = r"^[A-Za-z0-9_.]+$"

Username = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=50, pattern=USERNAME_PATTERN),
]
# Khong strip mat khau: khoang trang la mot phan cua mat khau.
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=150, pattern=EMAIL_PATTERN)
]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=PHONE_PATTERN)]


class RegisterIn(BaseModel):
    username: Username
    password: Password
    full_name: FullName
    email: Email | None = None
    phone: Phone | None = None


class UserCreate(RegisterIn):
    roles: list[Role] = Field(min_length=1)


class UserUpdate(BaseModel):
    """Chi field duoc gui len moi bi doi. email/phone gui null = xoa."""

    full_name: FullName | None = None
    email: Email | None = None
    phone: Phone | None = None
    is_active: bool | None = None
    roles: list[Role] | None = Field(default=None, min_length=1)


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    email: str | None
    phone: str | None
    is_active: bool
    roles: list[Role]
    reader_id: int | None
    last_login_at: UtcDatetime | None
    created_at: UtcDatetime

    @classmethod
    def from_user(cls, user: dict[str, Any], reader_id: int | None) -> UserOut:
        """user: dong users (dict) kem khoa "roles" tu UserRepository."""
        return cls.model_validate({**user, "reader_id": reader_id})
