"""Gateway thay nginx khi chay khong Docker (`python task.py dev --no-docker`).

Lam dung viec cua default.conf.template o cong 8000:
  - /api/<prefix>/... chuyen tiep nguyen ven toi service tuong ung;
  - /docs tra trang docs.html (Swagger gop ca 5 service);
  - service chua chay -> 503 JSON, prefix la -> 404 JSON.

Upstream doc tu bien UPSTREAM_* (cung ten voi docker-compose.yml), task.py
dat san. Chi dung de dev, khong thay nginx khi ban giao.
"""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

logger = logging.getLogger("dev_gateway")

DOCS_HTML = Path(__file__).resolve().parent / "docs.html"

# prefix trong /api/<prefix>/ -> bien moi truong chua host:port.
_UPSTREAM_ENV = {
    "auth": "UPSTREAM_AUTH",
    "catalog": "UPSTREAM_CATALOG",
    "readers": "UPSTREAM_READER",
    "circulation": "UPSTREAM_CIRCULATION",
    "billing": "UPSTREAM_BILLING",
}
UPSTREAMS = {prefix: os.environ[env] for prefix, env in _UPSTREAM_ENV.items() if env in os.environ}

# Header gan voi mot ket noi, khong duoc chuyen tiep qua proxy. Host bo di de
# httpx tu dat theo upstream; content-length/encoding do Response tinh lai
# (httpx da giai nen body).
_HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "content-encoding",
}


def _error(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail, "code": code}, status_code=status)


@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[None]:
    # Timeout giong nginx: 5s ket noi, 30s doi phan hoi.
    app.state.client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0))
    yield
    await app.state.client.aclose()


async def proxy(request: Request) -> Response:
    prefix = request.path_params["prefix"]
    upstream = UPSTREAMS.get(prefix)
    if upstream is None:
        return _error(404, "not_found", "Khong tim thay duong dan")

    url = f"http://{upstream}{request.url.path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in _HOP_BY_HOP}
    if request.client:
        headers["x-forwarded-for"] = request.client.host

    client: httpx.AsyncClient = request.app.state.client
    try:
        resp = await client.request(
            request.method, url, headers=headers, content=await request.body()
        )
    except httpx.RequestError as exc:
        logger.warning("Khong goi duoc %s: %s", url, exc)
        return _error(503, "upstream_unavailable", "Service khong phan hoi")

    out_headers = {k: v for k, v in resp.headers.items() if k.lower() not in _HOP_BY_HOP}
    return Response(content=resp.content, status_code=resp.status_code, headers=out_headers)


async def docs(_: Request) -> Response:
    return FileResponse(DOCS_HTML, media_type="text/html", headers={"Cache-Control": "no-cache"})


async def health(_: Request) -> Response:
    return JSONResponse({"status": "ok", "service": "gateway"})


async def root(_: Request) -> Response:
    return RedirectResponse("/docs", status_code=302)


app = Starlette(
    lifespan=lifespan,
    routes=[
        Route("/", root),
        Route("/docs", docs),
        Route("/health", health),
        Route(
            "/api/{prefix}/{path:path}",
            proxy,
            methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
        ),
        # Endpoint ngay tai goc prefix (GET/POST /api/readers): khong co route nay
        # thi Starlette redirect sang /api/readers/, service lai redirect ve -> vong lap.
        Route(
            "/api/{prefix}",
            proxy,
            methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
        ),
    ],
)
