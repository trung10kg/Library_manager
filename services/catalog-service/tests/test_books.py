"""/api/catalog/books - tra cuu, them, sua, xoa dau sach."""

from __future__ import annotations

import pytest

URL = "/api/catalog/books"


def book_body(**overrides) -> dict:
    data = {
        "title": "Sach Test",
        "isbn13": "9780000000001",
        "category_id": 13,
        "publisher_id": 8,
        "publish_year": 2020,
        "authors": [{"author_id": 12}, {"author_id": 11, "role": "TRANSLATOR"}],
    }
    data.update(overrides)
    return data


# --- Phan quyen -------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", URL),
        ("GET", f"{URL}/1"),
        ("POST", URL),
        ("PATCH", f"{URL}/1"),
        ("DELETE", f"{URL}/1"),
    ],
)
async def test_khong_token_401(client, method, url):
    resp = await client.request(method, url, json={})
    assert resp.status_code == 401
    assert resp.json()["code"] == "not_authenticated"


@pytest.mark.parametrize(
    ("method", "url"),
    [("POST", URL), ("PATCH", f"{URL}/1"), ("DELETE", f"{URL}/1"), ("GET", f"{URL}/1/copies")],
)
async def test_reader_khong_duoc_ghi_hay_xem_ban_sao_403(client, reader, method, url):
    resp = await client.request(method, url, json=book_body(), headers=reader)
    assert resp.status_code == 403


# --- Tra cuu ----------------------------------------------------------------


async def test_reader_tra_cuu_theo_ten(client, reader):
    resp = await client.get(URL, params={"q": "clean"}, headers=reader)
    assert resp.status_code == 200
    body = resp.json()
    assert {b["title"] for b in body["items"]} == {
        "Clean Code",
        "Clean Architecture",
        "The Clean Coder",
    }
    assert body["items"][0]["authors"][0]["full_name"] == "Robert C. Martin"


async def test_tra_cuu_theo_ten_tac_gia(client, reader):
    resp = await client.get(URL, params={"q": "Nam Cao"}, headers=reader)
    assert {b["id"] for b in resp.json()["items"]} == {3, 4, 39}


async def test_loc_danh_muc_gom_ca_danh_muc_con(client, reader):
    # 2 = Khoa hoc - Cong nghe: con CNTT(6), KHTN(7), chau Lap trinh(13).
    resp = await client.get(URL, params={"category_id": 2, "size": 100}, headers=reader)
    ids = {b["id"] for b in resp.json()["items"]}
    assert {22, 31, 36} <= ids  # lap trinh, CNTT, KHTN
    assert 1 not in ids  # van hoc


async def test_ky_tu_dac_biet_trong_q_khong_phai_wildcard(client, reader):
    resp = await client.get(URL, params={"q": "%"}, headers=reader)
    assert resp.json()["total"] == 0


async def test_chi_tiet_dem_ban_sao_theo_trang_thai(client, reader):
    # Sach 6: ban sao 6, 46, 86 - ban 6 dang ON_LOAN trong seed.
    resp = await client.get(f"{URL}/6", headers=reader)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_copies"] == 3
    assert body["available_copies"] == 2
    assert body["copies_by_status"]["ON_LOAN"] == 1
    assert body["copies_by_status"]["LOST"] == 0


async def test_chi_tiet_khong_ton_tai_404(client, reader):
    resp = await client.get(f"{URL}/99999", headers=reader)
    assert resp.status_code == 404


async def test_available_only(client, reader, db):
    await db.execute("UPDATE book_copies SET status = 'LOST' WHERE book_id = 40")
    resp = await client.get(URL, params={"available_only": True, "size": 100}, headers=reader)
    assert 40 not in {b["id"] for b in resp.json()["items"]}


# --- Them / sua / xoa --------------------------------------------------------


async def test_them_sach_kem_tac_gia(client, staff):
    resp = await client.post(URL, json=book_body(), headers=staff)
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "Sach Test"
    assert body["category_name"] == "Lập trình"
    assert [(a["id"], a["role"], a["author_order"]) for a in body["authors"]] == [
        (12, "AUTHOR", 1),
        (11, "TRANSLATOR", 2),
    ]
    assert body["total_copies"] == 0


async def test_trung_isbn_409(client, staff):
    resp = await client.post(URL, json=book_body(isbn13="9786040000001"), headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "isbn_taken"


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"category_id": 9999}, "category_not_found"),
        ({"publisher_id": 9999}, "publisher_not_found"),
        ({"authors": [{"author_id": 9999}]}, "author_not_found"),
    ],
)
async def test_khoa_ngoai_sai_404(client, staff, override, code):
    resp = await client.post(URL, json=book_body(**override), headers=staff)
    assert resp.status_code == 404
    assert resp.json()["code"] == code


@pytest.mark.parametrize(
    "override",
    [
        {"publish_year": 3000},
        {"isbn13": "abc"},
        {"title": ""},
        {"authors": [{"author_id": 1}, {"author_id": 1}]},
    ],
)
async def test_du_lieu_sai_422(client, staff, override):
    resp = await client.post(URL, json=book_body(**override), headers=staff)
    assert resp.status_code == 422


async def test_sua_mot_phan_va_thay_tac_gia(client, staff):
    resp = await client.patch(
        f"{URL}/1", json={"subtitle": "Ban moi", "authors": [{"author_id": 2}]}, headers=staff
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["subtitle"] == "Ban moi"
    assert body["title"] == "Số Đỏ"  # khong gui -> giu nguyen
    assert [a["id"] for a in body["authors"]] == [2]


async def test_sua_title_thanh_null_422(client, staff):
    resp = await client.patch(f"{URL}/1", json={"title": None}, headers=staff)
    assert resp.status_code == 422


async def test_sua_khong_ton_tai_404(client, staff):
    resp = await client.patch(f"{URL}/99999", json={"subtitle": "x"}, headers=staff)
    assert resp.status_code == 404


async def test_xoa_sach_moi_tao(client, staff):
    book_id = (await client.post(URL, json=book_body(), headers=staff)).json()["id"]
    assert (await client.delete(f"{URL}/{book_id}", headers=staff)).status_code == 204
    assert (await client.get(f"{URL}/{book_id}", headers=staff)).status_code == 404


async def test_xoa_sach_con_ban_sao_409(client, staff):
    resp = await client.delete(f"{URL}/1", headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "book_has_copies"
