from __future__ import annotations

from pydantic import Field

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "circulation-service"

    # Quy tac muon/tra (so cuon, so ngay, so lan gia han, tien phat/ngay, so
    # cho dat) KHONG nam o day: doc tu bang loan_policies theo reader_type.

    # Service khac - mac dinh la che do dev (uvicorn tren host, task.py dev).
    # docker-compose ghi de bang ten container.
    CATALOG_URL: str = "http://127.0.0.1:8002/api/catalog"
    READER_URL: str = "http://127.0.0.1:8003/api/readers"
    BILLING_URL: str = "http://127.0.0.1:8005/api/billing"

    # Sach ve ma co nguoi dat: giu cho ban doc do bay nhieu ngay.
    HOLD_DAYS: int = Field(default=3, ge=1)


settings = Settings()  # type: ignore[call-arg]
