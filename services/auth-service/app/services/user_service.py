from __future__ import annotations

from typing import Any, NoReturn

from sqlalchemy.exc import IntegrityError

from app.repositories.audit_repo import AuditRepository
from app.repositories.reader_link_repo import ReaderLinkRepository
from app.repositories.refresh_token_repo import RefreshTokenRepository
from app.repositories.role_repo import RoleRepository
from app.repositories.user_repo import UserRepository
from app.schemas.user import RegisterIn, UserCreate, UserOut, UserUpdate
from app.services import passwords
from common.datetime_utils import naive_utc_now
from common.errors import AppError
from common.pagination import Page, PageParams
from common.security import CurrentUser, Role
from common.sql import Row, SqlDb


def _snapshot(user: Row) -> dict[str, Any]:
    """Trang thai de ghi audit. Co y KHONG co password_hash."""
    return {
        "username": user["username"],
        "full_name": user["full_name"],
        "email": user["email"],
        "phone": user["phone"],
        "is_active": user["is_active"],
        "roles": user["roles"],
    }


class UserService:
    """Tao va quan tri tai khoan."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)
        self.tokens = RefreshTokenRepository(db)
        self.readers = ReaderLinkRepository(db)
        self.audit = AuditRepository(db)

    # --- Dung chung ------------------------------------------------------

    async def to_out(self, user: Row) -> UserOut:
        return UserOut.from_user(user, await self.readers.get_reader_id(user["id"]))

    async def create_account(self, data: RegisterIn, roles: list[str]) -> Row:
        """Tao user moi, CHUA commit. Dung chung cho register va admin tao user."""
        await self._ensure_unique(data.username, data.email)
        role_rows = await self.roles.get_by_codes(roles)
        password_hash = await passwords.hash_password(data.password)
        try:
            user_id = await self.users.insert(
                username=data.username,
                password_hash=password_hash,
                full_name=data.full_name,
                email=data.email,
                phone=data.phone,
                is_active=True,
            )
            await self.users.add_roles(user_id, (role["id"] for role in role_rows))
        except IntegrityError:
            await self._conflict(data.username, data.email)
        user = await self.users.get(user_id)
        assert user is not None  # vua INSERT trong cung transaction
        return user

    # --- Quan tri (ADMIN) --------------------------------------------------

    async def list(
        self,
        actor: CurrentUser,
        params: PageParams,
        *,
        q: str | None,
        role: Role | None,
        is_active: bool | None,
    ) -> Page[UserOut]:
        await self._require_active_admin(actor)
        users, total = await self.users.search(
            q=q,
            role=str(role) if role else None,
            is_active=is_active,
            offset=params.offset,
            limit=params.limit,
        )
        reader_ids = await self.readers.get_reader_ids(user["id"] for user in users)
        items = [UserOut.from_user(user, reader_ids.get(user["id"])) for user in users]
        return Page.build(items, total, params)

    async def get(self, actor: CurrentUser, user_id: int) -> UserOut:
        await self._require_active_admin(actor)
        return await self.to_out(await self._get_or_404(user_id))

    async def create(self, actor: CurrentUser, data: UserCreate) -> UserOut:
        admin = await self._require_active_admin(actor)
        user = await self.create_account(data, [str(role) for role in data.roles])
        await self.audit.add(
            actor_id=admin["id"],
            action="USER_CREATE",
            table_name="users",
            record_id=user["id"],
            old_data=None,
            new_data=_snapshot(user),
        )
        await self.db.commit()
        return await self.to_out(user)

    async def update(self, actor: CurrentUser, user_id: int, data: UserUpdate) -> UserOut:
        admin = await self._require_active_admin(actor)
        user = await self._get_or_404(user_id)
        changes = data.model_dump(exclude_unset=True)
        before = _snapshot(user)

        # Chan admin tu khoa minh hoac tu bo quyen ADMIN. Vi admin dang goi
        # luon con hoat dong, dieu nay cung dam bao he thong khong bao gio
        # mat het admin.
        if user["id"] == admin["id"]:
            if changes.get("is_active") is False:
                raise AppError(
                    409, "cannot_modify_self", "Khong the tu khoa tai khoan cua chinh minh"
                )
            new_roles = changes.get("roles")
            if new_roles is not None and Role.ADMIN not in new_roles:
                raise AppError(
                    409, "cannot_modify_self", "Khong the tu bo quyen ADMIN cua chinh minh"
                )

        email = changes.get("email")
        if email is not None and await self.users.email_exists(email, exclude_id=user["id"]):
            raise AppError(409, "email_taken", "Email da duoc su dung")

        # Gia tri moi cua 4 cot = gia tri gui len, cot khong gui giu nguyen.
        profile = {
            "full_name": (
                changes["full_name"] if changes.get("full_name") is not None else user["full_name"]
            ),
            "email": changes["email"] if "email" in changes else user["email"],
            "phone": changes["phone"] if "phone" in changes else user["phone"],
            "is_active": (
                changes["is_active"] if changes.get("is_active") is not None else user["is_active"]
            ),
        }
        # user["roles"] la ma quyen; doi sang id de them / bot dong user_roles.
        current_role_ids = {role["id"] for role in await self.roles.get_by_codes(user["roles"])}
        new_role_ids = current_role_ids
        if changes.get("roles") is not None:
            new_role_ids = {r["id"] for r in await self.roles.get_by_codes(changes["roles"])}

        try:
            if any(profile[key] != before[key] for key in profile):
                await self.users.update_profile(user["id"], **profile)
            await self.users.remove_roles(user["id"], current_role_ids - new_role_ids)
            await self.users.add_roles(user["id"], new_role_ids - current_role_ids)
        except IntegrityError:
            await self._conflict(user["username"], profile["email"], exclude_id=user["id"])

        if before["is_active"] and not profile["is_active"]:
            # Khoa tai khoan: cat moi phien ngay. Access token da phat van song
            # toi da ACCESS_TTL_MINUTES - gioi han cua JWT khong trang thai.
            await self.tokens.revoke_all_for_user(user["id"], naive_utc_now())

        # Doc lai sau UPDATE: audit va response lay dung gia tri trong DB.
        user = await self._get_or_404(user["id"])
        after = _snapshot(user)
        changed = [key for key in after if after[key] != before[key]]
        if changed:
            await self.audit.add(
                actor_id=admin["id"],
                action="USER_UPDATE",
                table_name="users",
                record_id=user["id"],
                old_data={key: before[key] for key in changed},
                new_data={key: after[key] for key in changed},
            )
        await self.db.commit()
        return await self.to_out(user)

    # --- Noi bo ----------------------------------------------------------

    async def _require_active_admin(self, actor: CurrentUser) -> Row:
        """Token noi la ADMIN chua du: tai khoan co the vua bi khoa hoac mat
        quyen trong luc token con song. auth-service so huu bang users nen kiem
        lai o day ton mot query."""
        user = await self.users.get(actor.id)
        if user is None or not user["is_active"] or Role.ADMIN not in user["roles"]:
            raise AppError(403, "forbidden", "Khong du quyen")
        return user

    async def _get_or_404(self, user_id: int) -> Row:
        user = await self.users.get(user_id)
        if user is None:
            raise AppError(404, "not_found", "Khong tim thay tai khoan")
        return user

    async def _ensure_unique(
        self, username: str, email: str | None, exclude_id: int | None = None
    ) -> None:
        if await self.users.username_exists(username, exclude_id):
            raise AppError(409, "username_taken", "Ten dang nhap da duoc su dung")
        if email and await self.users.email_exists(email, exclude_id):
            raise AppError(409, "email_taken", "Email da duoc su dung")

    async def _conflict(
        self, username: str, email: str | None, exclude_id: int | None = None
    ) -> NoReturn:
        """Goi trong except IntegrityError. Luon raise.

        Hai request cung luc cung vuot qua buoc kiem tra truoc; UNIQUE cua DB
        chan request sau. Rollback roi kiem lai de bao dung truong bi trung.
        """
        await self.db.rollback()
        await self._ensure_unique(username, email, exclude_id)
        raise AppError(409, "conflict", "Du lieu vua bi thay doi, vui long thu lai") from None
