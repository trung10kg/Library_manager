"""Hash va verify mat khau bang argon2 (pwdlib).

Argon2 co y ton CPU (~vai chuc ms). Chay thang trong event loop thi moi lan
dang nhap se chan moi request khac cua service, nen luon day sang thread.
"""

from __future__ import annotations

import secrets
from functools import lru_cache

import anyio
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

_hasher = PasswordHash.recommended()


def _verify_sync(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password, password_hash)
    except UnknownHashError:
        # Hash khong phai argon2 - vd chuoi bcrypt gia trong db/04_seed.sql.
        # Coi la sai mat khau, khong de no thanh loi 500.
        return False


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(24))


async def hash_password(password: str) -> str:
    return await anyio.to_thread.run_sync(_hasher.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    return await anyio.to_thread.run_sync(_verify_sync, password, password_hash)


async def verify_dummy(password: str) -> None:
    """Username khong ton tai: van ton dung chung ay thoi gian nhu verify that,
    de thoi gian phan hoi khong lo username nao co ton tai."""
    await anyio.to_thread.run_sync(lambda: _verify_sync(password, _dummy_hash()))


async def warm_up() -> None:
    """Tao hash gia luc khoi dong, de lan dang nhap sai dau tien khong cham
    hon cac lan sau (cham hon la lo thong tin)."""
    await anyio.to_thread.run_sync(_dummy_hash)
