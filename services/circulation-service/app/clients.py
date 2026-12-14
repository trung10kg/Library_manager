"""Goi catalog / reader / billing qua HTTP.

circulation khong doc bang cua service khac: moi thong tin ve ban sao, the
ban doc, cong no deu hoi qua API cua chu so huu. Token thu thu (hoac ban doc)
duoc forward nguyen ven de service kia tu kiem quyen. Loi 4xx giu nguyen code
cua service kia (vd 409 copy_not_available), loi mang / 5xx thanh 503.
"""

from __future__ import annotations

from typing import Any

import httpx

from common.http import ServiceClient
from common.security import CurrentUser


class CatalogClient:
    def __init__(self, client: ServiceClient) -> None:
        self.http = client

    async def get_book(self, user: CurrentUser, book_id: int) -> dict[str, Any]:
        return await self.http.get(f"/books/{book_id}", user=user)

    async def get_copy(self, user: CurrentUser, copy_id: int) -> dict[str, Any]:
        return await self.http.get(f"/copies/{copy_id}", user=user)

    async def checkout(
        self, user: CurrentUser, copy_id: int, *, allow_reserved: bool = False
    ) -> dict[str, Any]:
        return await self.http.post(
            f"/copies/{copy_id}/checkout", user=user, json={"allow_reserved": allow_reserved}
        )

    async def checkin(
        self, user: CurrentUser, copy_id: int, *, condition: str, hold: bool
    ) -> dict[str, Any]:
        return await self.http.post(
            f"/copies/{copy_id}/checkin", user=user, json={"condition": condition, "hold": hold}
        )

    async def release(self, user: CurrentUser, copy_id: int) -> dict[str, Any]:
        return await self.http.post(f"/copies/{copy_id}/release", user=user)


class ReaderClient:
    def __init__(self, client: ServiceClient) -> None:
        self.http = client

    async def eligibility(self, user: CurrentUser, reader_id: int) -> dict[str, Any]:
        return await self.http.get(f"/{reader_id}/eligibility", user=user)


class BillingClient:
    def __init__(self, client: ServiceClient) -> None:
        self.http = client

    async def outstanding(self, user: CurrentUser, reader_id: int) -> dict[str, Any]:
        return await self.http.get(f"/readers/{reader_id}/outstanding", user=user)


class Upstreams:
    """Ba service circulation phu thuoc. Tao mot lan trong lifespan."""

    def __init__(
        self, http: httpx.AsyncClient, *, catalog_url: str, reader_url: str, billing_url: str
    ) -> None:
        self.catalog = CatalogClient(ServiceClient(catalog_url, http, "catalog-service"))
        self.reader = ReaderClient(ServiceClient(reader_url, http, "reader-service"))
        self.billing = BillingClient(ServiceClient(billing_url, http, "billing-service"))
