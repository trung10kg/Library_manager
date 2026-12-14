"""Ban gia cua catalog / reader / billing cho test circulation.

Giu trang thai trong bo nho, dung theo db/04_seed.sql: ban sao 1..100 (sach
= ((n-1) % 40) + 1, gia 100000), ban 6-15, 19, 21, 23 dang ON_LOAN, ban 22
DAMAGED. Quy tac doi trang thai giong catalog-service that.

Tach khoi conftest.py: import tests.conftest se sinh lai khoa JWT.
"""

from __future__ import annotations

from typing import Any

from common.errors import AppError
from common.security import CurrentUser

ON_LOAN_SEED = {6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 19, 21, 23}
READER_TYPES = {
    1: "STUDENT",
    2: "STUDENT",
    3: "STUDENT",
    4: "STUDENT",
    5: "TEACHER",
    6: "TEACHER",
    7: "STAFF",
    8: "STAFF",
    9: "PUBLIC",
    10: "PUBLIC",
}


class FakeCatalog:
    def __init__(self) -> None:
        self.copies: dict[int, dict[str, Any]] = {}
        for n in range(1, 101):
            status = "ON_LOAN" if n in ON_LOAN_SEED else "DAMAGED" if n == 22 else "AVAILABLE"
            self.copies[n] = {
                "id": n,
                "book_id": ((n - 1) % 40) + 1,
                "status": status,
                "price": "100000.00",
            }
        self.calls: list[tuple[str, int]] = []
        self.users: list[CurrentUser] = []

    def status(self, copy_id: int) -> str:
        return self.copies[copy_id]["status"]

    def _copy(self, copy_id: int) -> dict[str, Any]:
        if copy_id not in self.copies:
            raise AppError(404, "not_found", "Khong tim thay ban sao")
        return self.copies[copy_id]

    def _move(self, copy_id: int, to: str, from_: tuple[str, ...], code: str) -> dict:
        copy = self._copy(copy_id)
        if copy["status"] not in from_:
            raise AppError(409, code, f"Sai trang thai ({copy['status']})")
        copy["status"] = to
        return dict(copy)

    async def get_book(self, user: CurrentUser, book_id: int) -> dict[str, Any]:
        copies = [c for c in self.copies.values() if c["book_id"] == book_id]
        if not copies:
            raise AppError(404, "not_found", "Khong tim thay dau sach")
        available = sum(1 for c in copies if c["status"] == "AVAILABLE")
        return {"id": book_id, "available_copies": available, "total_copies": len(copies)}

    async def get_copy(self, user: CurrentUser, copy_id: int) -> dict[str, Any]:
        return dict(self._copy(copy_id))

    async def checkout(self, user: CurrentUser, copy_id: int, *, allow_reserved: bool = False):
        self.calls.append(("checkout", copy_id))
        self.users.append(user)
        from_ = ("AVAILABLE", "RESERVED") if allow_reserved else ("AVAILABLE",)
        return self._move(copy_id, "ON_LOAN", from_, "copy_not_available")

    async def checkin(self, user: CurrentUser, copy_id: int, *, condition: str, hold: bool):
        self.calls.append(("checkin", copy_id))
        to = "RESERVED" if hold else {"GOOD": "AVAILABLE"}.get(condition, condition)
        return self._move(copy_id, to, ("ON_LOAN",), "copy_not_on_loan")

    async def release(self, user: CurrentUser, copy_id: int):
        self.calls.append(("release", copy_id))
        return self._move(copy_id, "AVAILABLE", ("ON_LOAN", "RESERVED"), "copy_not_in_circulation")


class FakeReader:
    def __init__(self) -> None:
        # Seed: the 9 EXPIRED, the 10 LOCKED; card_id = reader_id.
        self.ineligible: dict[int, str] = {9: "card_expired", 10: "card_locked"}

    async def eligibility(self, user: CurrentUser, reader_id: int) -> dict[str, Any]:
        if reader_id not in READER_TYPES:
            raise AppError(404, "not_found", "Khong tim thay ban doc")
        reason = self.ineligible.get(reader_id)
        return {
            "reader_id": reader_id,
            "reader_type": READER_TYPES[reader_id],
            "eligible": reason is None,
            "reason": reason,
            "card_id": reader_id,
        }


class FakeBilling:
    def __init__(self) -> None:
        self.debts: dict[int, str] = {}

    async def outstanding(self, user: CurrentUser, reader_id: int) -> dict[str, Any]:
        amount = self.debts.get(reader_id)
        return {
            "reader_id": reader_id,
            "has_outstanding": amount is not None,
            "outstanding_amount": amount or "0.00",
        }


class FakeUpstreams:
    def __init__(self) -> None:
        self.catalog = FakeCatalog()
        self.reader = FakeReader()
        self.billing = FakeBilling()


class FakeBus:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    async def publish(self, type_: str, payload: dict[str, Any]) -> None:
        self.events.append((type_, payload))

    def of(self, type_: str) -> list[dict[str, Any]]:
        return [payload for t, payload in self.events if t == type_]
