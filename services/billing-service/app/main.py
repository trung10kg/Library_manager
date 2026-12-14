from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import router as api_router
from app.core.config import settings
from app.events.consumer import build_consumer
from common.db import configure_database, dispose_database
from common.errors import register_error_handlers
from common.events import BaseConsumer
from common.health import add_health_routes

API_PREFIX = "/api/billing"

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(level=settings.LOG_LEVEL)
    configure_database(settings.DATABASE_URL)

    # Nghe event cua circulation de tu lap phat. Khong co broker thi REST API
    # van chay; phat qua han / mat sach khi do phai lap tay.
    consumer: BaseConsumer | None = None
    if settings.RABBITMQ_URL:
        consumer = build_consumer(settings.RABBITMQ_URL)
        try:
            await consumer.start()
        except Exception:
            logger.exception("Khong ket noi duoc RabbitMQ - billing se khong tu lap phat")
            consumer = None

    yield

    if consumer is not None:
        await consumer.stop()
    await dispose_database()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Billing Service",
        version="0.1.0",
        lifespan=lifespan,
        # Docs nam duoi prefix de mo duoc qua gateway.
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        redoc_url=None,
    )
    register_error_handlers(app)
    add_health_routes(app, API_PREFIX, settings.SERVICE_NAME)
    app.include_router(api_router, prefix=API_PREFIX)
    return app


app = create_app()
