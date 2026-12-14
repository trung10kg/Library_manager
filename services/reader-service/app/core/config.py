from __future__ import annotations

from pathlib import Path

from pydantic import Field

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "reader-service"

    # The moi cap / gia han khong ghi ngay het han thi co hieu luc bay nhieu ngay.
    CARD_VALID_DAYS: int = Field(default=1095, ge=1)

    # In tren the PDF.
    LIBRARY_NAME: str = "THƯ VIỆN TRUNG TÂM"

    # Font TTF co dau tieng Viet cho the PDF. Bo trong thi tu do theo
    # CARD_FONT_CANDIDATES; khong thay font nao thi in khong dau.
    CARD_FONT_PATH: Path | None = None


# Thu theo thu tu: Docker (fonts-dejavu-core), Windows, macOS.
CARD_FONT_CANDIDATES = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("/Library/Fonts/Arial Unicode.ttf"),
)

settings = Settings()  # type: ignore[call-arg]
