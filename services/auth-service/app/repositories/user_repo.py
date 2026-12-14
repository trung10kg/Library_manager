"""Bang users + user_roles. SQL thuan, ket qua la dict - khong ORM.

Mot user tra ve la dict cac cot cua users, them khoa "roles" = danh sach ma
quyen (sap xep) nap bang mot cau JOIN rieng. So sanh username/email di qua
collation utf8mb4_unicode_ci nen khong phan biet hoa thuong - khop UNIQUE.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from sqlalchemy import TextClause, bindparam, text

from common.sql import Row, SqlDb, like_pattern

_USER_COLUMNS = (
    "users.id, users.username, users.password_hash, users.full_name, users.email, "
    "users.phone, users.is_active, users.last_login_at, users.created_at, users.updated_at"
)

_GET_BY_ID = text(f"SELECT {_USER_COLUMNS} FROM users WHERE users.id = :user_id")

_GET_BY_USERNAME = text(f"SELECT {_USER_COLUMNS} FROM users WHERE users.username = :username")

_WITH_PASSWORD_HASH = text(
    f"SELECT {_USER_COLUMNS} FROM users WHERE users.password_hash = :password_hash "
    "ORDER BY users.id"
)

# Quyen cua nhieu user trong mot cau (khong N+1).
_ROLES_OF = text(
    "SELECT user_roles.user_id, roles.code FROM user_roles "
    "JOIN roles ON roles.id = user_roles.role_id "
    "WHERE user_roles.user_id IN :user_ids ORDER BY roles.code"
).bindparams(bindparam("user_ids", expanding=True))

_USERNAME_EXISTS = text(
    "SELECT 1 FROM users "
    "WHERE username = :username AND (:exclude_id IS NULL OR id <> :exclude_id) "
    "LIMIT 1"
)

_EMAIL_EXISTS = text(
    "SELECT 1 FROM users "
    "WHERE email = :email AND (:exclude_id IS NULL OR id <> :exclude_id) "
    "LIMIT 1"
)

_INSERT = text(
    "INSERT INTO users (username, password_hash, full_name, email, phone, is_active) "
    "VALUES (:username, :password_hash, :full_name, :email, :phone, :is_active)"
)

# Schema khong khai bao ON UPDATE CURRENT_TIMESTAMP: moi UPDATE users tu bump
# updated_at.
_UPDATE_PROFILE = text(
    "UPDATE users SET full_name = :full_name, email = :email, phone = :phone, "
    "is_active = :is_active, updated_at = CURRENT_TIMESTAMP "
    "WHERE id = :user_id"
)

_SET_LAST_LOGIN = text(
    "UPDATE users SET last_login_at = :now, updated_at = CURRENT_TIMESTAMP WHERE id = :user_id"
)

_SET_PASSWORD_HASH = text(
    "UPDATE users SET password_hash = :password_hash, updated_at = CURRENT_TIMESTAMP "
    "WHERE id = :user_id"
)

_ADD_ROLE = text("INSERT INTO user_roles (user_id, role_id) VALUES (:user_id, :role_id)")

_REMOVE_ROLES = text(
    "DELETE FROM user_roles WHERE user_id = :user_id AND role_id IN :role_ids"
).bindparams(bindparam("role_ids", expanding=True))


class UserRepository:
    """Truy van bang users / user_roles. Khong chua nghiep vu, khong raise HTTP."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    # --- Doc -----------------------------------------------------------------

    async def _with_roles(self, rows: list[Row]) -> list[Row]:
        """Gan khoa "roles" (danh sach ma quyen) cho tung dong user."""
        if not rows:
            return rows
        codes: dict[int, list[str]] = {row["id"]: [] for row in rows}
        for r in await self.db.fetch_all(_ROLES_OF, {"user_ids": list(codes)}):
            codes[r["user_id"]].append(r["code"])
        for row in rows:
            row["is_active"] = bool(row["is_active"])  # TINYINT(1) -> bool
            row["roles"] = codes[row["id"]]
        return rows

    async def _one(self, sql: TextClause, params: dict[str, Any]) -> Row | None:
        row = await self.db.fetch_one(sql, params)
        return (await self._with_roles([row]))[0] if row else None

    async def get(self, user_id: int) -> Row | None:
        return await self._one(_GET_BY_ID, {"user_id": user_id})

    async def get_by_username(self, username: str) -> Row | None:
        return await self._one(_GET_BY_USERNAME, {"username": username})

    async def username_exists(self, username: str, exclude_id: int | None = None) -> bool:
        params = {"username": username, "exclude_id": exclude_id}
        return await self.db.fetch_one(_USERNAME_EXISTS, params) is not None

    async def email_exists(self, email: str, exclude_id: int | None = None) -> bool:
        params = {"email": email, "exclude_id": exclude_id}
        return await self.db.fetch_one(_EMAIL_EXISTS, params) is not None

    async def search(
        self,
        *,
        q: str | None,
        role: str | None,
        is_active: bool | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Row], int]:
        # Chi ghep cac doan WHERE co dinh viet san; gia tri nguoi dung luon di
        # qua tham so :ten, khong bao gio noi vao chuoi SQL.
        conditions: list[str] = []
        params: dict[str, object] = {}
        if q:
            conditions.append(
                "(users.username LIKE :q ESCAPE '!' "
                "OR users.full_name LIKE :q ESCAPE '!' "
                "OR users.email LIKE :q ESCAPE '!')"
            )
            params["q"] = like_pattern(q)
        if role:
            conditions.append(
                "EXISTS (SELECT 1 FROM user_roles "
                "JOIN roles ON roles.id = user_roles.role_id "
                "WHERE user_roles.user_id = users.id AND roles.code = :role)"
            )
            params["role"] = role
        if is_active is not None:
            conditions.append("users.is_active = :is_active")
            params["is_active"] = is_active
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.db.fetch_value(f"SELECT COUNT(*) FROM users {where}", params)
        rows = await self.db.fetch_all(
            f"SELECT {_USER_COLUMNS} FROM users {where} "
            "ORDER BY users.id LIMIT :limit OFFSET :offset",
            {**params, "limit": limit, "offset": offset},
        )
        return await self._with_roles(rows), int(total or 0)

    async def with_password_hash(self, password_hash: str) -> list[Row]:
        rows = await self.db.fetch_all(_WITH_PASSWORD_HASH, {"password_hash": password_hash})
        return await self._with_roles(rows)

    # --- Ghi: chua commit, service quyet dinh transaction --------------------

    async def insert(
        self,
        *,
        username: str,
        password_hash: str,
        full_name: str,
        email: str | None,
        phone: str | None,
        is_active: bool,
    ) -> int:
        """INSERT mot user, tra ve id moi. Trung username/email -> IntegrityError."""
        return await self.db.insert(
            _INSERT,
            {
                "username": username,
                "password_hash": password_hash,
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "is_active": is_active,
            },
        )

    async def update_profile(
        self,
        user_id: int,
        *,
        full_name: str,
        email: str | None,
        phone: str | None,
        is_active: bool,
    ) -> None:
        """Ghi de ca 4 cot. Trung email -> IntegrityError."""
        await self.db.execute(
            _UPDATE_PROFILE,
            {
                "user_id": user_id,
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "is_active": is_active,
            },
        )

    async def set_last_login(self, user_id: int, now: datetime) -> None:
        await self.db.execute(_SET_LAST_LOGIN, {"user_id": user_id, "now": now})

    async def set_password_hash(self, user_id: int, password_hash: str) -> None:
        await self.db.execute(
            _SET_PASSWORD_HASH, {"user_id": user_id, "password_hash": password_hash}
        )

    async def add_roles(self, user_id: int, role_ids: Iterable[int]) -> None:
        rows = [{"user_id": user_id, "role_id": role_id} for role_id in role_ids]
        if rows:
            await self.db.execute(_ADD_ROLE, rows)

    async def remove_roles(self, user_id: int, role_ids: Iterable[int]) -> None:
        ids = list(role_ids)
        if ids:
            await self.db.execute(_REMOVE_ROLES, {"user_id": user_id, "role_ids": ids})
