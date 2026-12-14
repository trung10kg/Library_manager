"""Dat cho (/api/circulation/reservations)."""

from __future__ import annotations

import pytest

BASE = "/api/circulation/reservations"


def make_unavailable(upstreams, book_id: int) -> None:
    for copy in upstreams.catalog.copies.values():
        if copy["book_id"] == book_id and copy["status"] == "AVAILABLE":
            copy["status"] = "ON_LOAN"


async def test_khong_token_401(client):
    assert (await client.post(BASE, json={"book_id": 1})).status_code == 401


async def test_reader_dat_cho_sach_het(client, reader, upstreams):
    make_unavailable(upstreams, 10)
    resp = await client.post(BASE, json={"book_id": 10}, headers=reader)
    assert resp.status_code == 201
    body = resp.json()
    assert body["reader_id"] == 1
    assert body["status"] == "PENDING"
    assert body["queue_position"] == 2  # reader 5 da dat truoc trong seed


async def test_sach_con_tren_ke_409(client, reader):
    resp = await client.post(BASE, json={"book_id": 1}, headers=reader)
    assert resp.status_code == 409
    assert resp.json()["code"] == "book_available"


async def test_dat_trung_409(client, reader5, upstreams):
    make_unavailable(upstreams, 10)
    resp = await client.post(BASE, json={"book_id": 10}, headers=reader5)
    assert resp.json()["code"] == "already_reserved"


async def test_vuot_so_luot_dat_409(client, reader, upstreams):
    for book_id in (1, 2, 3, 4):
        make_unavailable(upstreams, book_id)
    for book_id in (1, 2, 3):  # sinh vien toi da 3
        assert (
            await client.post(BASE, json={"book_id": book_id}, headers=reader)
        ).status_code == 201
    resp = await client.post(BASE, json={"book_id": 4}, headers=reader)
    assert resp.json()["code"] == "reservation_limit_reached"


async def test_the_khong_hop_le_409(client, headers, upstreams):
    from common.security import Role

    make_unavailable(upstreams, 1)
    resp = await client.post(
        BASE, json={"book_id": 1}, headers=headers([Role.READER], user_id=13, reader_id=10)
    )
    assert resp.json()["code"] == "card_invalid"


async def test_reader_khong_dat_ho_nguoi_khac_403(client, reader, upstreams):
    make_unavailable(upstreams, 1)
    resp = await client.post(BASE, json={"book_id": 1, "reader_id": 2}, headers=reader)
    assert resp.status_code == 403


async def test_thu_thu_dat_ho_phai_gui_reader_id(client, staff, upstreams):
    make_unavailable(upstreams, 1)
    assert (await client.post(BASE, json={"book_id": 1}, headers=staff)).status_code == 422
    resp = await client.post(BASE, json={"book_id": 1, "reader_id": 2}, headers=staff)
    assert resp.status_code == 201


async def test_reader_chi_thay_dat_cho_cua_minh(client, reader5, reader):
    items = (await client.get(BASE, headers=reader5)).json()["items"]
    assert {r["reader_id"] for r in items} == {5}
    assert (await client.get(f"{BASE}/1", headers=reader)).status_code == 404


# --- Huy ---------------------------------------------------------------------------


async def test_reader_huy_luot_pending_cua_minh(client, reader5):
    resp = await client.post(f"{BASE}/1/cancel", headers=reader5)
    assert resp.status_code == 200
    assert resp.json()["status"] == "CANCELLED"
    again = await client.post(f"{BASE}/1/cancel", headers=reader5)
    assert again.json()["code"] == "reservation_closed"


async def test_reader_khong_huy_luot_nguoi_khac_404(client, reader):
    assert (await client.post(f"{BASE}/1/cancel", headers=reader)).status_code == 404


async def hold_copy_10_for_reader5(client, staff):
    """Tra ban 10 -> reservation 1 (reader 5) thanh READY, ban 10 RESERVED."""
    resp = await client.post("/api/circulation/returns", json={"copy_id": 10}, headers=staff)
    assert resp.json()["held_for_reservation_id"] == 1


async def test_reader_khong_tu_huy_luot_ready_403(client, staff, reader5):
    await hold_copy_10_for_reader5(client, staff)
    resp = await client.post(f"{BASE}/1/cancel", headers=reader5)
    assert resp.status_code == 403


async def test_thu_thu_huy_ready_khong_ai_cho_thi_tra_ve_ke(client, staff, upstreams):
    await hold_copy_10_for_reader5(client, staff)
    resp = await client.post(f"{BASE}/1/cancel", headers=staff)
    assert resp.json()["status"] == "CANCELLED"
    assert upstreams.catalog.status(10) == "AVAILABLE"


async def test_thu_thu_huy_ready_thi_giao_nguoi_cho_ke_tiep(client, staff, reader, upstreams, db):
    make_unavailable(upstreams, 10)
    queued = (await client.post(BASE, json={"book_id": 10}, headers=reader)).json()
    await hold_copy_10_for_reader5(client, staff)

    await client.post(f"{BASE}/1/cancel", headers=staff)

    row = await db.fetch_one(
        "SELECT status, copy_id FROM reservations WHERE id = :id", {"id": queued["id"]}
    )
    assert row == {"status": "READY", "copy_id": 10}
    assert upstreams.catalog.status(10) == "RESERVED"


# --- Het han giu cho ------------------------------------------------------------------


async def test_quet_het_han(client, staff, upstreams, db):
    await hold_copy_10_for_reader5(client, staff)
    await db.execute("UPDATE reservations SET expires_at = '2020-01-01' WHERE id = 1")

    resp = await client.post(f"{BASE}/expire", headers=staff)
    assert resp.status_code == 200
    # Reservation 1 (giu ban 10) + reservation 2 trong seed (READY qua han, khong giu ban nao).
    assert resp.json() == {"expired": 2, "handed_over": 0, "released": 1}
    assert upstreams.catalog.status(10) == "AVAILABLE"
    assert await db.fetch_value("SELECT status FROM reservations WHERE id = 1") == "EXPIRED"


@pytest.mark.parametrize("role_headers", ["reader"])
async def test_reader_khong_quet_het_han_403(client, request, role_headers):
    headers = request.getfixturevalue(role_headers)
    assert (await client.post(f"{BASE}/expire", headers=headers)).status_code == 403
