from __future__ import annotations

from collections.abc import Collection
from typing import NoReturn

from sqlalchemy.exc import IntegrityError

from app.repositories.book_repo import BookRepository
from app.repositories.copy_repo import CopyRepository
from app.schemas.catalog import (
    CheckinIn,
    CopyCreate,
    CopyOut,
    CopyStatus,
    CopyStatusIn,
    CopyUpdate,
    ManualCopyStatus,
    ReturnCondition,
)
from common.errors import AppError
from common.pagination import Page, PageParams
from common.patch import patch_values
from common.sql import SqlDb, violates

S = CopyStatus

# Thu thu doi tay: trang thai dich -> cac trang thai duoc phep di toi no.
# ON_LOAN / RESERVED khong bao gio nam o day - chi circulation doi qua
# checkout/checkin/hold/release.
_MANUAL_FROM: dict[ManualCopyStatus, tuple[CopyStatus, ...]] = {
    ManualCopyStatus.AVAILABLE: (S.DAMAGED, S.LOST),  # da sua xong / tim thay
    ManualCopyStatus.DAMAGED: (S.AVAILABLE,),
    ManualCopyStatus.LOST: (S.AVAILABLE, S.DAMAGED),
    ManualCopyStatus.WITHDRAWN: (S.AVAILABLE, S.DAMAGED, S.LOST),  # thanh ly
}

_CHECKIN_TO = {
    ReturnCondition.GOOD: S.AVAILABLE,
    ReturnCondition.DAMAGED: S.DAMAGED,
    ReturnCondition.LOST: S.LOST,
}


class CopyService:
    """Ban sao vat ly: nhap kho, sua, doi trang thai.

    Moi lan doi trang thai la MOT cau UPDATE co dieu kien tren trang thai cu
    (xem CopyRepository.transition) - khong doc roi moi ghi - nen hai thu thu
    thao tac cung luc tren mot cuon thi dung mot nguoi thanh cong.
    """

    def __init__(self, db: SqlDb) -> None:
        self.db = db
        self.copies = CopyRepository(db)
        self.books = BookRepository(db)

    # --- Doc -----------------------------------------------------------------

    async def search(
        self,
        params: PageParams,
        *,
        book_id: int | None,
        barcode: str | None,
        status: CopyStatus | None,
        shelf_id: int | None,
    ) -> Page[CopyOut]:
        rows, total = await self.copies.search(
            book_id=book_id,
            barcode=barcode,
            status=status,
            shelf_id=shelf_id,
            offset=params.offset,
            limit=params.limit,
        )
        return Page.build([CopyOut.model_validate(r) for r in rows], total, params)

    async def list_for_book(
        self, book_id: int, params: PageParams, status: CopyStatus | None
    ) -> Page[CopyOut]:
        if not await self.books.exists(book_id):
            raise AppError(404, "not_found", "Khong tim thay dau sach")
        return await self.search(
            params, book_id=book_id, barcode=None, status=status, shelf_id=None
        )

    async def get(self, copy_id: int) -> CopyOut:
        row = await self.copies.get(copy_id)
        if row is None:
            raise AppError(404, "not_found", "Khong tim thay ban sao")
        return CopyOut.model_validate(row)

    # --- Nhap kho / sua (thu thu) --------------------------------------------

    async def create(self, book_id: int, data: CopyCreate) -> CopyOut:
        try:
            copy_id = await self.copies.insert(
                book_id=book_id,
                barcode=data.barcode,
                shelf_id=data.shelf_id,
                condition_note=data.condition_note,
                acquired_date=data.acquired_date,
                price=data.price,
            )
        except IntegrityError as exc:
            await self._write_failed(exc)
        await self.db.commit()
        return await self.get(copy_id)

    async def update(self, copy_id: int, data: CopyUpdate) -> CopyOut:
        values = patch_values(data)
        if values:
            try:
                found = await self.copies.update(copy_id, values)
            except IntegrityError as exc:
                await self._write_failed(exc)
            if not found:
                raise AppError(404, "not_found", "Khong tim thay ban sao")
            await self.db.commit()
        return await self.get(copy_id)

    async def set_status(self, copy_id: int, data: CopyStatusIn) -> CopyOut:
        """Bao hong, bao mat, thanh ly, sua xong / tim thay."""
        await self._transition(
            copy_id,
            to=data.status,
            from_=_MANUAL_FROM[data.status],
            note=data.note,
            conflict=("invalid_status_transition", f"Khong chuyen duoc sang {data.status}"),
            manual=True,
        )
        return await self.get(copy_id)

    # --- Luu thong: circulation goi (token thu thu duoc forward) ------------

    async def checkout(self, copy_id: int, *, allow_reserved: bool) -> CopyOut:
        """Cho muon: AVAILABLE (hoac RESERVED neu dang giu cho dung nguoi) -> ON_LOAN."""
        from_ = (S.AVAILABLE, S.RESERVED) if allow_reserved else (S.AVAILABLE,)
        await self._transition(
            copy_id,
            to=S.ON_LOAN,
            from_=from_,
            conflict=("copy_not_available", "Ban sao khong con san de cho muon"),
        )
        return await self.get(copy_id)

    async def checkin(self, copy_id: int, data: CheckinIn) -> CopyOut:
        """Nhan tra: ON_LOAN -> AVAILABLE / DAMAGED / LOST, hoac RESERVED neu giu cho."""
        to = S.RESERVED if data.hold else _CHECKIN_TO[data.condition]
        await self._transition(
            copy_id,
            to=to,
            from_=(S.ON_LOAN,),
            conflict=("copy_not_on_loan", "Ban sao khong o trang thai dang cho muon"),
        )
        return await self.get(copy_id)

    async def hold(self, copy_id: int) -> CopyOut:
        """Giu cho nguoi dat: AVAILABLE -> RESERVED."""
        await self._transition(
            copy_id,
            to=S.RESERVED,
            from_=(S.AVAILABLE,),
            conflict=("copy_not_available", "Ban sao khong con san de giu cho"),
        )
        return await self.get(copy_id)

    async def release(self, copy_id: int) -> CopyOut:
        """Tra ve ke: ON_LOAN / RESERVED -> AVAILABLE.

        Dung cho buoc bu (compensating action) khi circulation tao phieu that
        bai sau checkout, va khi het han giu cho.
        """
        await self._transition(
            copy_id,
            to=S.AVAILABLE,
            from_=(S.ON_LOAN, S.RESERVED),
            conflict=("copy_not_in_circulation", "Ban sao khong dang duoc muon hay giu cho"),
        )
        return await self.get(copy_id)

    # --- Noi bo --------------------------------------------------------------

    async def _transition(
        self,
        copy_id: int,
        *,
        to: str,
        from_: Collection[str],
        conflict: tuple[str, str],
        note: str | None = None,
        manual: bool = False,
    ) -> None:
        if await self.copies.transition(copy_id, to_status=to, from_statuses=from_, note=note):
            await self.db.commit()
            return
        # Khong doi duoc: phan biet "khong co" voi "sai trang thai".
        current = await self.copies.status_of(copy_id)
        await self.db.rollback()
        if current is None:
            raise AppError(404, "not_found", "Khong tim thay ban sao")
        if manual and current in (S.ON_LOAN, S.RESERVED):
            raise AppError(
                409,
                "copy_in_circulation",
                f"Ban sao dang {current}, hay xu ly qua nghiep vu muon tra",
            )
        code, detail = conflict
        raise AppError(409, code, f"{detail} (hien tai: {current})")

    async def _write_failed(self, exc: IntegrityError) -> NoReturn:
        await self.db.rollback()
        if violates(exc, "ux_copies_barcode"):
            raise AppError(409, "barcode_taken", "Ma vach da ton tai") from None
        if violates(exc, "fk_copies_book"):
            raise AppError(404, "book_not_found", "Khong tim thay dau sach") from None
        if violates(exc, "fk_copies_shelf"):
            raise AppError(404, "shelf_not_found", "Khong tim thay ke") from None
        raise exc
