"""Gia tri trang thai / loai cua billing - khop CHECK constraint trong db/*.sql.

Python thuan (StrEnum), khong lien quan ORM.
"""

from __future__ import annotations

from enum import StrEnum


class FineType(StrEnum):
    """Khop ck_fines_type trong db/01_schema_mysql.sql."""

    OVERDUE = "OVERDUE"
    DAMAGE = "DAMAGE"
    LOST = "LOST"


class FineStatus(StrEnum):
    """Khop ck_fines_status sau migration 08: khong con PARTIAL. Tra mot phan
    van la UNPAID - so con no tinh tu payments."""

    UNPAID = "UNPAID"
    PAID = "PAID"
    WAIVED = "WAIVED"


class PaymentMethod(StrEnum):
    """Khop ck_payments_method."""

    CASH = "CASH"
    TRANSFER = "TRANSFER"
    CARD = "CARD"
