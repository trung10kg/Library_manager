"""Gui event nghiep vu len RabbitMQ.

Chi publish SAU KHI commit. Khong co RabbitMQ (RABBITMQ_URL rong, hoac broker
chua chay) thi dung NullBus: ghi log canh bao, nghiep vu muon/tra van chay -
nhung billing se khong tu lap phat cho toi khi co broker.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

from common.events import EventPublisher

logger = logging.getLogger(__name__)

# Ten event circulation phat ra (routing key tren exchange library.events).
LOAN_CREATED = "loan.created"
LOAN_RETURNED = "loan.returned"
LOAN_RETURNED_LATE = "loan.returned_late"  # billing lap phat OVERDUE
LOAN_ITEM_LOST = "loan.item_lost"  # billing lap phat LOST


class EventBus(Protocol):
    async def publish(self, type_: str, payload: dict[str, Any]) -> None: ...


class RabbitBus:
    def __init__(self, publisher: EventPublisher) -> None:
        self.publisher = publisher

    async def publish(self, type_: str, payload: dict[str, Any]) -> None:
        try:
            await self.publisher.publish(type_, payload)
        except Exception:
            # Nghiep vu da commit; mat event chi lam billing khong tu lap phat.
            # Ghi log day du de thu thu lap phat tay neu can.
            logger.exception("Publish %s that bai: %s", type_, payload)


class NullBus:
    async def publish(self, type_: str, payload: dict[str, Any]) -> None:
        logger.warning("Khong co RabbitMQ - bo qua event %s: %s", type_, payload)
