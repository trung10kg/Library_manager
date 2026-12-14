from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import NoReturn

from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.repositories.card_repo import CardRepository
from app.repositories.reader_repo import ReaderRepository
from app.schemas.reader import (
    CardAction,
    CardIssueIn,
    CardOut,
    CardRenewIn,
    CardStatus,
    CardStatusIn,
)
from app.services.reader_service import ensure_can_view
from common.datetime_utils import utc_now
from common.errors import AppError
from common.security import CurrentUser
from common.sql import SqlDb, violates

C = CardStatus

# Trang thai dich -> cac trang thai duoc phep di toi no.
_ACTION_FROM: dict[CardAction, tuple[CardStatus, ...]] = {
    CardAction.LOCKED: (C.ACTIVE,),
    CardAction.ACTIVE: (C.LOCKED,),  # mo khoa
    CardAction.LOST: (C.ACTIVE, C.LOCKED, C.EXPIRED),
}


def _today() -> date:
    # Ngay UTC - khop CURRENT_DATE cua session MySQL (common.db ep UTC).
    return utc_now().date()


class CardService:
    """The thu vien: cap, gia han, khoa / mo khoa / bao mat.

    Rang buoc "moi ban doc toi da mot the ACTIVE" nam o DB (cot sinh
    reader_id_if_active + UNIQUE), service chi dich loi ra 409.
    """

    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.cards = CardRepository(db)
        self.readers = ReaderRepository(db)

    async def list(self, actor: CurrentUser, reader_id: int) -> list[CardOut]:
        ensure_can_view(actor, reader_id)
        if await self.readers.get(reader_id) is None:
            raise AppError(404, "not_found", "Khong tim thay ban doc")
        return [CardOut.model_validate(c) for c in await self.cards.of_reader(reader_id)]

    async def issue(self, reader_id: int, data: CardIssueIn) -> CardOut:
        expiry = self._expiry(data.expiry_date)
        # Khoa ban doc truoc: hai thu thu cung bam cap the thi request sau cho,
        # roi thay the ACTIVE vua cap -> 409, thay vi deadlock.
        if not await self.readers.lock(reader_id):
            raise AppError(404, "not_found", "Khong tim thay ban doc")

        # The ACTIVE da qua han khong duoc chan viec cap the moi.
        await self.cards.expire_stale(reader_id)
        generated = data.card_number is None
        card_number = data.card_number or f"TMP-{uuid.uuid4().hex[:26]}"
        try:
            card_id = await self.cards.insert(
                reader_id=reader_id, card_number=card_number, expiry_date=expiry, notes=data.notes
            )
            if generated:
                await self.cards.set_generated_number(card_id)
        except IntegrityError as exc:
            await self._write_failed(exc)
        await self.db.commit()
        return await self._get(card_id)

    async def renew(self, card_id: int, data: CardRenewIn) -> CardOut:
        expiry = self._expiry(data.expiry_date)
        await self._lock_owner(card_id)
        try:
            renewed = await self.cards.renew(card_id, expiry)
        except IntegrityError as exc:
            # Gia han the cu da EXPIRED trong khi ban doc da co the ACTIVE khac.
            await self._write_failed(exc)
        if not renewed:
            card = await self._get(card_id)
            raise AppError(409, "card_not_renewable", f"Khong gia han duoc the dang {card.status}")
        await self.db.commit()
        return await self._get(card_id)

    async def set_status(self, card_id: int, data: CardStatusIn) -> CardOut:
        if data.status == CardAction.ACTIVE:
            await self._lock_owner(card_id)  # mo khoa dung toi rang buoc mot the ACTIVE
        try:
            changed = await self.cards.transition(
                card_id,
                to_status=data.status,
                from_statuses=_ACTION_FROM[data.status],
                notes=data.notes,
            )
        except IntegrityError as exc:
            # Mo khoa the cu trong khi da co the ACTIVE khac.
            await self._write_failed(exc)
        if not changed:
            card = await self._get(card_id)
            raise AppError(
                409,
                "invalid_card_transition",
                f"Khong chuyen duoc the tu {card.status} sang {data.status}",
            )
        await self.db.commit()
        return await self._get(card_id)

    # --- Noi bo --------------------------------------------------------------

    @staticmethod
    def _expiry(requested: date | None) -> date:
        expiry = requested or _today() + timedelta(days=settings.CARD_VALID_DAYS)
        # ck_cards_expiry: expiry_date > issue_date (= hom nay).
        if expiry <= _today():
            raise AppError(422, "validation_error", "Ngay het han phai sau hom nay")
        return expiry

    async def _lock_owner(self, card_id: int) -> None:
        """Khoa ban doc so huu the (xem issue). 404 neu khong co the."""
        card = await self._get(card_id)
        await self.readers.lock(card.reader_id)

    async def _get(self, card_id: int) -> CardOut:
        row = await self.cards.get(card_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay the")
        return CardOut.model_validate(row)

    async def _write_failed(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        if violates(exc, "ux_cards_one_active"):
            raise AppError(
                409, "active_card_exists", "Ban doc da co mot the dang hoat dong"
            ) from None
        if violates(exc, "ux_cards_number"):
            raise AppError(409, "card_number_taken", "So the da ton tai") from None
        if violates(exc, "fk_cards_reader"):
            raise AppError(404, "not_found", "Khong tim thay ban doc") from None
        raise exc
