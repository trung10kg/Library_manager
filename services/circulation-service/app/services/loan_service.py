"""Muon - tra - gia han.

Circulation chi so huu loans / loan_items / loan_renewals / reservations /
loan_policies. The ban doc, cong no, trang thai ban sao deu hoi qua API cua
reader / billing / catalog (app/clients.py), forward token cua thu thu.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from app.clients import Upstreams
from app.core.config import settings
from app.events.publisher import (
    LOAN_CREATED,
    LOAN_ITEM_LOST,
    LOAN_RETURNED,
    LOAN_RETURNED_LATE,
    EventBus,
)
from app.repositories.loan_repo import LoanRepository
from app.repositories.policy_repo import PolicyRepository
from app.repositories.reservation_repo import ReservationRepository
from app.schemas.circulation import (
    LoanCreate,
    LoanOut,
    LoanStatus,
    RenewalOut,
    RenewOut,
    ReservationStatus,
    ReturnCondition,
    ReturnIn,
    ReturnOut,
)
from app.services._common import item_out, now, today
from common.errors import AppError
from common.pagination import Page, PageParams
from common.security import CurrentUser
from common.sql import Row, SqlDb, violates

logger = logging.getLogger(__name__)

ZERO = Decimal("0")

_INELIGIBLE = {
    "no_card": "Ban doc chua duoc cap the",
    "card_expired": "The thu vien da het han",
    "card_locked": "The thu vien dang bi khoa",
    "card_lost": "The thu vien da bao mat",
}


class LoanService:
    def __init__(self, db: SqlDb, upstreams: Upstreams, bus: EventBus) -> None:
        self.db = db
        self.up = upstreams
        self.bus = bus
        self.loans = LoanRepository(db)
        self.policies = PolicyRepository(db)
        self.reservations = ReservationRepository(db)

    # ======================================================================
    # Muon
    # ======================================================================

    async def borrow(self, actor: CurrentUser, data: LoanCreate) -> LoanOut:
        """Cho muon nhieu ban sao trong mot phieu.

        1. reader-service: the con hieu luc?          -> 409 card_invalid
        2. billing-service: con no phat?               -> 409 outstanding_fines
        3. loan_policies theo reader_type: dang muon + muon them <= max_loan_items
                                                       -> 409 loan_limit_reached
        4. catalog-service: checkout tung ban (UPDATE nguyen tu)
                                                       -> 409 copy_not_available
        5. INSERT loans + loan_items, dat cho READY -> FULFILLED, COMMIT
           Loi o 4/5: ROLLBACK + goi bu catalog release cac ban da checkout.
        6. Publish loan.created.
        """
        reader_id = data.reader_id
        eligibility = await self.up.reader.eligibility(actor, reader_id)
        if not eligibility["eligible"]:
            reason = eligibility.get("reason") or "card_invalid"
            raise AppError(409, "card_invalid", _INELIGIBLE.get(reason, "The khong hop le"))

        debt = await self.up.billing.outstanding(actor, reader_id)
        if debt["has_outstanding"]:
            raise AppError(
                409,
                "outstanding_fines",
                f"Ban doc con no phat {debt['outstanding_amount']} - thanh toan truoc khi muon",
            )

        policy = await self._policy_for(eligibility["reader_type"])

        # Khoa theo ban doc: hai quay cung cho mot nguoi muon thi xep hang, khong
        # cung vuot qua buoc dem so cuon.
        if not await self.loans.lock_reader(reader_id):
            raise AppError(409, "reader_busy", "Ban doc dang duoc xu ly o quay khac, thu lai")
        checked_out: list[int] = []
        try:
            open_items = await self.loans.count_open_items(reader_id)
            if open_items + len(data.copy_ids) > policy["max_loan_items"]:
                raise AppError(
                    409,
                    "loan_limit_reached",
                    f"Dang muon {open_items} cuon, toi da {policy['max_loan_items']} "
                    f"(chinh sach {policy['reader_type']})",
                )

            fulfilled: list[int] = []
            for copy_id in data.copy_ids:
                # Ban dang giu cho chinh ban doc nay thi duoc muon ban RESERVED.
                held = await self.reservations.ready_for(reader_id, copy_id)
                await self.up.catalog.checkout(actor, copy_id, allow_reserved=held is not None)
                checked_out.append(copy_id)
                if held is not None:
                    fulfilled.append(held["id"])

            loan_id = await self._write_loan(actor, data, eligibility, policy, fulfilled)
        except BaseException:
            await self.db.rollback()
            await self._compensate(actor, checked_out)
            raise
        finally:
            await self.loans.unlock_reader(reader_id)

        loan = await self.get(actor, loan_id)
        await self.bus.publish(
            LOAN_CREATED,
            {
                "loan_id": loan.id,
                "reader_id": reader_id,
                "items": [
                    {"loan_item_id": i.id, "copy_id": i.copy_id, "due_date": i.due_date.isoformat()}
                    for i in loan.items
                ],
            },
        )
        return loan

    async def _write_loan(
        self,
        actor: CurrentUser,
        data: LoanCreate,
        eligibility: dict,
        policy: Row,
        fulfilled: list[int],
    ) -> int:
        loan_date = today()
        due = loan_date + timedelta(days=policy["loan_period_days"])
        try:
            loan_id = await self.loans.insert_loan(
                reader_id=data.reader_id,
                library_card_id=eligibility["card_id"],
                policy_id=policy["id"],
                staff_id=actor.id,
                loan_date=loan_date,
                notes=data.notes,
            )
            for copy_id in data.copy_ids:
                await self.loans.insert_item(loan_id=loan_id, copy_id=copy_id, due_date=due)
            for reservation_id in fulfilled:
                await self.reservations.transition(
                    reservation_id,
                    to_status=ReservationStatus.FULFILLED,
                    from_statuses=(ReservationStatus.READY,),
                )
        except IntegrityError as exc:
            if violates(exc, "ux_items_open_copy"):
                raise AppError(
                    409, "copy_not_available", "Ban sao dang nam trong mot phieu chua tra"
                ) from None
            raise
        await self.db.commit()
        return loan_id

    async def _compensate(self, actor: CurrentUser, copy_ids: list[int]) -> None:
        """Buoc bu: tra ve ke cac ban da checkout ma phieu khong ghi duoc."""
        for copy_id in copy_ids:
            try:
                await self.up.catalog.release(actor, copy_id)
            except Exception:
                # Khong de loi bu che mat loi goc. Ban sao ket o ON_LOAN: thu thu
                # dua ve ke bang POST /copies/{id}/release.
                logger.exception("Buoc bu that bai: ban sao %s van ON_LOAN", copy_id)

    # ======================================================================
    # Tra
    # ======================================================================

    async def return_copy(self, actor: CurrentUser, data: ReturnIn) -> ReturnOut:
        """Nhan tra mot ban sao (quet ma vach).

        1. Khoa dong loan_items chua tra cua ban sao (FOR UPDATE OF li): hai quay
           cung nhan tra mot cuon thi quay sau cho, roi khong con dong nao -> 404.
        2. Sach tra con tot: tim nguoi dat som nhat dang cho dau sach (khoa dong).
        3. catalog checkin: ON_LOAN -> AVAILABLE / DAMAGED / LOST, hoac RESERVED
           neu giu cho. Goi TRUOC moi lenh ghi - xem chu thich ben duoi.
        4. UPDATE loan_items, tinh lai loans.status, reservation -> READY. COMMIT.
        5. Publish loan.returned (+ loan.returned_late, loan.item_lost) de billing
           tu lap phat.
        """
        item = await self.loans.open_item_by_copy(data.copy_id)
        if item is None:
            raise AppError(404, "no_open_loan", "Ban sao nay khong nam trong phieu muon nao")

        copy = await self.up.catalog.get_copy(actor, data.copy_id)
        returned_at = now()
        as_of = returned_at.date()

        waiting: Row | None = None
        if data.condition == ReturnCondition.GOOD:
            waiting = await self.reservations.oldest_pending(copy["book_id"])

        # Catalog TRUOC moi lenh ghi cua circulation. UPDATE reservations SET
        # copy_id = ... kiem khoa ngoai toi book_copies nen giu khoa S tren dong
        # ban sao toi luc commit; neu ghi truoc roi moi goi catalog, catalog
        # cap nhat dong ban sao phai cho circulation, circulation cho catalog tra
        # loi -> treo toi timeout. Catalog tu choi thi chua ghi gi, chi rollback.
        try:
            await self.up.catalog.checkin(
                actor, data.copy_id, condition=data.condition, hold=waiting is not None
            )
        except BaseException:
            await self.db.rollback()
            raise

        held_for: int | None = None
        try:
            await self.loans.mark_returned(
                item["id"], returned_at=returned_at, condition=data.condition, notes=data.notes
            )
            await self.loans.refresh_loan_status(item["loan_id"])
            if waiting is not None:
                expires = returned_at + timedelta(days=settings.HOLD_DAYS)
                await self.reservations.set_ready(
                    waiting["id"], copy_id=data.copy_id, expires_at=expires
                )
                held_for = waiting["id"]
            await self.db.commit()
        except BaseException:
            await self.db.rollback()
            # Kho da doi ma phieu khong ghi duoc: dua ban sao ve lai ON_LOAN cho
            # khop phieu (chi lam duoc khi vua ve ke / dang giu cho).
            if data.condition == ReturnCondition.GOOD:
                try:
                    await self.up.catalog.checkout(actor, data.copy_id, allow_reserved=True)
                except Exception:
                    logger.exception("Buoc bu checkin that bai: ban sao %s", data.copy_id)
            raise

        days_late = max(0, (as_of - item["due_date"]).days)
        overdue_fine = Decimal(days_late) * Decimal(item["fine_per_day"])
        lost_fine = ZERO
        if data.condition == ReturnCondition.LOST:
            lost_fine = Decimal(copy.get("price") or 0)

        updated = await self.loans.get_item(item["id"])
        loan = await self.loans.get_loan(item["loan_id"])
        assert updated is not None and loan is not None

        await self._publish_return(item, copy, data, days_late, overdue_fine, lost_fine)
        return ReturnOut(
            item=item_out(updated, as_of),
            loan_status=LoanStatus(loan["status"]),
            days_late=days_late,
            overdue_fine=overdue_fine,
            lost_fine=lost_fine,
            held_for_reservation_id=held_for,
        )

    async def _publish_return(
        self,
        item: Row,
        copy: dict,
        data: ReturnIn,
        days_late: int,
        overdue_fine: Decimal,
        lost_fine: Decimal,
    ) -> None:
        base = {
            "loan_item_id": item["id"],
            "loan_id": item["loan_id"],
            "reader_id": item["reader_id"],
            "copy_id": data.copy_id,
            "book_id": copy["book_id"],
        }
        await self.bus.publish(
            LOAN_RETURNED, {**base, "condition": data.condition, "days_late": days_late}
        )
        if overdue_fine > 0:
            await self.bus.publish(
                LOAN_RETURNED_LATE,
                {
                    **base,
                    "days_late": days_late,
                    "fine_per_day": str(item["fine_per_day"]),
                    "amount": str(overdue_fine),
                },
            )
        if lost_fine > 0:
            await self.bus.publish(LOAN_ITEM_LOST, {**base, "amount": str(lost_fine)})

    # ======================================================================
    # Gia han
    # ======================================================================

    async def renew(self, actor: CurrentUser, item_id: int) -> RenewOut:
        """Gia han mot cuon: chua tra, chua qua han, con luot, khong ai dang cho."""
        item = await self.loans.get_item(item_id, for_update=True)
        if item is None:
            raise AppError(404, "not_found", "Khong tim thay luot muon")
        as_of = today()
        if item["returned_at"] is not None:
            raise AppError(409, "renew_not_allowed", "Sach da tra")
        if item["due_date"] < as_of:
            raise AppError(409, "renew_not_allowed", "Sach da qua han - tra sach va nop phat truoc")
        if item["renewal_count"] >= item["max_renewals"]:
            raise AppError(
                409,
                "renew_not_allowed",
                f"Da gia han {item['renewal_count']}/{item['max_renewals']} lan",
            )
        copy = await self.up.catalog.get_copy(actor, item["copy_id"])
        if await self.reservations.count_pending_of_book(copy["book_id"]) > 0:
            raise AppError(409, "renew_not_allowed", "Co ban doc khac dang dat cho dau sach nay")

        old_due = item["due_date"]
        new_due = old_due + timedelta(days=item["renewal_period_days"])
        if not await self.loans.extend_due(item_id, old_due=old_due, new_due=new_due):
            await self.db.rollback()
            raise AppError(409, "conflict", "Luot muon vua bi thay doi, thu lai")
        renewal_id = await self.loans.insert_renewal(
            item_id=item_id, old_due=old_due, new_due=new_due, staff_id=actor.id
        )
        await self.db.commit()

        updated = await self.loans.get_item(item_id)
        renewal = next(r for r in await self.loans.renewals_of(item_id) if r["id"] == renewal_id)
        assert updated is not None
        return RenewOut(
            item=item_out(updated, as_of),
            renewal=RenewalOut.model_validate(renewal),
            renewals_left=item["max_renewals"] - updated["renewal_count"],
        )

    # ======================================================================
    # Xem
    # ======================================================================

    async def search(
        self,
        actor: CurrentUser,
        params: PageParams,
        *,
        reader_id: int | None,
        status: LoanStatus | None,
        overdue_only: bool,
    ) -> Page[LoanOut]:
        if not actor.is_staff:
            if reader_id is not None and reader_id != actor.reader_id:
                raise AppError(403, "forbidden", "Chi xem duoc phieu muon cua chinh minh")
            if actor.reader_id is None:
                return Page.build([], 0, params)
            reader_id = actor.reader_id
        as_of = today()
        rows, total = await self.loans.search_loans(
            reader_id=reader_id,
            status=status,
            overdue_only=overdue_only,
            today=as_of,
            offset=params.offset,
            limit=params.limit,
        )
        items = await self.loans.items_of(row["id"] for row in rows)
        loans = [self._loan_out(row, items[row["id"]]) for row in rows]
        return Page.build(loans, total, params)

    async def get(self, actor: CurrentUser, loan_id: int) -> LoanOut:
        row = await self.loans.get_loan(loan_id)
        # Phieu cua nguoi khac tra 404 nhu khong ton tai.
        if row is None or (not actor.is_staff and row["reader_id"] != actor.reader_id):
            raise AppError(404, "not_found", "Khong tim thay phieu muon")
        items = await self.loans.items_of([loan_id])
        return self._loan_out(row, items[loan_id])

    # --- Noi bo --------------------------------------------------------------

    async def _policy_for(self, reader_type: str) -> Row:
        policy = await self.policies.for_reader_type(reader_type)
        if policy is None:
            raise AppError(
                409, "no_policy", f"Chua co chinh sach muon dang ap dung cho {reader_type}"
            )
        return policy

    @staticmethod
    def _loan_out(row: Row, items: list[Row]) -> LoanOut:
        as_of = today()
        return LoanOut.model_validate({**row, "items": [item_out(i, as_of) for i in items]})
