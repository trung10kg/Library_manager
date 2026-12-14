"""/api/auth/users - ADMIN quan tri tai khoan, kem audit log."""

from __future__ import annotations

import json

import pytest
from tests.conftest import PASSWORD, login

URL = "/api/auth/users"


async def staff_headers(client) -> dict[str, str]:
    token = (await login(client, "thuthu01")).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def audit_rows(db, record_id: int) -> list[tuple]:
    rows = await db.fetch_all(
        "SELECT action, old_data, new_data FROM audit_logs "
        "WHERE table_name = 'users' AND record_id = :id ORDER BY id",
        {"id": record_id},
    )
    return [(r["action"], r["old_data"], r["new_data"]) for r in rows]


@pytest.mark.parametrize(("method", "url"), [("GET", URL), ("POST", URL), ("PATCH", f"{URL}/4")])
async def test_thu_thu_khong_quan_tri_tai_khoan_403(client, method, url):
    resp = await client.request(method, url, json={}, headers=await staff_headers(client))
    assert resp.status_code == 403


async def test_khong_token_401(client):
    assert (await client.get(URL)).status_code == 401


async def test_danh_sach_loc_theo_role(client, admin_headers):
    body = (await client.get(URL, params={"role": "LIBRARIAN"}, headers=admin_headers)).json()
    assert {u["username"] for u in body["items"]} == {"thuthu01", "thuthu02"}


async def test_admin_tao_thu_thu_va_ghi_audit(client, admin_headers, db):
    resp = await client.post(
        URL,
        json={
            "username": "thuthu03",
            "password": PASSWORD,
            "full_name": "Thu Thu Ba",
            "roles": ["LIBRARIAN"],
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201
    user = resp.json()
    assert user["roles"] == ["LIBRARIAN"]

    rows = await audit_rows(db, user["id"])
    assert len(rows) == 1
    action, old, new = rows[0]
    assert action == "USER_CREATE"
    assert old is None  # SQL NULL, khong phai chuoi 'null'
    new = json.loads(new) if isinstance(new, str) else new
    assert new["username"] == "thuthu03"
    assert "password_hash" not in new


async def test_khoa_tai_khoan_doi_role_thu_hoi_phien(client, admin_headers, db):
    pair = (await login(client, "docgia02")).json()
    resp = await client.patch(
        f"{URL}/5",
        json={"is_active": False, "roles": ["READER", "LIBRARIAN"], "phone": "0901234567"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_active"] is False
    assert body["roles"] == ["LIBRARIAN", "READER"]
    assert body["phone"] == "0901234567"

    # Khoa -> moi refresh token cua user bi thu hoi ngay.
    refresh = await client.post("/api/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refresh.status_code == 401

    rows = await audit_rows(db, 5)
    action, old, new = rows[-1]
    assert action == "USER_UPDATE"
    old = json.loads(old) if isinstance(old, str) else old
    assert old["is_active"] is True
    assert old["roles"] == ["READER"]


async def test_bo_role_va_patch_khong_doi_gi_thi_khong_audit(client, admin_headers, db):
    await client.patch(f"{URL}/5", json={"roles": ["READER", "LIBRARIAN"]}, headers=admin_headers)
    resp = await client.patch(f"{URL}/5", json={"roles": ["READER"]}, headers=admin_headers)
    assert resp.json()["roles"] == ["READER"]
    before = len(await audit_rows(db, 5))
    await client.patch(f"{URL}/5", json={"roles": ["READER"]}, headers=admin_headers)
    assert len(await audit_rows(db, 5)) == before


async def test_admin_khong_tu_khoa_minh_409(client, admin_headers):
    resp = await client.patch(f"{URL}/1", json={"is_active": False}, headers=admin_headers)
    assert resp.status_code == 409
    assert resp.json()["code"] == "cannot_modify_self"
    resp = await client.patch(f"{URL}/1", json={"roles": ["LIBRARIAN"]}, headers=admin_headers)
    assert resp.status_code == 409


async def test_trung_email_409(client, admin_headers):
    resp = await client.patch(
        f"{URL}/5", json={"email": "an.nguyen@gmail.com"}, headers=admin_headers
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "email_taken"


async def test_khong_ton_tai_404(client, admin_headers):
    assert (await client.get(f"{URL}/99999", headers=admin_headers)).status_code == 404
