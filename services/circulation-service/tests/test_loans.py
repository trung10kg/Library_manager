"""Muon - tra - gia han (/api/circulation/loans, /returns, /loan-items)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

BASE = "/api/circulation"
TODAY = date.today()


async def borrow(client, staff, reader_id: int, copy_ids: list[int]):
    return await client.post(
        f"{BASE}/loans", json={"reader_id": reader_id, "copy_ids": copy_ids}, headers=staff
    )


async def loan_status(db, loan_id: int) -> str:
    return await db.fetch_value("SELECT status FROM loans WHERE id = :id", {"id": loan_id})


# --- Phan quyen -------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("POST", f"{BASE}/loans"),
        ("GET", f"{BASE}/loans"),
        ("POST", f"{BASE}/returns"),
        ("POST", f"{BASE}/loan-items/1/renew"),
    ],
)
async def test_khong_token_401(client, method, url):
    assert (await client.request(method, url, json={})).status_code == 401


@pytest.mark.parametrize(
    ("url", "body"),
    [
        (f"{BASE}/loans", {"reader_id": 1, "copy_ids": [1]}),
        (f"{BASE}/returns", {"copy_id": 11}),
        (f"{BASE}/loan-items/1/renew", None),
    ],
)
async def test_reader_khong_duoc_thao_tac_quay_403(client, reader, url, body):
    resp = await client.post(url, json=body, headers=reader)
    assert resp.status_code == 403


# --- Muon ---------------------------------------------------------------------


async def test_muon_nhieu_cuon(client, staff, upstreams, bus, db):
    resp = await borrow(client, staff, 2, [1, 2])
    assert resp.status_code == 201
    loan = resp.json()
    assert loan["status"] == "OPEN"
    assert loan["reader_id"] == 2
    assert loan["library_card_id"] == 2
    assert loan["staff_id"] == 2
    # Sinh vien: han 14 ngay (chinh sach STUDENT).
    assert {i["due_date"] for i in loan["items"]} == {(TODAY + timedelta(days=14)).isoformat()}
    assert [i["copy_id"] for i in loan["items"]] == [1, 2]

    assert upstreams.catalog.status(1) == "ON_LOAN"
    assert upstreams.catalog.status(2) == "ON_LOAN"
    # Token thu thu duoc forward sang catalog.
    assert upstreams.catalog.users[0].id == 2
    assert bus.of("loan.created")[0]["loan_id"] == loan["id"]
    assert await loan_status(db, loan["id"]) == "OPEN"


async def test_giang_vien_han_30_ngay(client, staff):
    loan = (await borrow(client, staff, 5, [1])).json()
    assert loan["items"][0]["due_date"] == (TODAY + timedelta(days=30)).isoformat()


@pytest.mark.parametrize(("reader_id", "detail"), [(9, "het han"), (10, "bi khoa")])
async def test_the_khong_hop_le_409(client, staff, reader_id, detail):
    resp = await borrow(client, staff, reader_id, [1])
    assert resp.status_code == 409
    assert resp.json()["code"] == "card_invalid"
    assert detail in resp.json()["detail"]


async def test_con_no_phat_409(client, staff, upstreams):
    upstreams.billing.debts[2] = "52000.00"
    resp = await borrow(client, staff, 2, [1])
    assert resp.status_code == 409
    assert resp.json()["code"] == "outstanding_fines"
    assert upstreams.catalog.calls == []  # chua dung toi kho


async def test_vuot_gioi_han_so_cuon_409(client, staff, upstreams):
    # Reader 1 dang muon 1 cuon (ban 11); sinh vien toi da 5.
    resp = await borrow(client, staff, 1, [1, 2, 3, 4, 5])
    assert resp.status_code == 409
    assert resp.json()["code"] == "loan_limit_reached"
    assert upstreams.catalog.calls == []


async def test_ban_khong_san_thi_goi_bu_ban_da_checkout(client, staff, upstreams, db):
    before = await db.fetch_value("SELECT COUNT(*) FROM loans")
    resp = await borrow(client, staff, 2, [1, 6])  # ban 6 dang ON_LOAN
    assert resp.status_code == 409
    assert resp.json()["code"] == "copy_not_available"
    # Ban 1 da checkout -> phai duoc tra ve ke.
    assert upstreams.catalog.calls == [("checkout", 1), ("checkout", 6), ("release", 1)]
    assert upstreams.catalog.status(1) == "AVAILABLE"
    assert await db.fetch_value("SELECT COUNT(*) FROM loans") == before


async def test_ban_doc_khong_ton_tai_404(client, staff):
    resp = await borrow(client, staff, 999, [1])
    assert resp.status_code == 404


async def test_copy_ids_trung_422(client, staff):
    assert (await borrow(client, staff, 2, [1, 1])).status_code == 422


# --- Tra ------------------------------------------------------------------------


async def test_tra_dung_han(client, staff, upstreams, bus, db):
    loan = (await borrow(client, staff, 2, [1])).json()
    resp = await client.post(f"{BASE}/returns", json={"copy_id": 1}, headers=staff)
    assert resp.status_code == 200
    body = resp.json()
    assert body["loan_status"] == "CLOSED"
    assert body["days_late"] == 0
    assert body["overdue_fine"] == "0.00"
    assert body["held_for_reservation_id"] is None
    assert body["item"]["return_condition"] == "GOOD"
    assert upstreams.catalog.status(1) == "AVAILABLE"
    assert await loan_status(db, loan["id"]) == "CLOSED"
    assert bus.of("loan.returned_late") == []


async def test_tra_mot_phan_thi_phieu_partial(client, staff):
    await borrow(client, staff, 2, [1, 2])
    body = (await client.post(f"{BASE}/returns", json={"copy_id": 1}, headers=staff)).json()
    assert body["loan_status"] == "PARTIAL"


async def test_tra_tre_phat_qua_event(client, staff, bus, db):
    # Seed: ban 11, phieu 11 cua reader 1, han 2026-08-20, sinh vien 2000d/ngay.
    resp = await client.post(f"{BASE}/returns", json={"copy_id": 11}, headers=staff)
    body = resp.json()
    days = (TODAY - date(2026, 8, 20)).days
    assert body["days_late"] == days
    assert Decimal(body["overdue_fine"]) == Decimal(days * 2000)
    assert body["loan_status"] == "CLOSED"

    late = bus.of("loan.returned_late")
    assert len(late) == 1
    assert late[0]["reader_id"] == 1
    assert late[0]["loan_item_id"] == body["item"]["id"]
    assert Decimal(late[0]["amount"]) == Decimal(days * 2000)


async def test_bao_mat_sach_phat_bang_gia_ban_sao(client, staff, upstreams, bus):
    await borrow(client, staff, 2, [1])
    resp = await client.post(
        f"{BASE}/returns", json={"copy_id": 1, "condition": "LOST"}, headers=staff
    )
    body = resp.json()
    assert body["lost_fine"] == "100000.00"
    assert upstreams.catalog.status(1) == "LOST"
    assert bus.of("loan.item_lost")[0]["amount"] == "100000.00"


async def test_tra_sach_hong(client, staff, upstreams):
    await borrow(client, staff, 2, [1])
    await client.post(f"{BASE}/returns", json={"copy_id": 1, "condition": "DAMAGED"}, headers=staff)
    assert upstreams.catalog.status(1) == "DAMAGED"


async def test_tra_ban_khong_dang_muon_404(client, staff):
    resp = await client.post(f"{BASE}/returns", json={"copy_id": 1}, headers=staff)
    assert resp.status_code == 404
    assert resp.json()["code"] == "no_open_loan"


async def test_catalog_tu_choi_checkin_thi_rollback(client, staff, upstreams, db):
    upstreams.catalog.copies[11]["status"] = "AVAILABLE"  # kho lech voi phieu
    resp = await client.post(f"{BASE}/returns", json={"copy_id": 11}, headers=staff)
    assert resp.status_code == 409
    returned = await db.fetch_value(
        "SELECT returned_at FROM loan_items WHERE copy_id = 11 AND loan_id = 11"
    )
    assert returned is None


# --- Tra sach co nguoi dat -> giu cho -> nguoi dat muon ----------------------------


async def test_tra_sach_co_nguoi_dat_thi_giu_cho_va_chi_nguoi_do_muon_duoc(
    client, staff, upstreams, db
):
    # Seed: reservation 1 - reader 5 PENDING sach 10. Ban 10 dang muon (phieu 10).
    resp = await client.post(f"{BASE}/returns", json={"copy_id": 10}, headers=staff)
    body = resp.json()
    assert body["held_for_reservation_id"] == 1
    assert upstreams.catalog.status(10) == "RESERVED"
    row = await db.fetch_one("SELECT status, copy_id, expires_at FROM reservations WHERE id = 1")
    assert row["status"] == "READY"
    assert row["copy_id"] == 10
    assert row["expires_at"].date() == TODAY + timedelta(days=3)

    # Nguoi khac khong muon duoc ban dang giu.
    assert (await borrow(client, staff, 2, [10])).json()["code"] == "copy_not_available"

    # Dung nguoi dat thi muon duoc, dat cho -> FULFILLED.
    resp = await borrow(client, staff, 5, [10])
    assert resp.status_code == 201
    assert upstreams.catalog.status(10) == "ON_LOAN"
    assert await db.fetch_value("SELECT status FROM reservations WHERE id = 1") == "FULFILLED"


async def test_tra_sach_hong_khong_giao_cho_nguoi_dat(client, staff, upstreams, db):
    resp = await client.post(
        f"{BASE}/returns", json={"copy_id": 10, "condition": "DAMAGED"}, headers=staff
    )
    assert resp.json()["held_for_reservation_id"] is None
    assert await db.fetch_value("SELECT status FROM reservations WHERE id = 1") == "PENDING"


# --- Gia han ----------------------------------------------------------------------


async def item_of(client, staff, reader_id: int, copy_id: int) -> dict:
    loan = (await borrow(client, staff, reader_id, [copy_id])).json()
    return loan["items"][0]


async def test_gia_han_toi_da_so_lan(client, staff):
    item = await item_of(client, staff, 2, 1)
    url = f"{BASE}/loan-items/{item['id']}/renew"

    first = (await client.post(url, headers=staff)).json()
    assert first["item"]["due_date"] == (TODAY + timedelta(days=21)).isoformat()
    assert first["renewal"]["old_due_date"] == (TODAY + timedelta(days=14)).isoformat()
    assert first["renewals_left"] == 1

    second = (await client.post(url, headers=staff)).json()
    assert second["renewals_left"] == 0

    third = await client.post(url, headers=staff)
    assert third.status_code == 409
    assert third.json()["code"] == "renew_not_allowed"


async def test_khong_gia_han_sach_qua_han(client, staff, db):
    item_id = await db.fetch_value(
        "SELECT id FROM loan_items WHERE copy_id = 11 AND returned_at IS NULL"
    )
    resp = await client.post(f"{BASE}/loan-items/{item_id}/renew", headers=staff)
    assert resp.status_code == 409
    assert "qua han" in resp.json()["detail"]


async def test_khong_gia_han_khi_co_nguoi_dang_cho(client, staff):
    # Sach 10 co reservation PENDING (reader 5). Ban 50 la sach 10.
    item = await item_of(client, staff, 2, 50)
    resp = await client.post(f"{BASE}/loan-items/{item['id']}/renew", headers=staff)
    assert resp.status_code == 409
    assert "dat cho" in resp.json()["detail"]


async def test_gia_han_khong_ton_tai_404(client, staff):
    assert (await client.post(f"{BASE}/loan-items/999999/renew", headers=staff)).status_code == 404


# --- Xem ---------------------------------------------------------------------------


async def test_reader_chi_thay_phieu_cua_minh(client, reader):
    resp = await client.get(f"{BASE}/loans", headers=reader)
    assert resp.status_code == 200
    assert {loan["reader_id"] for loan in resp.json()["items"]} == {1}
    resp = await client.get(f"{BASE}/loans", params={"reader_id": 2}, headers=reader)
    assert resp.status_code == 403


async def test_reader_xem_phieu_nguoi_khac_404(client, reader):
    assert (await client.get(f"{BASE}/loans/2", headers=reader)).status_code == 404
    assert (await client.get(f"{BASE}/loans/11", headers=reader)).status_code == 200


async def test_loc_phieu_qua_han(client, staff):
    resp = await client.get(
        f"{BASE}/loans", params={"overdue_only": True, "size": 100}, headers=staff
    )
    loans = resp.json()["items"]
    assert loans
    assert all(any(i["is_overdue"] for i in loan["items"]) for loan in loans)
    overdue_item = next(i for i in loans[0]["items"] if i["is_overdue"])
    assert overdue_item["days_overdue"] > 0
