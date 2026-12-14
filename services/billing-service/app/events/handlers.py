"""Xu ly event tu circulation: tu lap khoan phat.

    loan.returned_late -> fine OVERDUE (so ngay tre x tien phat/ngay)
    loan.item_lost     -> fine LOST    (gia ban sao)

Idempotent: event_id ghi vao processed_events TRONG CUNG transaction voi
INSERT fines. RabbitMQ gui lai cung mot event -> INSERT trung khoa chinh ->
bo qua, khong phat hai lan. SQL thuan, khong ORM.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.enums import FineStatus, FineType
from common.events import EventEnvelope
from common.sql import SqlDb, violates

logger = logging.getLogger(__name__)

CONSUMER = "billing"
QUEUE = "billing.loan-events"

FINE_BY_EVENT = {
    "loan.returned_late": FineType.OVERDUE,
    "loan.item_lost": FineType.LOST,
}

_MARK_PROCESSED = text(
    "INSERT INTO processed_events (consumer, event_id, event_type) "
    "VALUES (:consumer, :event_id, :event_type)"
)

_INSERT_FINE = text(
    "INSERT INTO fines (loan_item_id, reader_id, fine_type, amount, status, notes) "
    "VALUES (:loan_item_id, :reader_id, :fine_type, :amount, :status, :notes)"
)


def _notes(envelope: EventEnvelope) -> str:
    p = envelope.payload
    if envelope.type == "loan.returned_late":
        return f"Tu dong: tra tre {p.get('days_late')} ngay x {p.get('fine_per_day')}d"
    return f"Tu dong: mat ban sao #{p.get('copy_id')}"


async def handle_fine_event(db: SqlDb, envelope: EventEnvelope) -> int | None:
    """Lap phat tu event. Tra ve id khoan phat, hoac None neu bo qua."""
    fine_type = FINE_BY_EVENT.get(envelope.type)
    if fine_type is None:
        return None
    # Kiem truoc khi ghi: payload hong thi bao loi ro rang (message vao DLQ),
    # khong de lo mot nua transaction.
    missing = [key for key in ("reader_id", "amount") if key not in envelope.payload]
    if missing:
        raise ValueError(f"{envelope.type} {envelope.event_id}: payload thieu {', '.join(missing)}")

    try:
        await db.execute(
            _MARK_PROCESSED,
            {"consumer": CONSUMER, "event_id": envelope.event_id, "event_type": envelope.type},
        )
    except IntegrityError as exc:
        await db.rollback()
        if violates(exc, "PRIMARY"):
            logger.info("Bo qua event da xu ly %s (%s)", envelope.event_id, envelope.type)
            return None
        raise

    payload = envelope.payload
    amount = Decimal(str(payload.get("amount", "0")))
    fine_id: int | None = None
    if amount > 0:
        fine_id = await db.insert(
            _INSERT_FINE,
            {
                "loan_item_id": payload.get("loan_item_id"),
                "reader_id": payload["reader_id"],
                "fine_type": fine_type,
                "amount": amount,
                "status": FineStatus.UNPAID,
                "notes": _notes(envelope),
            },
        )
    await db.commit()
    logger.info("Event %s -> fine %s (%s)", envelope.type, fine_id, amount)
    return fine_id
