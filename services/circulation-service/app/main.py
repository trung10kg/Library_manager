from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import router as api_router
from app.clients import Upstreams
from app.core.config import settings
from app.events.publisher import NullBus, RabbitBus
from common.db import configure_database, dispose_database
from common.errors import register_error_handlers
from common.events import EventPublisher
from common.health import add_health_routes
from common.http import create_http_client

API_PREFIX = "/api/circulation"

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(level=settings.LOG_LEVEL)
    configure_database(settings.DATABASE_URL)

    # Mot httpx client cho ca vong doi service (timeout 5s, xem common.http).
    http = create_http_client()
    app.state.upstreams = Upstreams(
        http,
        catalog_url=settings.CATALOG_URL,
        reader_url=settings.READER_URL,
        billing_url=settings.BILLING_URL,
    )

    publisher: EventPublisher | None = None
    app.state.bus = NullBus()
    if settings.RABBITMQ_URL:
        publisher = EventPublisher(settings.RABBITMQ_URL)
        try:
            await publisher.connect()
            app.state.bus = RabbitBus(publisher)
        except Exception:
            # Broker chua chay: muon/tra van chay, chi mat event (log canh bao).
            logger.exception("Khong ket noi duoc RabbitMQ - event se bi bo qua")
            publisher = None

    yield

    if publisher is not None:
        await publisher.close()
    await http.aclose()
    await dispose_database()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Circulation Service",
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
