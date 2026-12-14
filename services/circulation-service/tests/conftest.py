from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable, Iterable
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from common.testing import generate_rsa_keypair

_PRIVATE_KEY, _PUBLIC_KEY = generate_rsa_keypair()

# Phai dat TRUOC khi import app: Settings doc env ngay luc khoi tao.
os.environ["JWT_PUBLIC_KEY"] = _PUBLIC_KEY
os.environ.pop("JWT_PUBLIC_KEY_PATH", None)
os.environ.setdefault(
    "DATABASE_URL",
    "mysql+aiomysql://root:1234@127.0.0.1:3306/library_test_db?charset=utf8mb4",
)
os.environ.setdefault("SCHEMA_DIR", str(Path(__file__).resolve().parents[3] / "db"))

from tests.fakes import FakeBus, FakeUpstreams  # noqa: E402

from app.api.v1.deps import get_bus, get_upstreams  # noqa: E402
from app.main import create_app  # noqa: E402
from common.security import Role  # noqa: E402
from common.sql import SqlDb, get_db  # noqa: E402
from common.testing import (  # noqa: E402
    create_test_engine,
    load_schema,
    make_token,
    rollback_db,
)

DATABASE_URL = os.environ["DATABASE_URL"]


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


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[SqlDb]:
    async with rollback_db(engine) as d:
        yield d


@pytest.fixture
def upstreams() -> FakeUpstreams:
    return FakeUpstreams()


@pytest.fixture
def bus() -> FakeBus:
    return FakeBus()


@pytest.fixture
async def client(db: SqlDb, upstreams: FakeUpstreams, bus: FakeBus) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _db() -> AsyncIterator[SqlDb]:
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_upstreams] = lambda: upstreams
    app.dependency_overrides[get_bus] = lambda: bus
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


# --- Token ------------------------------------------------------------------


@pytest.fixture
def headers(private_key: str) -> Callable[..., dict[str, str]]:
    def _headers(roles: Iterable[Role], *, user_id: int = 2, reader_id: int | None = None):
        token = make_token(private_key, user_id=user_id, roles=list(roles), reader_id=reader_id)
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture
def staff(headers) -> dict[str, str]:
    """thuthu01 - user 2 co that (loans.staff_id co FK toi users)."""
    return headers([Role.LIBRARIAN])


@pytest.fixture
def admin(headers) -> dict[str, str]:
    return headers([Role.ADMIN], user_id=1)


@pytest.fixture
def reader(headers) -> dict[str, str]:
    """docgia01: user 4, reader 1 (sinh vien)."""
    return headers([Role.READER], user_id=4, reader_id=1)


@pytest.fixture
def reader5(headers) -> dict[str, str]:
    """docgia05: user 8, reader 5 (giang vien) - dang PENDING sach 10 trong seed."""
    return headers([Role.READER], user_id=8, reader_id=5)
