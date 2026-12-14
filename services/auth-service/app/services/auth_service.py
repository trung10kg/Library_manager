from __future__ import annotations

from datetime import datetime
from typing import NoReturn

from app.repositories.reader_link_repo import ReaderLinkRepository
from app.repositories.refresh_token_repo import RefreshTokenRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenPair
from app.schemas.user import RegisterIn, UserOut
from app.services import passwords, tokens
from app.services.user_service import UserService
from common.datetime_utils import naive_utc_now, to_naive_utc
from common.errors import AppError
from common.security import CurrentUser, Role
from common.sql import Row, SqlDb


def _invalid_credentials() -> AppError:
    # Mot thong diep cho ca "khong co user" lan "sai mat khau".
    return AppError(401, "invalid_credentials", "Ten dang nhap hoac mat khau khong dung")


class AuthService:
    """Dang nhap, refresh, dang xuat, dang ky."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.tokens = RefreshTokenRepository(db)
        self.readers = ReaderLinkRepository(db)
        self.accounts = UserService(db)

    async def login(self, username: str, password: str) -> TokenPair:
        user = await self.users.get_by_username(username.strip())
        if user is None:
            await passwords.verify_dummy(password)
            raise _invalid_credentials()
        if not await passwords.verify_password(password, user["password_hash"]):
            raise _invalid_credentials()
        # Chi bao "bi khoa" khi mat khau DUNG: nguoi khong biet mat khau khong
        # dung duoc loi nay de do tai khoan nao ton tai.
        if not user["is_active"]:
            raise AppError(403, "account_locked", "Tai khoan da bi khoa")

        await self.users.set_last_login(user["id"], naive_utc_now())
        pair, _ = await self._issue_pair(user)
        await self.db.commit()
        return pair

    async def refresh(self, refresh_token: str) -> TokenPair:
        payload = tokens.decode_refresh(refresh_token)
        jti = payload["jti"]
        digest = tokens.token_hash(refresh_token)
        now = naive_utc_now()

        if not await self.tokens.revoke_if_active(jti, digest, now):
            await self._reject_refresh(jti, digest, now)

        old = await self.tokens.get_by_jti(jti)
        assert old is not None  # vua thu hoi thanh cong o tren
        # Doc lai user tu DB: role, reader_id, is_active moi nhat vao token moi.
        user = await self.users.get(old["user_id"])
        if user is None or not user["is_active"]:
            await self.db.commit()  # giu token cu o trang thai da thu hoi
            raise AppError(403, "account_locked", "Tai khoan da bi khoa")

        pair, new_id = await self._issue_pair(user)
        await self.tokens.set_replaced_by(old["id"], new_id)
        await self.db.commit()
        return pair

    async def logout(self, actor: CurrentUser, refresh_token: str) -> None:
        # Token het han van thu hoi duoc - dang xuat khong nen that bai vi ly do do.
        payload = tokens.decode_refresh(refresh_token, verify_exp=False)
        if int(payload["sub"]) != actor.id:
            raise AppError(403, "forbidden", "Refresh token khong thuoc tai khoan dang dang nhap")
        await self.tokens.revoke(payload["jti"], naive_utc_now())
        await self.db.commit()

    async def me(self, actor: CurrentUser) -> UserOut:
        user = await self.users.get(actor.id)
        if user is None:
            raise AppError(401, "invalid_token", "Tai khoan khong con ton tai")
        return await self.accounts.to_out(user)

    async def register(self, data: RegisterIn) -> UserOut:
        user = await self.accounts.create_account(data, [Role.READER])
        await self.db.commit()
        return await self.accounts.to_out(user)

    # --- Noi bo ----------------------------------------------------------

    async def _reject_refresh(self, jti: str, digest: str, now: datetime) -> NoReturn:
        """Giai thich vi sao token khong dung duoc. Luon raise."""
        row = await self.tokens.get_by_jti(jti)
        if row is None or row["token_hash"] != digest:
            raise AppError(401, "invalid_token", "Refresh token khong hop le")
        if row["revoked_at"] is not None:
            # Token da thu hoi ma van co nguoi dung: gia dinh da bi danh cap.
            # Thu hoi toan bo de ca ke gian lan chu that deu phai dang nhap lai.
            await self.tokens.revoke_all_for_user(row["user_id"], now)
            await self.db.commit()
            raise AppError(
                401,
                "token_reused",
                "Refresh token da bi thu hoi. Moi phien dang nhap cua tai khoan da bi dang xuat",
            )
        raise AppError(401, "token_expired", "Refresh token da het han")

    async def _issue_pair(self, user: Row) -> tuple[TokenPair, int]:
        """Ky cap token moi va luu refresh token. Tra ve (cap token, id dong refresh_tokens)."""
        reader_id = await self.readers.get_reader_id(user["id"])
        access = tokens.create_access_token(
            user_id=user["id"], username=user["username"], roles=user["roles"], reader_id=reader_id
        )
        refresh = tokens.create_refresh_token(user_id=user["id"])
        row_id = await self.tokens.insert(
            user_id=user["id"],
            jti=refresh.jti,
            token_hash=tokens.token_hash(refresh.token),
            expires_at=to_naive_utc(refresh.expires_at),
        )
        return (
            TokenPair(
                access_token=access.token,
                refresh_token=refresh.token,
                expires_in=int(tokens.access_ttl().total_seconds()),
            ),
            row_id,
        )
