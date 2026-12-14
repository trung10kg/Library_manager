from __future__ import annotations

from datetime import datetime

from sqlalchemy import text

from common.sql import Row, SqlDb

_GET_BY_JTI = text(
    "SELECT refresh_tokens.id, refresh_tokens.user_id, refresh_tokens.jti, "
    "refresh_tokens.token_hash, refresh_tokens.expires_at, refresh_tokens.revoked_at, "
    "refresh_tokens.replaced_by, refresh_tokens.created_at "
    "FROM refresh_tokens WHERE refresh_tokens.jti = :jti"
)

_REVOKE_IF_ACTIVE = text(
    "UPDATE refresh_tokens SET revoked_at = :now "
    "WHERE jti = :jti AND token_hash = :token_hash "
    "AND revoked_at IS NULL AND expires_at > :now"
)

_REVOKE = text(
    "UPDATE refresh_tokens SET revoked_at = :now WHERE jti = :jti AND revoked_at IS NULL"
)

_REVOKE_ALL_FOR_USER = text(
    "UPDATE refresh_tokens SET revoked_at = :now WHERE user_id = :user_id AND revoked_at IS NULL"
)

_INSERT = text(
    "INSERT INTO refresh_tokens (user_id, jti, token_hash, expires_at) "
    "VALUES (:user_id, :jti, :token_hash, :expires_at)"
)

_SET_REPLACED_BY = text("UPDATE refresh_tokens SET replaced_by = :new_id WHERE id = :old_id")


class RefreshTokenRepository:
    """SQL thuan, ket qua la dict. Moi tham so thoi gian la naive UTC (cot DATETIME)."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def insert(self, *, user_id: int, jti: str, token_hash: str, expires_at: datetime) -> int:
        """INSERT mot refresh token, tra ve id moi."""
        return await self.db.insert(
            _INSERT,
            {"user_id": user_id, "jti": jti, "token_hash": token_hash, "expires_at": expires_at},
        )

    async def set_replaced_by(self, old_id: int, new_id: int) -> None:
        await self.db.execute(_SET_REPLACED_BY, {"old_id": old_id, "new_id": new_id})

    async def get_by_jti(self, jti: str) -> Row | None:
        return await self.db.fetch_one(_GET_BY_JTI, {"jti": jti})

    async def revoke_if_active(self, jti: str, token_hash: str, now: datetime) -> bool:
        """Thu hoi NGUYEN TU neu token con hieu luc. True = request nay thang.

        Hai request refresh cung mot token chay song song: request thu hai bi
        khoa dong cho toi khi request dau commit, roi thay revoked_at da co gia
        tri -> 0 dong -> False. Khong the co hai cap token moi tu mot token cu.
        """
        changed = await self.db.execute(
            _REVOKE_IF_ACTIVE, {"jti": jti, "token_hash": token_hash, "now": now}
        )
        return changed == 1

    async def revoke(self, jti: str, now: datetime) -> None:
        """Thu hoi mot token (logout). Da thu hoi roi thi thoi."""
        await self.db.execute(_REVOKE, {"jti": jti, "now": now})

    async def revoke_all_for_user(self, user_id: int, now: datetime) -> int:
        return await self.db.execute(_REVOKE_ALL_FOR_USER, {"user_id": user_id, "now": now})
