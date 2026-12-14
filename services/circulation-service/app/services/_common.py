"""Tien ich dung chung cho cac service cua circulation."""

from __future__ import annotations

from datetime import date, datetime

from app.schemas.circulation import LoanItemOut
from common.datetime_utils import naive_utc_now, utc_now
from common.sql import Row


def today() -> date:
    """Ngay UTC - khop CURRENT_DATE cua session MySQL (common.db ep UTC)."""
    return utc_now().date()


def now() -> datetime:
    """Naive UTC - kieu cua cot DATETIME."""
    return naive_utc_now()


def item_out(row: Row, as_of: date) -> LoanItemOut:
    overdue = row["returned_at"] is None and row["due_date"] < as_of
    return LoanItemOut.model_validate(
        {
            **row,
            "is_overdue": overdue,
            "days_overdue": (as_of - row["due_date"]).days if overdue else 0,
        }
    )
