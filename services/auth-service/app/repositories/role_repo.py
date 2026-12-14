from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import bindparam, text

from common.sql import Row, SqlDb

_BY_CODES = text(
    "SELECT roles.id, roles.code FROM roles WHERE roles.code IN :codes ORDER BY roles.id"
).bindparams(bindparam("codes", expanding=True))


class RoleRepository:
    """Bang roles. SQL thuan, ket qua la dict {id, code}."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db

    async def get_by_codes(self, codes: Iterable[str]) -> list[Row]:
        wanted = sorted({str(code) for code in codes})
        roles = await self.db.fetch_all(_BY_CODES, {"codes": wanted})
        missing = set(wanted) - {role["code"] for role in roles}
        if missing:
            # Bang roles thieu dong seed: loi cau hinh DB, khong phai loi nguoi dung.
            raise RuntimeError(f"Bang roles thieu: {', '.join(sorted(missing))}")
        return roles
