"""Dat cho theo dau sach.

Vong doi: PENDING (xep hang) -> READY (co ban sao giu o quay, han HOLD_DAYS)
-> FULFILLED (da muon). Hoac CANCELLED / EXPIRED. Ban sao duoc giu nam o
reservations.copy_id va o trang thai RESERVED ben catalog.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy.exc import IntegrityError

from app.clients import Upstreams
from app.core.config import settings
from app.repositories.policy_repo import PolicyRepository
from app.repositories.reservation_repo import ReservationRepository
from app.schemas.circulation import (
    ExpireResult,
    ReservationCreate,
    ReservationOut,
    ReservationStatus,
)
from app.services._common import now
from common.errors import AppError
from common.pagination import Page, PageParams
from common.security import CurrentUser
from common.sql import Row, SqlDb, violates

logger = logging.getLogger(__name__)

R = ReservationStatus


def reservation_out(row: Row) -> ReservationOut:
    position = row.get("queue_position") if row["status"] == R.PENDING else None
    return ReservationOut.model_validate({**row, "queue_position": position})


class ReservationService:
    def __init__(self, db: SqlDb, upstreams: Upstreams) -> None:
        self.db = db
        self.up = upstreams
        self.reservations = ReservationRepository(db)
        self.policies = PolicyRepository(db)

    # --- Dat cho -------------------------------------------------------------

    async def create(self, actor: CurrentUser, data: ReservationCreate) -> ReservationOut:
        """READER dat cho chinh minh; thu thu dat ho bat ky ai.

        Chi dat duoc khi dau sach HET ban tren ke - con sach thi den muon luon.
        """
        reader_id = self._reader_for(actor, data.reader_id)

        eligibility = await self.up.reader.eligibility(actor, reader_id)
        if not eligibility["eligible"]:
            raise AppError(409, "card_invalid", "The thu vien khong con hieu luc")
        book = await self.up.catalog.get_book(actor, data.book_id)
        if book["available_copies"] > 0:
            raise AppError(
                409,
                "book_available",
                f"Con {book['available_copies']} ban tren ke - den quay muon truc tiep",
            )

        policy = await self.policies.for_reader_type(eligibility["reader_type"])
        if policy is None:
            raise AppError(409, "no_policy", "Chua co chinh sach cho loai ban doc nay")
        active = await self.reservations.count_active_of_reader(reader_id)
        if active >= policy["max_reservations"]:
            raise AppError(
                409,
                "reservation_limit_reached",
                f"Dang co {active} luot dat cho, toi da {policy['max_reservations']}",
            )

        try:
            reservation_id = await self.reservations.insert(
                reader_id=reader_id, book_id=data.book_id, notes=data.notes
            )
        except IntegrityError as exc:
            await self.db.rollback()
            if violates(exc, "ux_reservations_active"):
                raise AppError(409, "already_reserved", "Ban doc da dat cho dau sach nay") from None
            raise
        await self.db.commit()
        return await self.get(actor, reservation_id)

    async def cancel(self, actor: CurrentUser, reservation_id: int) -> ReservationOut:
        """Huy dat cho.

        PENDING: ban doc tu huy duoc. READY: sach dang giu o quay - chi thu thu
        huy, ban sao chuyen cho nguoi cho ke tiep hoac ve ke.
        """
        row = await self.reservations.get_for_update(reservation_id)
        if row is None or (not actor.is_staff and row["reader_id"] != actor.reader_id):
            raise AppError(404, "not_found", "Khong tim thay luot dat cho")
        if row["status"] not in (R.PENDING, R.READY):
            raise AppError(409, "reservation_closed", f"Luot dat cho da {row['status']}")
        if row["status"] == R.READY and not actor.is_staff:
            raise AppError(403, "forbidden", "Sach dang duoc giu o quay - lien he thu thu de huy")

        try:
            await self.reservations.transition(
                reservation_id, to_status=R.CANCELLED, from_statuses=(row["status"],)
            )
            if row["status"] == R.READY and row["copy_id"] is not None:
                await self._free_copy(actor, row["copy_id"], row["book_id"])
        except BaseException:
            await self.db.rollback()
            raise
        await self.db.commit()
        return await self.get(actor, reservation_id)

    async def expire_overdue(self, actor: CurrentUser) -> ExpireResult:
        """Quet luot READY qua han giu: -> EXPIRED, ban sao cho nguoi ke tiep / ve ke.

        Moi luot mot transaction rieng: loi giua chung khong lam hong cac luot da xong.
        """
        result = ExpireResult(expired=0, handed_over=0, released=0)
        for reservation_id in await self.reservations.expired_ready_ids(now()):
            row = await self.reservations.get_for_update(reservation_id)
            if row is None or row["status"] != R.READY:
                await self.db.rollback()
                continue
            try:
                await self.reservations.transition(
                    reservation_id, to_status=R.EXPIRED, from_statuses=(R.READY,)
                )
                if row["copy_id"] is not None:
                    handed = await self._free_copy(actor, row["copy_id"], row["book_id"])
                    if handed:
                        result.handed_over += 1
                    else:
                        result.released += 1
            except BaseException:
                await self.db.rollback()
                raise
            await self.db.commit()
            result.expired += 1
        return result

    # --- Xem -----------------------------------------------------------------

    async def search(
        self,
        actor: CurrentUser,
        params: PageParams,
        *,
        reader_id: int | None,
        book_id: int | None,
        status: ReservationStatus | None,
    ) -> Page[ReservationOut]:
        if not actor.is_staff:
            if reader_id is not None and reader_id != actor.reader_id:
                raise AppError(403, "forbidden", "Chi xem duoc dat cho cua chinh minh")
            if actor.reader_id is None:
                return Page.build([], 0, params)
            reader_id = actor.reader_id
        rows, total = await self.reservations.search(
            reader_id=reader_id,
            book_id=book_id,
            status=status,
            offset=params.offset,
            limit=params.limit,
        )
        return Page.build([reservation_out(r) for r in rows], total, params)

    async def get(self, actor: CurrentUser, reservation_id: int) -> ReservationOut:
        row = await self.reservations.get(reservation_id)
        if row is None or (not actor.is_staff and row["reader_id"] != actor.reader_id):
            raise AppError(404, "not_found", "Khong tim thay luot dat cho")
        return reservation_out(row)

    # --- Noi bo --------------------------------------------------------------

    @staticmethod
    def _reader_for(actor: CurrentUser, requested: int | None) -> int:
        if actor.is_staff:
            if requested is None:
                raise AppError(422, "validation_error", "Thu thu dat ho phai gui reader_id")
            return requested
        if actor.reader_id is None:
            raise AppError(403, "forbidden", "Tai khoan chua gan voi ho so ban doc")
        if requested is not None and requested != actor.reader_id:
            raise AppError(403, "forbidden", "Chi dat cho duoc cho chinh minh")
        return actor.reader_id

    async def _free_copy(self, actor: CurrentUser, copy_id: int, book_id: int) -> bool:
        """Ban sao het duoc giu: giao nguoi cho ke tiep (True) hoac tra ve ke (False)."""
        waiting = await self.reservations.oldest_pending(book_id)
        if waiting is not None:
            expires = now() + timedelta(days=settings.HOLD_DAYS)
            await self.reservations.set_ready(waiting["id"], copy_id=copy_id, expires_at=expires)
            return True  # ban sao van RESERVED ben catalog, chi doi nguoi giu
        await self.up.catalog.release(actor, copy_id)
        return False
