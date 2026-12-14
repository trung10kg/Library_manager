"""/api/auth: dang nhap, refresh xoay vong, dang xuat, dang ky, /me."""

from __future__ import annotations

from datetime import timedelta

import jwt
from tests.conftest import PASSWORD, login

from common.security import TOKEN_TYPE_REFRESH, Role
from common.testing import make_token

URL = "/api/auth"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_health(client):
    resp = await client.get("/health")
    assert resp.json()["service"] == "auth-service"


# --- Dang nhap ----------------------------------------------------------------


async def test_dang_nhap_dung(client, db, private_key):
    resp = await login(client, "docgia01")
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    claims = jwt.decode(body["access_token"], options={"verify_signature": False})
    assert claims["sub"] == "4"
    assert claims["roles"] == ["READER"]
    assert claims["reader_id"] == 1
    last_login = await db.fetch_value("SELECT last_login_at FROM users WHERE id = 4")
    assert last_login is not None


async def test_sai_mat_khau_va_khong_co_user_cung_mot_thong_bao(client):
    wrong = await login(client, "docgia01", "sai-mat-khau")
    missing = await login(client, "khong-ton-tai")
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()
    assert wrong.json()["code"] == "invalid_credentials"


async def test_tai_khoan_bi_khoa_403(client, db):
    await db.execute("UPDATE users SET is_active = FALSE WHERE id = 5")
    resp = await login(client, "docgia02")
    assert resp.status_code == 403
    assert resp.json()["code"] == "account_locked"


async def test_access_token_het_han_401(client, private_key):
    token = make_token(private_key, user_id=4, roles=[Role.READER], ttl=timedelta(seconds=-5))
    resp = await client.get(f"{URL}/me", headers=bearer(token))
    assert resp.status_code == 401
    assert resp.json()["code"] == "token_expired"


async def test_me(client):
    token = (await login(client, "thuthu01")).json()["access_token"]
    body = (await client.get(f"{URL}/me", headers=bearer(token))).json()
    assert body["username"] == "thuthu01"
    assert body["roles"] == ["LIBRARIAN"]
    assert "password_hash" not in body


# --- Refresh xoay vong ------------------------------------------------------------


async def test_refresh_cap_cap_moi_va_thu_hoi_cap_cu(client, db):
    first = (await login(client, "docgia01")).json()
    resp = await client.post(f"{URL}/refresh", json={"refresh_token": first["refresh_token"]})
    assert resp.status_code == 200
    second = resp.json()
    assert second["refresh_token"] != first["refresh_token"]

    row = await db.fetch_value(
        "SELECT COUNT(*) FROM refresh_tokens "
        "WHERE user_id = 4 AND revoked_at IS NOT NULL AND replaced_by IS NOT NULL"
    )
    assert row == 1


async def test_dung_lai_refresh_da_thu_hoi_thi_thu_hoi_toan_bo(client):
    first = (await login(client, "docgia01")).json()
    second = (
        await client.post(f"{URL}/refresh", json={"refresh_token": first["refresh_token"]})
    ).json()

    reuse = await client.post(f"{URL}/refresh", json={"refresh_token": first["refresh_token"]})
    assert reuse.status_code == 401
    assert reuse.json()["code"] == "token_reused"

    # Ke gian lan chu that deu mat phien: token moi nhat cung bi thu hoi.
    resp = await client.post(f"{URL}/refresh", json={"refresh_token": second["refresh_token"]})
    assert resp.status_code == 401


async def test_refresh_het_han_401(client, private_key):
    token = make_token(
        private_key, user_id=4, token_type=TOKEN_TYPE_REFRESH, ttl=timedelta(seconds=-5)
    )
    resp = await client.post(f"{URL}/refresh", json={"refresh_token": token})
    assert resp.status_code == 401
    assert resp.json()["code"] == "token_expired"


async def test_refresh_khi_tai_khoan_vua_bi_khoa_403(client, db):
    first = (await login(client, "docgia01")).json()
    await db.execute("UPDATE users SET is_active = FALSE WHERE id = 4")
    resp = await client.post(f"{URL}/refresh", json={"refresh_token": first["refresh_token"]})
    assert resp.status_code == 403


async def test_access_token_khong_dung_lam_refresh_401(client):
    access = (await login(client, "docgia01")).json()["access_token"]
    resp = await client.post(f"{URL}/refresh", json={"refresh_token": access})
    assert resp.status_code == 401


# --- Dang xuat --------------------------------------------------------------------


async def test_dang_xuat_thu_hoi_refresh(client):
    pair = (await login(client, "docgia01")).json()
    resp = await client.post(
        f"{URL}/logout",
        json={"refresh_token": pair["refresh_token"]},
        headers=bearer(pair["access_token"]),
    )
    assert resp.status_code == 204
    again = await client.post(f"{URL}/refresh", json={"refresh_token": pair["refresh_token"]})
    assert again.status_code == 401


async def test_khong_dang_xuat_token_cua_nguoi_khac_403(client):
    mine = (await login(client, "docgia01")).json()
    theirs = (await login(client, "docgia02")).json()
    resp = await client.post(
        f"{URL}/logout",
        json={"refresh_token": theirs["refresh_token"]},
        headers=bearer(mine["access_token"]),
    )
    assert resp.status_code == 403


# --- Dang ky ------------------------------------------------------------------------


async def test_dang_ky_tao_reader(client):
    resp = await client.post(
        f"{URL}/register",
        json={"username": "moi01", "password": PASSWORD, "full_name": "Ban Moi", "email": "m@x.vn"},
    )
    assert resp.status_code == 201
    assert resp.json()["roles"] == ["READER"]
    assert (await login(client, "moi01")).status_code == 200


async def test_dang_ky_trung_ten_khong_phan_biet_hoa_thuong_409(client):
    resp = await client.post(
        f"{URL}/register",
        json={"username": "DOCGIA01", "password": PASSWORD, "full_name": "X"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "username_taken"


async def test_dang_ky_mat_khau_yeu_422(client):
    resp = await client.post(
        f"{URL}/register", json={"username": "yeu01", "password": "123", "full_name": "X"}
    )
    assert resp.status_code == 422
