"""Ky access token va refresh token (RS256).

auth-service la noi duy nhat co private key. Claim cua access token khop voi
common.testing.make_token - cac service khac verify bang common.security.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any

import jwt

from app.core.config import settings
from common.datetime_utils import utc_now
from common.security import ALGORITHM, ISSUER, TOKEN_TYPE_ACCESS, TOKEN_TYPE_REFRESH, decode_token


@dataclass(frozen=True)
class IssuedToken:
    token: str
    jti: str
    expires_at: datetime  # UTC, co timezone


@lru_cache(maxsize=1)
def _private_key() -> str:
    return settings.jwt_private_key


@lru_cache(maxsize=1)
def _public_key() -> str:
    return settings.jwt_public_key


def access_ttl() -> timedelta:
    return timedelta(minutes=settings.ACCESS_TTL_MINUTES)


def refresh_ttl() -> timedelta:
    return timedelta(days=settings.REFRESH_TTL_DAYS)


def _sign(claims: dict[str, Any], token_type: str, ttl: timedelta) -> IssuedToken:
    now = utc_now()
    jti = uuid.uuid4().hex
    expires_at = now + ttl
    payload = {
        **claims,
        "type": token_type,
        "jti": jti,
        "iat": now,
        "exp": expires_at,
        "iss": ISSUER,
    }
    return IssuedToken(jwt.encode(payload, _private_key(), algorithm=ALGORITHM), jti, expires_at)


def create_access_token(
    *, user_id: int, username: str, roles: Iterable[str], reader_id: int | None
) -> IssuedToken:
    claims = {
        "sub": str(user_id),
        "username": username,
        "roles": sorted(roles),
        "reader_id": reader_id,
    }
    return _sign(claims, TOKEN_TYPE_ACCESS, access_ttl())


def create_refresh_token(*, user_id: int) -> IssuedToken:
    # Refresh token chi mang sub: role va reader_id luon doc lai tu DB khi
    # refresh, de thay doi quyen co hieu luc ma khong phai dang nhap lai.
    return _sign({"sub": str(user_id)}, TOKEN_TYPE_REFRESH, refresh_ttl())


def decode_refresh(token: str, *, verify_exp: bool = True) -> dict[str, Any]:
    return decode_token(token, _public_key(), TOKEN_TYPE_REFRESH, verify_exp=verify_exp)


def token_hash(token: str) -> str:
    """sha256 cua token - thu duy nhat duoc luu vao DB."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
