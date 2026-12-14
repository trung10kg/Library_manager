from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable, Iterable
from dataclasses import dataclass, field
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


def _client_for(app) -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )


@pytest.fixture(scope="session")
def private_key() -> str:
    return _PRIVATE_KEY


@pytest.fixture(scope="session")
def schema() -> None:
    """Dung lai library_test_db tu db/*.sql, mot lan cho ca phien."""
    load_schema(DATABASE_URL)


@pytest.fixture(scope="session")
async def engine(schema: None) -> AsyncIterator[AsyncEngine]:
    eng = create_test_engine(DATABASE_URL)
    yield eng
    await eng.dispose()


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[SqlDb]:
    """Moi test mot SqlDb tu hoan tac - DB sach cho test sau."""
    async with rollback_db(engine) as d:
        yield d


@pytest.fixture
async def client(db: SqlDb) -> AsyncIterator[AsyncClient]:
    """Client dung chung SqlDb voi test: test thay ngay du lieu request ghi."""
    app = create_app()

    async def _override() -> AsyncIterator[SqlDb]:
        yield db

    app.dependency_overrides[get_db] = _override
    async with _client_for(app) as c:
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
    return headers([Role.LIBRARIAN])


@pytest.fixture
def reader(headers) -> dict[str, str]:
    return headers([Role.READER], user_id=4, reader_id=1)


# --- Test race: connection that, commit that ----------------------------------


@dataclass
class RealEnv:
    """Moi request mot connection rieng va commit that - nhu khi chay that.

    Savepoint khong chia se giua cac connection nen test hai request song song
    khong dung duoc rollback_db. Tu xoa ban doc (va the) da tao sau test.
    """

    client: AsyncClient
    engine: AsyncEngine
    reader_ids: list[int] = field(default_factory=list)

    async def create_reader(self, full_name: str) -> int:
        async with self.engine.connect() as conn:
            db = SqlDb(conn)
            reader_id = await db.insert(
                "INSERT INTO readers (full_name) VALUES (:full_name)", {"full_name": full_name}
            )
            await db.commit()
        self.reader_ids.append(reader_id)
        return reader_id


@pytest.fixture
async def real_env(engine: AsyncEngine) -> AsyncIterator[RealEnv]:
    app = create_app()

    async def _override() -> AsyncIterator[SqlDb]:
        async with engine.connect() as conn:
            yield SqlDb(conn)

    app.dependency_overrides[get_db] = _override
    async with _client_for(app) as c:
        env = RealEnv(client=c, engine=engine)
        yield env

    if env.reader_ids:
        async with engine.connect() as conn:
            db = SqlDb(conn)
            for reader_id in env.reader_ids:
                params = {"id": reader_id}
                await db.execute("DELETE FROM library_cards WHERE reader_id = :id", params)
                await db.execute("DELETE FROM readers WHERE id = :id", params)
            await db.commit()
