"""Consumer event: tu lap phat tu loan.returned_late / loan.item_lost."""

from __future__ import annotations

from decimal import Decimal

import pytest
from tests.seed_ids import CLEAN_READER_ID

from app.events.handlers import handle_fine_event
from common.events import EventEnvelope
from common.sql import SqlDb
from common.testing import rollback_db


@pytest.fixture
async def db(engine):
    async with rollback_db(engine) as d:
        yield d


def late_event(**payload) -> EventEnvelope:
    body = {
        "loan_item_id": 11,
        "reader_id": CLEAN_READER_ID,
        "days_late": 3,
        "fine_per_day": "2000.00",
        "amount": "6000.00",
    }
    body.update(payload)
    return EventEnvelope(type="loan.returned_late", payload=body)


async def fines_of(db: SqlDb) -> list[dict]:
    return await db.fetch_all(
        "SELECT fine_type, amount, status, loan_item_id, notes FROM fines "
        "WHERE reader_id = :r ORDER BY id",
        {"r": CLEAN_READER_ID},
    )


async def test_tra_tre_tu_lap_phat_overdue(db):
    fine_id = await handle_fine_event(db, late_event())
    assert fine_id is not None
    rows = await fines_of(db)
    assert len(rows) == 1
    assert rows[0]["fine_type"] == "OVERDUE"
    assert rows[0]["amount"] == Decimal("6000.00")
    assert rows[0]["status"] == "UNPAID"
    assert rows[0]["loan_item_id"] == 11
    assert "3 ngay" in rows[0]["notes"]


async def test_mat_sach_tu_lap_phat_lost(db):
    event = EventEnvelope(
        type="loan.item_lost",
        payload={
            "loan_item_id": 11,
            "reader_id": CLEAN_READER_ID,
            "copy_id": 11,
            "amount": "100000.00",
        },
    )
    await handle_fine_event(db, event)
    rows = await fines_of(db)
    assert [(r["fine_type"], r["amount"]) for r in rows] == [("LOST", Decimal("100000.00"))]


async def test_event_gui_lai_khong_phat_trung(db):
    event = late_event()
    assert await handle_fine_event(db, event) is not None
    assert await handle_fine_event(db, event) is None  # RabbitMQ redeliver
    assert len(await fines_of(db)) == 1
    assert (
        await db.fetch_value(
            "SELECT COUNT(*) FROM processed_events WHERE event_id = :id", {"id": event.event_id}
        )
        == 1
    )


async def test_event_la_bi_bo_qua(db):
    assert await handle_fine_event(db, EventEnvelope(type="loan.created", payload={})) is None
    assert await fines_of(db) == []


async def test_so_tien_0_khong_lap_phat_nhung_van_ghi_da_xu_ly(db):
    event = late_event(amount="0")
    assert await handle_fine_event(db, event) is None
    assert await fines_of(db) == []
    assert (
        await db.fetch_value(
            "SELECT COUNT(*) FROM processed_events WHERE event_id = :id", {"id": event.event_id}
        )
        == 1
    )


async def test_payload_thieu_truong_bao_loi_ro_va_khong_ghi_gi(db):
    event = EventEnvelope(type="loan.returned_late", payload={"amount": "5000"})
    with pytest.raises(ValueError, match="reader_id"):
        await handle_fine_event(db, event)
    assert (
        await db.fetch_value(
            "SELECT COUNT(*) FROM processed_events WHERE event_id = :id", {"id": event.event_id}
        )
        == 0
    )
