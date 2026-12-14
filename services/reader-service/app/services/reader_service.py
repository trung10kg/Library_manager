from __future__ import annotations

from typing import NoReturn

from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.core.config import CARD_FONT_CANDIDATES, settings
from app.repositories.card_repo import CardRepository
from app.repositories.reader_repo import ReaderRepository
from app.schemas.reader import (
    CardOut,
    CardStatus,
    EligibilityOut,
    IneligibleReason,
    ReaderCreate,
    ReaderDetailOut,
    ReaderOut,
    ReaderType,
    ReaderUpdate,
)
from app.services.card_pdf import CardData, render_card
from common.errors import AppError
from common.pagination import Page, PageParams
from common.patch import patch_values
from common.security import CurrentUser
from common.sql import Row, SqlDb, violates

_WRITE_ERRORS = (
    ("ux_readers_id_number", 409, "id_number_taken", "So CCCD/CMND da ton tai"),
    ("ux_readers_user", 409, "user_already_linked", "Tai khoan da gan voi ho so ban doc khac"),
    ("fk_readers_user", 404, "user_not_found", "Khong tim thay tai khoan"),
)

# The moi nhat khong hop le vi ly do gi.
_REASON_BY_STATUS = {
    CardStatus.ACTIVE: IneligibleReason.CARD_EXPIRED,  # ACTIVE nhung qua ngay het han
    CardStatus.EXPIRED: IneligibleReason.CARD_EXPIRED,
    CardStatus.LOCKED: IneligibleReason.CARD_LOCKED,
    CardStatus.LOST: IneligibleReason.CARD_LOST,
}


def ensure_can_view(actor: CurrentUser, reader_id: int) -> None:
    """Thu thu xem moi ho so; READER chi xem ho so cua chinh minh."""
    if not actor.is_staff and actor.reader_id != reader_id:
        raise AppError(403, "forbidden", "Chi xem duoc ho so ban doc cua chinh minh")


def current_card(cards: list[Row]) -> Row | None:
    """The dang dung: the ACTIVE neu co, khong thi the moi nhat (cards sap moi truoc)."""
    return next((c for c in cards if c["status"] == CardStatus.ACTIVE), cards[0] if cards else None)


class ReaderService:
    """Ho so ban doc, tu cach muon sach, va the PDF."""

    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.readers = ReaderRepository(db)
        self.cards = CardRepository(db)

    # --- Doc -----------------------------------------------------------------

    async def search(
        self,
        params: PageParams,
        *,
        q: str | None,
        reader_type: ReaderType | None,
        has_valid_card: bool | None,
    ) -> Page[ReaderOut]:
        rows, total = await self.readers.search(
            q=q,
            reader_type=reader_type,
            has_valid_card=has_valid_card,
            offset=params.offset,
            limit=params.limit,
        )
        active = await self.cards.active_of(row["id"] for row in rows)
        items = [
            ReaderOut.model_validate({**row, "active_card": active.get(row["id"])}) for row in rows
        ]
        return Page.build(items, total, params)

    async def get(self, actor: CurrentUser, reader_id: int) -> ReaderDetailOut:
        ensure_can_view(actor, reader_id)
        return await self._detail(reader_id)

    async def me(self, actor: CurrentUser) -> ReaderDetailOut:
        if actor.reader_id is None:
            raise AppError(404, "not_found", "Tai khoan chua gan voi ho so ban doc")
        return await self._detail(actor.reader_id)

    async def eligibility(self, actor: CurrentUser, reader_id: int) -> EligibilityOut:
        """Ban doc co duoc muon / dat cho khong. Luon 200; ly do nam trong reason."""
        ensure_can_view(actor, reader_id)
        reader = await self._get_or_404(reader_id)
        card = current_card(await self.cards.of_reader(reader_id))

        reason: IneligibleReason | None = None
        if card is None:
            reason = IneligibleReason.NO_CARD
        elif not card["is_valid"]:
            reason = _REASON_BY_STATUS[CardStatus(card["status"])]

        return EligibilityOut(
            reader_id=reader["id"],
            full_name=reader["full_name"],
            reader_type=reader["reader_type"],
            eligible=reason is None,
            reason=reason,
            card_id=card["id"] if card else None,
            card_number=card["card_number"] if card else None,
            expiry_date=card["expiry_date"] if card else None,
        )

    async def card_pdf(self, actor: CurrentUser, reader_id: int) -> tuple[bytes, str]:
        """(noi dung PDF, ten file). In the dang dung; the het hieu luc co dong dau."""
        ensure_can_view(actor, reader_id)
        reader = await self._get_or_404(reader_id)
        card = current_card(await self.cards.of_reader(reader_id))
        if card is None:
            raise AppError(404, "no_card", "Ban doc chua duoc cap the")

        data = CardData(
            library_name=settings.LIBRARY_NAME,
            full_name=reader["full_name"],
            reader_type=reader["reader_type"],
            date_of_birth=reader["date_of_birth"],
            card_number=card["card_number"],
            issue_date=card["issue_date"],
            expiry_date=card["expiry_date"],
            status=card["status"],
            is_valid=bool(card["is_valid"]),
        )
        fonts = [p for p in (settings.CARD_FONT_PATH, *CARD_FONT_CANDIDATES) if p is not None]
        # reportlab la CPU thuan: chay o thread rieng de khong chan event loop.
        content = await run_in_threadpool(render_card, data, fonts)
        return content, f"the-thu-vien-{card['card_number']}.pdf"

    # --- Ghi (thu thu) -------------------------------------------------------

    async def create(self, data: ReaderCreate) -> ReaderDetailOut:
        try:
            reader_id = await self.readers.insert(data.model_dump())
        except IntegrityError as exc:
            await self._write_failed(exc)
        await self.db.commit()
        return await self._detail(reader_id)

    async def update(self, reader_id: int, data: ReaderUpdate) -> ReaderDetailOut:
        values = patch_values(data, not_null=("full_name", "reader_type"))
        if values:
            try:
                found = await self.readers.update(reader_id, values)
            except IntegrityError as exc:
                await self._write_failed(exc)
            if not found:
                raise AppError(404, "not_found", "Khong tim thay ban doc")
            await self.db.commit()
        return await self._detail(reader_id)

    # --- Noi bo --------------------------------------------------------------

    async def _get_or_404(self, reader_id: int) -> Row:
        row = await self.readers.get(reader_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay ban doc")
        return row

    async def _detail(self, reader_id: int) -> ReaderDetailOut:
        reader = await self._get_or_404(reader_id)
        cards = await self.cards.of_reader(reader_id)
        active = next((c for c in cards if c["status"] == CardStatus.ACTIVE), None)
        return ReaderDetailOut.model_validate(
            {
                **reader,
                "active_card": active,
                "cards": [CardOut.model_validate(c) for c in cards],
            }
        )

    async def _write_failed(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        for constraint, status, code, detail in _WRITE_ERRORS:
            if violates(exc, constraint):
                raise AppError(status, code, detail) from None
        raise exc
