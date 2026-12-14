from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from common.testing import generate_rsa_keypair

_PRIVATE_KEY, _PUBLIC_KEY = generate_rsa_keypair()

# Phai dat TRUOC khi import app: Settings doc env ngay luc khoi tao.
os.environ["JWT_PRIVATE_KEY"] = _PRIVATE_KEY
os.environ["JWT_PUBLIC_KEY"] = _PUBLIC_KEY
os.environ.pop("JWT_PRIVATE_KEY_PATH", None)
os.environ.pop("JWT_PUBLIC_KEY_PATH", None)
os.environ.setdefault(
    "DATABASE_URL",
    "mysql+aiomysql://root:1234@127.0.0.1:3306/library_test_db?charset=utf8mb4",
)
os.environ.setdefault("SCHEMA_DIR", str(Path(__file__).resolve().parents[3] / "db"))

from app.main import create_app  # noqa: E402
from app.services.passwords import hash_password  # noqa: E402
from common.sql import SqlDb, get_db  # noqa: E402
from common.testing import create_test_engine, load_schema, rollback_db  # noqa: E402

DATABASE_URL = os.environ["DATABASE_URL"]

# Mat khau dat cho user seed trong moi test (seed chi co hash gia).
PASSWORD = "Matkhau@123"


@pytest.fixture(scope="session")
def private_key() -> str:
    return _PRIVATE_KEY


@pytest.fixture(scope="session")
def schema() -> None:
    load_schema(DATABASE_URL)


@pytest.fixture(scope="session")
async def engine(schema: None) -> AsyncIterator[AsyncEngine]:
    eng = create_test_engine(DATABASE_URL)
    yield eng
    await eng.dispose()


@pytest.fixture(scope="session")
async def password_hash() -> str:
    # argon2 cham co chu dich: bam mot lan cho ca phien.
    return await hash_password(PASSWORD)


@pytest.fixture
async def db(engine: AsyncEngine, password_hash: str) -> AsyncIterator[SqlDb]:
    """SqlDb tu hoan tac; moi user seed co mat khau PASSWORD."""
    async with rollback_db(engine) as s:
        await s.execute("UPDATE users SET password_hash = :h", {"h": password_hash})
        await s.commit()
        yield s


@pytest.fixture
async def client(db: SqlDb) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _override() -> AsyncIterator[SqlDb]:
        yield db

    app.dependency_overrides[get_db] = _override
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def login(client: AsyncClient, username: str, password: str = PASSWORD):
    return await client.post("/api/auth/login", data={"username": username, "password": password})


@pytest.fixture
async def admin_headers(client) -> dict[str, str]:
    token = (await login(client, "admin")).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
