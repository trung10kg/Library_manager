from __future__ import annotations

from pathlib import Path

from pydantic import Field, model_validator

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "auth-service"

    ACCESS_TTL_MINUTES: int = Field(default=15, ge=1)
    REFRESH_TTL_DAYS: int = Field(default=7, ge=1)

    # Chi auth-service giu private key. Mot trong hai: file PEM, hoac noi
    # dung PEM (dung trong test).
    JWT_PRIVATE_KEY_PATH: Path | None = None
    JWT_PRIVATE_KEY: str | None = None

    # Chi dung cho `python task.py seed`.
    SEED_ADMIN_USERNAME: str = "admin"
    SEED_ADMIN_PASSWORD: str | None = None
    SEED_DEFAULT_PASSWORD: str | None = None

    @model_validator(mode="after")
    def _check_private_key_source(self) -> Settings:
        if self.JWT_PRIVATE_KEY is None and self.JWT_PRIVATE_KEY_PATH is None:
            raise ValueError("auth-service can JWT_PRIVATE_KEY_PATH hoac JWT_PRIVATE_KEY")
        return self

    @property
    def jwt_private_key(self) -> str:
        if self.JWT_PRIVATE_KEY:
            return self.JWT_PRIVATE_KEY
        assert self.JWT_PRIVATE_KEY_PATH is not None  # model_validator da dam bao
        if not self.JWT_PRIVATE_KEY_PATH.exists():
            raise RuntimeError(
                f"Khong tim thay private key tai {self.JWT_PRIVATE_KEY_PATH}. "
                "Chay: python task.py keys"
            )
        return self.JWT_PRIVATE_KEY_PATH.read_text(encoding="utf-8")


settings = Settings()  # type: ignore[call-arg]
