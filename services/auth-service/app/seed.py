"""Dat mat khau dev cho user mau va dam bao co mot ADMIN.

    python task.py seed

db/04_seed.sql gan cho ca 13 user cung mot chuoi bcrypt GIA - khong ai dang
nhap duoc. Script nay:

  1. Tai khoan SEED_ADMIN_USERNAME: tao moi (role ADMIN) neu chua co; neu con
     hash gia thi dat mat khau SEED_ADMIN_PASSWORD.
  2. Moi user con lai VAN CON DUNG chuoi hash gia: dat SEED_DEFAULT_PASSWORD.

Chi dung toi user con hash gia, nen user tao sau nay khong bao gio bi ghi de,
va chay lai lan hai khong thay doi gi.
"""

from __future__ import annotations

import asyncio
import sys

from app.core.config import settings
from app.repositories.role_repo import RoleRepository
from app.repositories.user_repo import UserRepository
from app.services.passwords import hash_password
from common.db import configure_database, dispose_database, get_engine
from common.security import Role
from common.sql import SqlDb

# Chuoi hash gia trong db/04_seed.sql.
PLACEHOLDER_HASH = "$2b$12$KIXQ7lZ5H8yJv3n1QeXO5eN8pQdX9s0kT1uJc2wR3xY4zA5bC6dEf"


async def seed() -> int:
    admin_password = settings.SEED_ADMIN_PASSWORD
    default_password = settings.SEED_DEFAULT_PASSWORD
    if not admin_password or not default_password:
        print("LOI: can SEED_ADMIN_PASSWORD va SEED_DEFAULT_PASSWORD trong .env", file=sys.stderr)
        return 1

    configure_database(settings.DATABASE_URL)
    try:
        async with get_engine().connect() as conn:
            db = SqlDb(conn)
            users = UserRepository(db)
            admin = await users.get_by_username(settings.SEED_ADMIN_USERNAME)

            if admin is None:
                admin_id = await users.insert(
                    username=settings.SEED_ADMIN_USERNAME,
                    password_hash=await hash_password(admin_password),
                    full_name="Quan tri he thong",
                    email=None,
                    phone=None,
                    is_active=True,
                )
                admin_role = await RoleRepository(db).get_by_codes([Role.ADMIN])
                await users.add_roles(admin_id, (role.id for role in admin_role))
                print(
                    f"Tao moi ADMIN '{settings.SEED_ADMIN_USERNAME}' "
                    "(mat khau: SEED_ADMIN_PASSWORD)"
                )
            elif admin["password_hash"] == PLACEHOLDER_HASH:
                await users.set_password_hash(admin["id"], await hash_password(admin_password))
                print(f"Dat mat khau cho '{admin['username']}' (SEED_ADMIN_PASSWORD)")
            else:
                print(f"'{admin['username']}' da co mat khau that, giu nguyen")

            # Cac UPDATE/INSERT o tren da chay ngay (SQL tho, cung transaction),
            # nen admin khong con nam trong ket qua query nay.
            others = await users.with_password_hash(PLACEHOLDER_HASH)
            for user in others:
                # Hash rieng tung user: moi hash co salt rieng.
                await users.set_password_hash(user["id"], await hash_password(default_password))
            if others:
                names = ", ".join(user["username"] for user in others)
                print(f"Dat mat khau SEED_DEFAULT_PASSWORD cho {len(others)} user: {names}")
            else:
                print("Khong con user nao dung hash gia")

            await db.commit()
    finally:
        await dispose_database()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(seed()))
