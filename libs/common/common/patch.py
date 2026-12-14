"""Tien ich cho PATCH: lay cac truong client gui len."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from common.errors import AppError


def patch_values(
    data: BaseModel, *, not_null: Iterable[str] = (), exclude: Iterable[str] = ()
) -> dict[str, Any]:
    """Cac truong client THUC SU gui (exclude_unset).

    Gui null cho cot NOT NULL -> 422, thay vi de MySQL bao loi.
    """
    values = data.model_dump(exclude_unset=True, exclude=set(exclude))
    for column in not_null:
        if column in values and values[column] is None:
            raise AppError(422, "validation_error", f"Truong '{column}' khong duoc de trong")
    return values
