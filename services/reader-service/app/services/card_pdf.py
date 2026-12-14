"""Ve the thu vien ra PDF bang reportlab.

Kho the ngan hang 85.6 x 54 mm. Ham render_card la CPU thuan (khong I/O DB),
service goi qua run_in_threadpool de khong chan event loop.

Font: Helvetica co san cua PDF khong co dau tieng Viet, nen dang ky mot font
TTF (DejaVuSans trong Docker, Arial tren Windows). Khong tim thay font nao thi
van in duoc - bo dau ("Nguyen Van An") - thay vi loi 500.
"""

from __future__ import annotations

import io
import logging
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from reportlab.graphics.barcode import code128
from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

logger = logging.getLogger(__name__)

CARD_SIZE = (85.6 * mm, 54 * mm)
_FONT_NAME = "CardFont"
_PRIMARY = HexColor("#1F4E79")
_MUTED = HexColor("#555555")
_WARN = HexColor("#C0392B")

READER_TYPE_LABELS = {
    "STUDENT": "Sinh viên",
    "TEACHER": "Giảng viên",
    "STAFF": "Cán bộ",
    "PUBLIC": "Bạn đọc tự do",
}

STATUS_LABELS = {
    "EXPIRED": "HẾT HẠN",
    "LOCKED": "ĐÃ KHÓA",
    "LOST": "ĐÃ BÁO MẤT",
}


@dataclass(frozen=True)
class CardData:
    library_name: str
    full_name: str
    reader_type: str
    date_of_birth: date | None
    card_number: str
    issue_date: date
    expiry_date: date
    status: str
    is_valid: bool


_font_cache: dict[str, bool] = {}


def _register_font(candidates: list[Path]) -> bool:
    """Dang ky font TTF dau tien ton tai. True = co font tieng Viet."""
    if "ok" in _font_cache:
        return _font_cache["ok"]
    for path in candidates:
        if path.is_file():
            try:
                pdfmetrics.registerFont(TTFont(_FONT_NAME, str(path)))
            except Exception:  # file hong / khong phai TTF: thu file tiep
                logger.warning("Khong nap duoc font %s", path)
                continue
            _font_cache["ok"] = True
            return True
    logger.warning("Khong tim thay font TTF tieng Viet - the PDF se in khong dau")
    _font_cache["ok"] = False
    return False


def _fold(value: str) -> str:
    """Bo dau tieng Viet cho font Helvetica: 'Nguyễn Đức' -> 'Nguyen Duc'."""
    value = value.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _fmt(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def render_card(data: CardData, font_candidates: list[Path]) -> bytes:
    has_font = _register_font(font_candidates)
    font, font_bold = (_FONT_NAME, _FONT_NAME) if has_font else ("Helvetica", "Helvetica-Bold")

    def t(value: str) -> str:
        return value if has_font else _fold(value)

    width, height = CARD_SIZE
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=CARD_SIZE)
    pdf.setTitle(t(f"Thẻ thư viện {data.card_number}"))
    pdf.setAuthor(t(data.library_name))

    # Dai tieu de.
    pdf.setFillColor(_PRIMARY)
    pdf.rect(0, height - 12 * mm, width, 12 * mm, stroke=0, fill=1)
    pdf.setFillColor(white)
    pdf.setFont(font_bold, 9)
    pdf.drawCentredString(width / 2, height - 5.5 * mm, t(data.library_name.upper()))
    pdf.setFont(font, 6.5)
    pdf.drawCentredString(width / 2, height - 9.5 * mm, t("THẺ BẠN ĐỌC"))

    # Thong tin ban doc.
    left = 5 * mm
    y = height - 18 * mm
    pdf.setFillColor(HexColor("#000000"))
    pdf.setFont(font_bold, 10)
    pdf.drawString(left, y, t(data.full_name))

    rows = [
        ("Loại:", READER_TYPE_LABELS.get(data.reader_type, data.reader_type)),
        ("Ngày sinh:", _fmt(data.date_of_birth)),
        ("Số thẻ:", data.card_number),
        ("Hiệu lực:", f"{_fmt(data.issue_date)} - {_fmt(data.expiry_date)}"),
    ]
    pdf.setFont(font, 7)
    for label, value in rows:
        y -= 4.2 * mm
        pdf.setFillColor(_MUTED)
        pdf.drawString(left, y, t(label))
        pdf.setFillColor(HexColor("#000000"))
        pdf.drawString(left + 16 * mm, y, t(value))

    # Ma vach so the - quet o quay de tra nhanh ban doc.
    barcode = code128.Code128(data.card_number, barHeight=8 * mm, barWidth=0.32 * mm)
    barcode.drawOn(pdf, width - barcode.width - 3 * mm, 3 * mm)

    # The khong con hieu luc: dong dau do de khong dung nham.
    if not data.is_valid:
        label = STATUS_LABELS.get(data.status, "HẾT HẠN")
        pdf.saveState()
        pdf.setFillColor(_WARN)
        pdf.setFont(font_bold, 16)
        pdf.translate(width / 2, height / 2 - 4 * mm)
        pdf.rotate(18)
        pdf.drawCentredString(0, 0, t(label))
        pdf.restoreState()

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
