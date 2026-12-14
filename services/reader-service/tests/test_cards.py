"""/api/readers/.../cards - cap, gia han, khoa / mo khoa / bao mat the."""

from __future__ import annotations

import asyncio
from datetime import date, timedelta

import pytest

URL = "/api/readers"


async def new_reader(client, staff, name: str = "Bạn Đọc Mới") -> int:
    resp = await client.post(URL, json={"full_name": name}, headers=staff)
    return resp.json()["id"]


async def test_reader_khong_duoc_cap_hay_khoa_the_403(client, reader):
    assert (await client.post(f"{URL}/1/cards", headers=reader)).status_code == 403
    resp = await client.post(f"{URL}/cards/1/status", json={"status": "LOCKED"}, headers=reader)
    assert resp.status_code == 403


async def test_cap_the_tu_sinh_so_va_han_mac_dinh(client, staff):
    reader_id = await new_reader(client, staff)
    resp = await client.post(f"{URL}/{reader_id}/cards", headers=staff)
    assert resp.status_code == 201
    card = resp.json()
    assert card["card_number"] == f"TC-{card['id']:04d}"
    assert card["status"] == "ACTIVE"
    assert card["is_valid"] is True
    assert date.fromisoformat(card["expiry_date"]) > date.today() + timedelta(days=1000)

    body = (await client.get(f"{URL}/{reader_id}/eligibility", headers=staff)).json()
    assert body["eligible"] is True


async def test_da_co_the_active_409(client, staff):
    resp = await client.post(f"{URL}/1/cards", json={"card_number": "TC-X1"}, headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "active_card_exists"


async def test_trung_so_the_409(client, staff):
    reader_id = await new_reader(client, staff)
    resp = await client.post(
        f"{URL}/{reader_id}/cards", json={"card_number": "TC-0001"}, headers=staff
    )
    assert resp.json()["code"] == "card_number_taken"


async def test_cap_the_ngay_het_han_qua_khu_422(client, staff):
    reader_id = await new_reader(client, staff)
    resp = await client.post(
        f"{URL}/{reader_id}/cards", json={"expiry_date": "2020-01-01"}, headers=staff
    )
    assert resp.status_code == 422


async def test_cap_the_ban_doc_khong_ton_tai_404(client, staff):
    assert (await client.post(f"{URL}/99999/cards", headers=staff)).status_code == 404


async def test_the_active_qua_han_khong_chan_cap_the_moi(client, staff, db):
    await db.execute(
        "UPDATE library_cards SET issue_date = '2019-01-01', expiry_date = '2020-01-01' "
        "WHERE id = 2"
    )
    resp = await client.post(f"{URL}/2/cards", headers=staff)
    assert resp.status_code == 201
    cards = (await client.get(f"{URL}/2/cards", headers=staff)).json()
    assert [c["status"] for c in cards] == ["ACTIVE", "EXPIRED"]


async def test_gia_han_the_het_han(client, staff):
    resp = await client.post(
        f"{URL}/cards/9/renew", json={"expiry_date": "2030-12-31"}, headers=staff
    )
    assert resp.status_code == 200
    card = resp.json()
    assert card["status"] == "ACTIVE"
    assert card["expiry_date"] == "2030-12-31"
    assert card["is_valid"] is True


async def test_gia_han_the_bi_khoa_409(client, staff):
    resp = await client.post(f"{URL}/cards/10/renew", headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "card_not_renewable"


async def test_khoa_mo_khoa_bao_mat(client, staff):
    resp = await client.post(
        f"{URL}/cards/1/status",
        json={"status": "LOCKED", "notes": "Vi pham noi quy"},
        headers=staff,
    )
    assert resp.json()["status"] == "LOCKED"
    assert resp.json()["notes"] == "Vi pham noi quy"
    body = (await client.get(f"{URL}/1/eligibility", headers=staff)).json()
    assert body["reason"] == "card_locked"

    resp = await client.post(f"{URL}/cards/1/status", json={"status": "ACTIVE"}, headers=staff)
    assert resp.json()["status"] == "ACTIVE"

    resp = await client.post(f"{URL}/cards/1/status", json={"status": "LOST"}, headers=staff)
    assert resp.json()["status"] == "LOST"
    body = (await client.get(f"{URL}/1/eligibility", headers=staff)).json()
    assert body["reason"] == "card_lost"


async def test_the_bao_mat_khong_mo_lai_duoc_409(client, staff):
    await client.post(f"{URL}/cards/1/status", json={"status": "LOST"}, headers=staff)
    resp = await client.post(f"{URL}/cards/1/status", json={"status": "ACTIVE"}, headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "invalid_card_transition"


async def test_khong_dat_tay_expired_422(client, staff):
    resp = await client.post(f"{URL}/cards/1/status", json={"status": "EXPIRED"}, headers=staff)
    assert resp.status_code == 422


async def test_the_khong_ton_tai_404(client, staff):
    resp = await client.post(f"{URL}/cards/99999/status", json={"status": "LOCKED"}, headers=staff)
    assert resp.status_code == 404


@pytest.mark.parametrize("n", [4])
async def test_race_cap_the_dong_thoi(real_env, staff, n):
    """Nhieu thu thu bam cap the cung luc: dung mot the ACTIVE, con lai 409."""
    reader_id = await real_env.create_reader("Race Reader")

    results = await asyncio.gather(
        *(real_env.client.post(f"{URL}/{reader_id}/cards", headers=staff) for _ in range(n))
    )

    assert sorted(r.status_code for r in results) == [201] + [409] * (n - 1)
    assert {r.json()["code"] for r in results if r.status_code == 409} == {"active_card_exists"}
