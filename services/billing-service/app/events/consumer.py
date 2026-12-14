"""Consumer RabbitMQ cua billing: queue billing.loan-events.

Moi message mot connection + transaction rieng. Handler nem loi thi message
vao dead-letter queue billing.loan-events.dlq (xem common.events.BaseConsumer).
"""

from __future__ import annotations

from app.events.handlers import FINE_BY_EVENT, QUEUE, handle_fine_event
from common.db import get_engine
from common.events import BaseConsumer, EventEnvelope
from common.sql import SqlDb


async def _on_event(envelope: EventEnvelope) -> None:
    async with get_engine().connect() as conn:
        await handle_fine_event(SqlDb(conn), envelope)


def build_consumer(rabbitmq_url: str) -> BaseConsumer:
    consumer = BaseConsumer(rabbitmq_url, QUEUE, routing_keys=list(FINE_BY_EVENT))
    for event_type in FINE_BY_EVENT:
        consumer.register(event_type, _on_event)
    return consumer
