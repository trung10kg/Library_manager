"""Chinh sach muon, bao cao qua han, va HTTP client sang service khac."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import httpx
import pytest
import respx

from app.clients import Upstreams
from common.errors import AppError
from common.security import CurrentUser, Role

BASE = "/api/circulation"


# --- Chinh sach -----------------------------------------------------------------


async def test_xem_chinh_sach(client, reader):
    policies = (await client.get(f"{BASE}/policies", headers=reader)).json()
    student = next(p for p in policies if p["reader_type"] == "STUDENT")
    assert student["max_loan_items"] == 5
    assert student["fine_per_day"] == "2000.00"


async def test_admin_sua_chinh_sach(client, admin, staff):
    resp = await client.patch(f"{BASE}/policies/1", json={"max_loan_items": 6}, headers=admin)
    assert resp.status_code == 200
    assert resp.json()["max_loan_items"] == 6
    assert (
        await client.patch(f"{BASE}/policies/1", json={"max_loan_items": 7}, headers=staff)
    ).status_code == 403
    assert (
        await client.patch(f"{BASE}/policies/99", json={"max_loan_items": 7}, headers=admin)
    ).status_code == 404


async def test_tat_chinh_sach_thi_khong_muon_duoc(client, admin, staff):
    await client.patch(f"{BASE}/policies/1", json={"is_active": False}, headers=admin)
    resp = await client.post(f"{BASE}/loans", json={"reader_id": 2, "copy_ids": [1]}, headers=staff)
    assert resp.json()["code"] == "no_policy"


# --- Bao cao qua han --------------------------------------------------------------


async def test_bao_cao_qua_han_khop_voi_db(client, staff, db):
    today = date.today()
    expected = await db.fetch_all(
        "SELECT li.id, li.due_date, p.fine_per_day FROM loan_items li "
        "JOIN loans l ON l.id = li.loan_id JOIN loan_policies p ON p.id = l.policy_id "
        "WHERE li.returned_at IS NULL AND li.due_date < :today",
        {"today": today},
    )
    resp = await client.get(f"{BASE}/reports/overdue", params={"size": 100}, headers=staff)
    body = resp.json()
    assert body["total"] == len(expected)
    assert {i["loan_item_id"] for i in body["items"]} == {r["id"] for r in expected}
    total = sum(Decimal((today - r["due_date"]).days) * r["fine_per_day"] for r in expected)
    assert Decimal(body["total_estimated_fine"]) == total
    # Sap theo han tra, cu nhat truoc.
    dues = [i["due_date"] for i in body["items"]]
    assert dues == sorted(dues)


async def test_bao_cao_loc_theo_ban_doc_va_so_ngay(client, staff):
    body = (
        await client.get(
            f"{BASE}/reports/overdue", params={"reader_id": 1, "min_days": 30}, headers=staff
        )
    ).json()
    assert {i["reader_id"] for i in body["items"]} <= {1}
    assert all(i["days_overdue"] >= 30 for i in body["items"])


async def test_bao_cao_chi_thu_thu(client, reader):
    assert (await client.get(f"{BASE}/reports/overdue", headers=reader)).status_code == 403


# --- HTTP client that (app/clients.py) --------------------------------------------

USER = CurrentUser(id=2, username="thuthu01", roles=frozenset({Role.LIBRARIAN}), token="tok123")


@pytest.fixture
async def real_upstreams():
    async with httpx.AsyncClient() as http:
        yield Upstreams(
            http,
            catalog_url="http://catalog/api/catalog",
            reader_url="http://reader/api/readers",
            billing_url="http://billing/api/billing",
        )


@respx.mock
async def test_client_forward_token_va_dung_duong_dan(real_upstreams):
    route = respx.post("http://catalog/api/catalog/copies/5/checkout").mock(
        return_value=httpx.Response(200, json={"id": 5, "status": "ON_LOAN"})
    )
    respx.get("http://reader/api/readers/1/eligibility").mock(
        return_value=httpx.Response(200, json={"eligible": True})
    )
    respx.get("http://billing/api/billing/readers/1/outstanding").mock(
        return_value=httpx.Response(200, json={"has_outstanding": False})
    )

    assert (await real_upstreams.catalog.checkout(USER, 5))["status"] == "ON_LOAN"
    assert route.calls[0].request.headers["Authorization"] == "Bearer tok123"
    assert (await real_upstreams.reader.eligibility(USER, 1))["eligible"] is True
    assert (await real_upstreams.billing.outstanding(USER, 1))["has_outstanding"] is False


@respx.mock
async def test_client_giu_nguyen_ma_loi_4xx(real_upstreams):
    respx.post("http://catalog/api/catalog/copies/5/checkout").mock(
        return_value=httpx.Response(
            409, json={"code": "copy_not_available", "detail": "Ban sao khong con san"}
        )
    )
    with pytest.raises(AppError) as err:
        await real_upstreams.catalog.checkout(USER, 5)
    assert (err.value.status_code, err.value.code) == (409, "copy_not_available")


@respx.mock
async def test_client_service_chet_thanh_503(real_upstreams):
    respx.get("http://reader/api/readers/1/eligibility").mock(
        side_effect=httpx.ConnectError("refused")
    )
    with pytest.raises(AppError) as err:
        await real_upstreams.reader.eligibility(USER, 1)
    assert (err.value.status_code, err.value.code) == (503, "upstream_unavailable")
