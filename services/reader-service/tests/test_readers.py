"""/api/readers - ho so ban doc, tu cach muon, the PDF."""

from __future__ import annotations

import pytest

URL = "/api/readers"

# Seed: reader 1 (docgia01, user 4) the ACTIVE; reader 9 the EXPIRED; reader 10
# the LOCKED; reader 2 the ACTIVE.


def reader_body(**overrides) -> dict:
    data = {
        "full_name": "Trần Văn Test",
        "date_of_birth": "2004-01-02",
        "gender": "MALE",
        "id_number": "079204000001",
        "phone": "0987654321",
        "email": "test@example.com",
        "reader_type": "STUDENT",
    }
    data.update(overrides)
    return data


# --- Phan quyen -------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", URL),
        ("GET", f"{URL}/me"),
        ("GET", f"{URL}/1"),
        ("POST", URL),
        ("GET", f"{URL}/1/eligibility"),
        ("GET", f"{URL}/1/card.pdf"),
    ],
)
async def test_khong_token_401(client, method, url):
    resp = await client.request(method, url, json={})
    assert resp.status_code == 401


@pytest.mark.parametrize(
    ("method", "url"),
    [("GET", URL), ("POST", URL), ("PATCH", f"{URL}/1"), ("POST", f"{URL}/1/cards")],
)
async def test_reader_khong_duoc_quan_tri_403(client, reader, method, url):
    resp = await client.request(method, url, json=reader_body(), headers=reader)
    assert resp.status_code == 403


@pytest.mark.parametrize(
    "url",
    [f"{URL}/2", f"{URL}/2/eligibility", f"{URL}/2/card.pdf", f"{URL}/2/cards"],
)
async def test_reader_khong_xem_ho_so_nguoi_khac_403(client, reader, url):
    resp = await client.get(url, headers=reader)
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden"


# --- Xem --------------------------------------------------------------------


async def test_reader_xem_ho_so_cua_minh(client, reader):
    resp = await client.get(f"{URL}/me", headers=reader)
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == 1
    assert body["full_name"] == "Nguyễn Văn An"
    assert body["active_card"]["card_number"] == "TC-0001"
    assert body["active_card"]["is_valid"] is True
    assert (await client.get(f"{URL}/1", headers=reader)).status_code == 200


async def test_me_tai_khoan_chua_gan_ho_so_404(client, headers):
    from common.security import Role

    resp = await client.get(f"{URL}/me", headers=headers([Role.READER], user_id=99))
    assert resp.status_code == 404


async def test_thu_thu_tim_theo_so_the(client, staff):
    resp = await client.get(URL, params={"q": "TC-0009"}, headers=staff)
    items = resp.json()["items"]
    assert [r["id"] for r in items] == [9]
    assert items[0]["active_card"] is None  # the cua reader 9 da EXPIRED


async def test_loc_ban_doc_khong_co_the_hop_le(client, staff):
    resp = await client.get(URL, params={"has_valid_card": False}, headers=staff)
    assert {r["id"] for r in resp.json()["items"]} == {9, 10}


async def test_loc_theo_loai(client, staff):
    resp = await client.get(URL, params={"reader_type": "TEACHER"}, headers=staff)
    assert {r["id"] for r in resp.json()["items"]} == {5, 6}


# --- Them / sua --------------------------------------------------------------


async def test_lap_ho_so(client, staff):
    resp = await client.post(URL, json=reader_body(), headers=staff)
    assert resp.status_code == 201
    body = resp.json()
    assert body["full_name"] == "Trần Văn Test"
    assert body["cards"] == []
    assert body["active_card"] is None


@pytest.mark.parametrize(
    ("override", "status", "code"),
    [
        ({"id_number": "001099012345"}, 409, "id_number_taken"),
        ({"user_id": 4}, 409, "user_already_linked"),
        ({"user_id": 99999}, 404, "user_not_found"),
    ],
)
async def test_lap_ho_so_loi_rang_buoc(client, staff, override, status, code):
    resp = await client.post(URL, json=reader_body(**override), headers=staff)
    assert resp.status_code == status
    assert resp.json()["code"] == code


@pytest.mark.parametrize(
    "override",
    [
        {"date_of_birth": "2999-01-01"},
        {"phone": "abc"},
        {"email": "khong-phai-email"},
        {"reader_type": "VIP"},
        {"full_name": ""},
    ],
)
async def test_du_lieu_sai_422(client, staff, override):
    resp = await client.post(URL, json=reader_body(**override), headers=staff)
    assert resp.status_code == 422


async def test_sua_ho_so_va_go_tai_khoan(client, staff):
    resp = await client.patch(
        f"{URL}/1", json={"address": "1 Lê Lợi", "user_id": None}, headers=staff
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["address"] == "1 Lê Lợi"
    assert body["user_id"] is None
    assert body["full_name"] == "Nguyễn Văn An"


async def test_sua_full_name_null_422(client, staff):
    resp = await client.patch(f"{URL}/1", json={"full_name": None}, headers=staff)
    assert resp.status_code == 422


async def test_sua_khong_ton_tai_404(client, staff):
    resp = await client.patch(f"{URL}/99999", json={"address": "x"}, headers=staff)
    assert resp.status_code == 404


# --- Tu cach muon (circulation goi) -----------------------------------------------


@pytest.mark.parametrize(
    ("reader_id", "eligible", "reason"),
    [(1, True, None), (9, False, "card_expired"), (10, False, "card_locked")],
)
async def test_eligibility(client, staff, reader_id, eligible, reason):
    resp = await client.get(f"{URL}/{reader_id}/eligibility", headers=staff)
    assert resp.status_code == 200
    body = resp.json()
    assert body["eligible"] is eligible
    assert body["reason"] == reason


async def test_eligibility_tra_reader_type_de_tra_chinh_sach(client, staff):
    body = (await client.get(f"{URL}/5/eligibility", headers=staff)).json()
    assert body["reader_type"] == "TEACHER"
    assert body["card_number"] == "TC-0005"


async def test_eligibility_chua_co_the(client, staff):
    reader_id = (await client.post(URL, json=reader_body(), headers=staff)).json()["id"]
    body = (await client.get(f"{URL}/{reader_id}/eligibility", headers=staff)).json()
    assert body == {**body, "eligible": False, "reason": "no_card", "card_id": None}


async def test_eligibility_the_active_nhung_qua_han(client, staff, db):
    await db.execute(
        "UPDATE library_cards SET issue_date = '2019-01-01', expiry_date = '2020-01-01' "
        "WHERE id = 2"
    )
    body = (await client.get(f"{URL}/2/eligibility", headers=staff)).json()
    assert body["eligible"] is False
    assert body["reason"] == "card_expired"


async def test_eligibility_ban_doc_khong_ton_tai_404(client, staff):
    assert (await client.get(f"{URL}/99999/eligibility", headers=staff)).status_code == 404


# --- The PDF -------------------------------------------------------------------


async def test_reader_tai_the_pdf_cua_minh(client, reader):
    resp = await client.get(f"{URL}/1/card.pdf", headers=reader)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert "TC-0001" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"%PDF")


async def test_the_pdf_cua_the_het_han_van_in_duoc(client, staff):
    resp = await client.get(f"{URL}/9/card.pdf", headers=staff)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF")


async def test_the_pdf_chua_co_the_404(client, staff):
    reader_id = (await client.post(URL, json=reader_body(), headers=staff)).json()["id"]
    resp = await client.get(f"{URL}/{reader_id}/card.pdf", headers=staff)
    assert resp.status_code == 404
    assert resp.json()["code"] == "no_card"
