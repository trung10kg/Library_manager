"""common.sql.SqlDb - lop SQL thuan dung cho catalog/reader/circulation."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text

from common.sql import SqlDb
from common.testing import create_test_engine, load_schema, rollback_db

DATABASE_URL = os.environ.get("DATABASE_URL", "")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL.startswith("mysql+aiomysql://"),
    reason="Can DATABASE_URL tro toi MySQL test - chay bang: python task.py test",
)

_COUNT = text("SELECT COUNT(*) FROM shelves WHERE code = :code")
_INSERT = text("INSERT INTO shelves (code, location) VALUES (:code, :location)")


@pytest.fixture(scope="module")
def schema() -> None:
    load_schema(DATABASE_URL)


@pytest.fixture
async def engine(schema: None):
    eng = create_test_engine(DATABASE_URL)
    yield eng
    await eng.dispose()


async def test_fetch_tra_ve_dict(engine):
    async with rollback_db(engine) as db:
        row = await db.fetch_one("SELECT id, code FROM shelves WHERE id = :id", {"id": 1})
        assert row == {"id": 1, "code": "A1"}
        assert await db.fetch_one("SELECT id FROM shelves WHERE id = :id", {"id": -1}) is None
        rows = await db.fetch_all("SELECT id FROM shelves ORDER BY id LIMIT 2")
        assert rows == [{"id": 1}, {"id": 2}]


async def test_insert_tra_ve_id_moi(engine):
    async with rollback_db(engine) as db:
        new_id = await db.insert(_INSERT, {"code": "ZZ1", "location": "Test"})
        row = await db.fetch_one("SELECT code FROM shelves WHERE id = :id", {"id": new_id})
        assert row == {"code": "ZZ1"}


async def test_execute_tra_ve_rowcount(engine):
    async with rollback_db(engine) as db:
        changed = await db.execute(
            "UPDATE shelves SET location = :loc WHERE id IN (1, 2)", {"loc": "X"}
        )
        assert changed == 2


async def test_rollback_bo_thay_doi_chua_commit(engine):
    async with rollback_db(engine) as db:
        await db.insert(_INSERT, {"code": "ZZ2", "location": None})
        await db.rollback()
        assert await db.fetch_value(_COUNT, {"code": "ZZ2"}) == 0


async def test_commit_giu_thay_doi_trong_test_va_bien_mat_sau_test(engine):
    async with rollback_db(engine) as db:
        await db.insert(_INSERT, {"code": "ZZ3", "location": None})
        await db.commit()
        await db.rollback()  # khong con gi de rollback: ZZ3 da commit
        assert await db.fetch_value(_COUNT, {"code": "ZZ3"}) == 1

    async with engine.connect() as conn:
        assert await SqlDb(conn).fetch_value(_COUNT, {"code": "ZZ3"}) == 0
