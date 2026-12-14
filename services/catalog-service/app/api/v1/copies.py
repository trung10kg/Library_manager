"""Ban sao vat ly.

Bon endpoint checkout / checkin / hold / release la hop dong cho
circulation-service: circulation goi kem token thu thu (forward header
Authorization), moi cai la mot cau UPDATE nguyen tu tren trang thai cu.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.deps import CopyServiceDep, StaffUser
from app.schemas.catalog import CheckinIn, CheckoutIn, CopyOut, CopyStatus, CopyStatusIn, CopyUpdate
from common.pagination import Page, PageParams

router = APIRouter(prefix="/copies", tags=["copies"])


@router.get("", response_model=Page[CopyOut], summary="Tim ban sao - quet ma vach (thu thu)")
async def search_copies(
    user: StaffUser,
    service: CopyServiceDep,
    params: Annotated[PageParams, Depends()],
    barcode: Annotated[str | None, Query(max_length=50)] = None,
    status_: Annotated[CopyStatus | None, Query(alias="status")] = None,
    shelf_id: Annotated[int | None, Query(gt=0)] = None,
    book_id: Annotated[int | None, Query(gt=0)] = None,
) -> Page[CopyOut]:
    return await service.search(
        params,
        book_id=book_id,
        barcode=barcode.strip() if barcode else None,
        status=status_,
        shelf_id=shelf_id,
    )


@router.get("/{copy_id}", response_model=CopyOut, summary="Chi tiet ban sao (thu thu)")
async def get_copy(copy_id: int, user: StaffUser, service: CopyServiceDep) -> CopyOut:
    return await service.get(copy_id)


@router.patch(
    "/{copy_id}", response_model=CopyOut, summary="Doi ke, gia, ghi chu tinh trang (thu thu)"
)
async def update_copy(
    copy_id: int, body: CopyUpdate, user: StaffUser, service: CopyServiceDep
) -> CopyOut:
    return await service.update(copy_id, body)


@router.post(
    "/{copy_id}/status",
    response_model=CopyOut,
    summary="Bao hong / bao mat / thanh ly / sua xong (thu thu). Khong dung cho ban dang muon",
)
async def set_copy_status(
    copy_id: int, body: CopyStatusIn, user: StaffUser, service: CopyServiceDep
) -> CopyOut:
    return await service.set_status(copy_id, body)


# --- Hop dong voi circulation-service ------------------------------------------


@router.post(
    "/{copy_id}/checkout",
    response_model=CopyOut,
    summary="Cho muon: AVAILABLE -> ON_LOAN, nguyen tu (circulation goi)",
)
async def checkout_copy(
    copy_id: int, user: StaffUser, service: CopyServiceDep, body: CheckoutIn | None = None
) -> CopyOut:
    return await service.checkout(copy_id, allow_reserved=bool(body and body.allow_reserved))


@router.post(
    "/{copy_id}/checkin",
    response_model=CopyOut,
    summary="Nhan tra: ON_LOAN -> AVAILABLE/DAMAGED/LOST hoac RESERVED (circulation goi)",
)
async def checkin_copy(
    copy_id: int, user: StaffUser, service: CopyServiceDep, body: CheckinIn | None = None
) -> CopyOut:
    return await service.checkin(copy_id, body or CheckinIn())


@router.post(
    "/{copy_id}/hold",
    response_model=CopyOut,
    summary="Giu cho nguoi dat: AVAILABLE -> RESERVED (circulation goi)",
)
async def hold_copy(copy_id: int, user: StaffUser, service: CopyServiceDep) -> CopyOut:
    return await service.hold(copy_id)


@router.post(
    "/{copy_id}/release",
    response_model=CopyOut,
    summary="Tra ve ke: ON_LOAN/RESERVED -> AVAILABLE - buoc bu, het han giu cho (circulation goi)",
)
async def release_copy(copy_id: int, user: StaffUser, service: CopyServiceDep) -> CopyOut:
    return await service.release(copy_id)
