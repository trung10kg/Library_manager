"""Tac gia, nha xuat ban, danh muc, ke."""

from __future__ import annotations

import pytest

BASE = "/api/catalog"


# --- Phan quyen -------------------------------------------------------------


@pytest.mark.parametrize("path", ["authors", "publishers", "categories", "shelves"])
async def test_reader_khong_duoc_them_403(client, reader, path):
    resp = await client.post(f"{BASE}/{path}", json={"name": "x", "code": "x"}, headers=reader)
    assert resp.status_code == 403


async def test_reader_khong_xem_ke_403(client, reader):
    assert (await client.get(f"{BASE}/shelves", headers=reader)).status_code == 403


@pytest.mark.parametrize("path", ["authors", "publishers", "categories", "shelves"])
async def test_khong_token_401(client, path):
    assert (await client.get(f"{BASE}/{path}")).status_code == 401


# --- Tac gia -------------------------------------------------------------------


async def test_tac_gia_crud(client, staff):
    resp = await client.post(
        f"{BASE}/authors", json={"full_name": "Xuân Diệu", "birth_year": 1916}, headers=staff
    )
    assert resp.status_code == 201
    author = resp.json()
    assert author["book_count"] == 0

    resp = await client.patch(
        f"{BASE}/authors/{author['id']}", json={"death_year": 1985}, headers=staff
    )
    assert resp.json()["death_year"] == 1985

    assert (await client.delete(f"{BASE}/authors/{author['id']}", headers=staff)).status_code == 204
    assert (await client.get(f"{BASE}/authors/{author['id']}", headers=staff)).status_code == 404


async def test_tac_gia_nam_mat_truoc_nam_sinh_sau_khi_ghep_422(client, staff):
    author = (
        await client.post(
            f"{BASE}/authors", json={"full_name": "A", "birth_year": 1950}, headers=staff
        )
    ).json()
    resp = await client.patch(
        f"{BASE}/authors/{author['id']}", json={"death_year": 1900}, headers=staff
    )
    assert resp.status_code == 422


async def test_khong_xoa_tac_gia_con_sach_409(client, staff):
    resp = await client.delete(f"{BASE}/authors/1", headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "author_has_books"


async def test_tim_tac_gia(client, reader):
    resp = await client.get(f"{BASE}/authors", params={"q": "Nguyễn"}, headers=reader)
    names = {a["full_name"] for a in resp.json()["items"]}
    assert {"Nguyễn Du", "Nguyễn Nhật Ánh", "Nguyễn Huy Thiệp"} <= names


# --- Nha xuat ban --------------------------------------------------------------


async def test_nxb_trung_ten_409(client, staff):
    resp = await client.post(f"{BASE}/publishers", json={"name": "NXB Trẻ"}, headers=staff)
    assert resp.status_code == 409
    assert resp.json()["code"] == "publisher_name_taken"


async def test_khong_xoa_nxb_con_sach_409(client, staff):
    resp = await client.delete(f"{BASE}/publishers/1", headers=staff)
    assert resp.json()["code"] == "publisher_has_books"


async def test_nxb_them_sua_xoa(client, staff):
    pub = (await client.post(f"{BASE}/publishers", json={"name": "NXB Test"}, headers=staff)).json()
    resp = await client.patch(
        f"{BASE}/publishers/{pub['id']}", json={"website": "https://x.vn"}, headers=staff
    )
    assert resp.json()["website"] == "https://x.vn"
    assert (await client.delete(f"{BASE}/publishers/{pub['id']}", headers=staff)).status_code == 204


# --- Danh muc ------------------------------------------------------------------


async def test_cay_danh_muc(client, reader):
    resp = await client.get(f"{BASE}/categories", headers=reader)
    roots = resp.json()
    assert [c["code"] for c in roots] == ["KHCN", "KNKT", "VANHOC"]
    khcn = roots[0]
    cntt = next(c for c in khcn["children"] if c["code"] == "CNTT")
    assert [c["code"] for c in cntt["children"]] == ["LAPTRINH"]


async def test_them_danh_muc_tu_tinh_level(client, staff):
    resp = await client.post(
        f"{BASE}/categories", json={"name": "Web", "code": "WEB", "parent_id": 6}, headers=staff
    )
    assert resp.status_code == 201
    assert resp.json()["level"] == 3


async def test_danh_muc_qua_3_cap_422(client, staff):
    resp = await client.post(
        f"{BASE}/categories", json={"name": "Qua sau", "parent_id": 13}, headers=staff
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "category_too_deep"


async def test_xoa_danh_muc(client, staff):
    resp = await client.delete(f"{BASE}/categories/1", headers=staff)
    assert resp.json()["code"] == "category_has_children"
    resp = await client.delete(f"{BASE}/categories/13", headers=staff)
    assert resp.json()["code"] == "category_has_books"
    new = (await client.post(f"{BASE}/categories", json={"name": "Tam"}, headers=staff)).json()
    assert (await client.delete(f"{BASE}/categories/{new['id']}", headers=staff)).status_code == 204


async def test_trung_ma_danh_muc_409(client, staff):
    resp = await client.post(
        f"{BASE}/categories", json={"name": "X", "code": "CNTT"}, headers=staff
    )
    assert resp.json()["code"] == "category_code_taken"


# --- Ke ------------------------------------------------------------------------


async def test_ke(client, staff):
    shelves = (await client.get(f"{BASE}/shelves", headers=staff)).json()
    assert len(shelves) == 10
    assert shelves[0]["copy_count"] == 10

    resp = await client.post(f"{BASE}/shelves", json={"code": "A1"}, headers=staff)
    assert resp.json()["code"] == "shelf_code_taken"

    resp = await client.delete(f"{BASE}/shelves/1", headers=staff)
    assert resp.json()["code"] == "shelf_not_empty"

    new = (await client.post(f"{BASE}/shelves", json={"code": "Z9"}, headers=staff)).json()
    assert (await client.delete(f"{BASE}/shelves/{new['id']}", headers=staff)).status_code == 204
