"""Khung service: health, dinh dang loi, va day noi xac thuc trong deps.py."""

from __future__ import annotations

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient

from app.api.v1.deps import AnyUser, StaffUser
from app.main import API_PREFIX, create_app
from common.security import Role
from common.testing import make_token

SERVICE_NAME = "reader-service"


async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": SERVICE_NAME}


async def test_health_duoi_prefix_goi_duoc_qua_gateway(client):
    resp = await client.get(f"{API_PREFIX}/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == SERVICE_NAME


async def test_openapi_nam_duoi_prefix(client):
    assert (await client.get(f"{API_PREFIX}/openapi.json")).status_code == 200
    # Duong mac dinh cua FastAPI phai khong con, neu khong gateway se khong
    # dinh tuyen duoc toi docs.
    assert (await client.get("/openapi.json")).status_code == 404


async def test_route_la_tra_json_dung_dinh_dang(client):
    # 3 doan: khong khop route nao ({reader_id} chi la mot doan).
    resp = await client.get(f"{API_PREFIX}/khong/co/dau")
    assert resp.status_code == 404
    assert resp.json()["code"] == "not_found"


# --- Day noi xac thuc: deps.py cua service nay co dung khong ----------------


@pytest.fixture
def probe_client():
    app = create_app()
    router = APIRouter()

    @router.get("/probe/any")
    async def _any(user: AnyUser) -> dict:
        return {"id": user.id, "roles": sorted(user.roles)}

    @router.get("/probe/staff")
    async def _staff(user: StaffUser) -> dict:
        return {"id": user.id}

    app.include_router(router)
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )


async def test_khong_co_token_ra_401(probe_client):
    async with probe_client as c:
        resp = await c.get("/probe/any")
    assert resp.status_code == 401
    assert resp.json()["code"] == "not_authenticated"


async def test_reader_vao_duoc_route_chung(probe_client, private_key):
    token = make_token(private_key, user_id=4, roles=[Role.READER], reader_id=1)
    async with probe_client as c:
        resp = await c.get("/probe/any", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json() == {"id": 4, "roles": ["READER"]}


async def test_reader_bi_chan_o_route_staff(probe_client, private_key):
    token = make_token(private_key, user_id=4, roles=[Role.READER], reader_id=1)
    async with probe_client as c:
        resp = await c.get("/probe/staff", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden"


async def test_thu_thu_vao_duoc_route_staff(probe_client, private_key):
    token = make_token(private_key, user_id=2, roles=[Role.LIBRARIAN])
    async with probe_client as c:
        resp = await c.get("/probe/staff", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
