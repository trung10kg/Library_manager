"""/api/catalog/copies - ban sao vat ly va hop dong voi circulation."""

from __future__ import annotations

import asyncio

import pytest

URL = "/api/catalog/copies"

# Seed: ban sao 1 AVAILABLE (sach 1), 6 ON_LOAN (sach 6), 22 DAMAGED (sach 22).
AVAILABLE_ID, ON_LOAN_ID, DAMAGED_ID = 1, 6, 22


async def status_of(db, copy_id: int) -> str:
    return await db.fetch_value("SELECT status FROM book_copies WHERE id = :id", {"id": copy_id})


# --- Phan quyen -------------------------------------------------------------


@pytest.mark.parametrize(
    "url", [URL, f"{URL}/1", f"{URL}/1/checkout", f"{URL}/1/status", "/api/catalog/books/1/copies"]
)
async def test_reader_403(client, reader, url):
    method = "POST" if url.endswith(("checkout", "status")) else "GET"
    resp = await client.request(method, url, json={"status": "LOST"}, headers=reader)
    assert resp.status_code == 403


async def test_khong_token_401(client):
    assert (await client.post(f"{URL}/1/checkout")).status_code == 401


# --- Nhap kho / tim / sua ----------------------------------------------------


async def test_nhap_ban_sao_moi(client, staff):
    resp = await client.post(
        "/api/catalog/books/1/copies",
        json={"barcode": "BC-NEW-1", "shelf_id": 2, "price": "120000"},
        headers=staff,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "AVAILABLE"
    assert body["shelf_code"] == "A2"
    assert body["book_title"] == "Số Đỏ"
    assert body["price"] == "120000.00"


@pytest.mark.parametrize(
    ("book_id", "body", "status", "code"),
    [
        (1, {"barcode": "BC00001"}, 409, "barcode_taken"),
        (99999, {"barcode": "BC-X"}, 404, "book_not_found"),
        (1, {"barcode": "BC-Y", "shelf_id": 999}, 404, "shelf_not_found"),
    ],
)
async def test_nhap_ban_sao_loi(client, staff, book_id, body, status, code):
    resp = await client.post(f"/api/catalog/books/{book_id}/copies", json=body, headers=staff)
    assert resp.status_code == status
    assert resp.json()["code"] == code


async def test_quet_ma_vach(client, staff):
    resp = await client.get(URL, params={"barcode": "BC00006"}, headers=staff)
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == ON_LOAN_ID
    assert items[0]["status"] == "ON_LOAN"


async def test_ban_sao_cua_dau_sach(client, staff):
    resp = await client.get("/api/catalog/books/6/copies", headers=staff)
    assert [c["id"] for c in resp.json()["items"]] == [6, 46, 86]
    resp = await client.get("/api/catalog/books/99999/copies", headers=staff)
    assert resp.status_code == 404


async def test_doi_ke(client, staff):
    resp = await client.patch(f"{URL}/{AVAILABLE_ID}", json={"shelf_id": 10}, headers=staff)
    assert resp.status_code == 200
    assert resp.json()["shelf_code"] == "E2"


# --- Doi trang thai thu cong -------------------------------------------------


async def test_bao_hong_roi_sua_xong(client, staff, db):
    resp = await client.post(
        f"{URL}/{AVAILABLE_ID}/status",
        json={"status": "DAMAGED", "note": "Rach bia"},
        headers=staff,
    )
    assert resp.status_code == 200
    assert resp.json()["condition_note"] == "Rach bia"
    resp = await client.post(
        f"{URL}/{AVAILABLE_ID}/status", json={"status": "AVAILABLE"}, headers=staff
    )
    assert resp.json()["status"] == "AVAILABLE"


async def test_khong_doi_tay_ban_dang_muon_409(client, staff):
    resp = await client.post(f"{URL}/{ON_LOAN_ID}/status", json={"status": "LOST"}, headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "copy_in_circulation"


async def test_chuyen_trang_thai_khong_hop_le_409(client, staff):
    # Da thanh ly thi khong quay lai duoc.
    await client.post(f"{URL}/{AVAILABLE_ID}/status", json={"status": "WITHDRAWN"}, headers=staff)
    resp = await client.post(
        f"{URL}/{AVAILABLE_ID}/status", json={"status": "AVAILABLE"}, headers=staff
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "invalid_status_transition"


async def test_khong_dat_tay_on_loan_422(client, staff):
    resp = await client.post(
        f"{URL}/{AVAILABLE_ID}/status", json={"status": "ON_LOAN"}, headers=staff
    )
    assert resp.status_code == 422


# --- Hop dong voi circulation -------------------------------------------------


async def test_checkout_roi_checkin(client, staff, db):
    resp = await client.post(f"{URL}/{AVAILABLE_ID}/checkout", headers=staff)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ON_LOAN"

    resp = await client.post(
        f"{URL}/{AVAILABLE_ID}/checkin", json={"condition": "DAMAGED"}, headers=staff
    )
    assert resp.json()["status"] == "DAMAGED"
    assert await status_of(db, AVAILABLE_ID) == "DAMAGED"


async def test_checkout_ban_khong_san_409(client, staff):
    resp = await client.post(f"{URL}/{ON_LOAN_ID}/checkout", headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "copy_not_available"


async def test_checkout_khong_ton_tai_404(client, staff):
    assert (await client.post(f"{URL}/99999/checkout", headers=staff)).status_code == 404


async def test_checkin_giu_cho_roi_cho_muon_ban_dang_giu(client, staff):
    resp = await client.post(f"{URL}/{ON_LOAN_ID}/checkin", json={"hold": True}, headers=staff)
    assert resp.json()["status"] == "RESERVED"

    # Khong co allow_reserved: ban dang giu cho khong cho nguoi khac muon.
    resp = await client.post(f"{URL}/{ON_LOAN_ID}/checkout", headers=staff)
    assert resp.status_code == 409
    resp = await client.post(
        f"{URL}/{ON_LOAN_ID}/checkout", json={"allow_reserved": True}, headers=staff
    )
    assert resp.json()["status"] == "ON_LOAN"


async def test_checkin_giu_cho_ban_hong_422(client, staff):
    resp = await client.post(
        f"{URL}/{ON_LOAN_ID}/checkin", json={"condition": "DAMAGED", "hold": True}, headers=staff
    )
    assert resp.status_code == 422


async def test_checkin_ban_khong_dang_muon_409(client, staff):
    resp = await client.post(f"{URL}/{AVAILABLE_ID}/checkin", headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "copy_not_on_loan"


async def test_hold_va_release(client, staff):
    assert (await client.post(f"{URL}/{AVAILABLE_ID}/hold", headers=staff)).json()[
        "status"
    ] == "RESERVED"
    assert (await client.post(f"{URL}/{AVAILABLE_ID}/release", headers=staff)).json()[
        "status"
    ] == "AVAILABLE"
    resp = await client.post(f"{URL}/{AVAILABLE_ID}/release", headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "copy_not_in_circulation"


async def test_race_hai_thu_thu_cung_cho_muon_mot_cuon(real_env, staff):
    """Dung mot request thanh cong, request kia 409 - nho UPDATE co dieu kien."""
    copy_id = await real_env.create_copy(book_id=1, barcode="BC-RACE-1")

    results = await asyncio.gather(
        *(real_env.client.post(f"{URL}/{copy_id}/checkout", headers=staff) for _ in range(5))
    )

    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409, 409, 409, 409]
