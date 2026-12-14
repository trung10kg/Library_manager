from __future__ import annotations

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "billing-service"

    # RABBITMQ_URL (BaseServiceSettings): co thi nghe loan.returned_late /
    # loan.item_lost de tu lap phat.


settings = Settings()  # type: ignore[call-arg]
