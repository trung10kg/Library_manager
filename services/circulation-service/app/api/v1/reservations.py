from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import (
    AdminUser,
    AnyUser,
    PolicyServiceDep,
    ReportServiceDep,
    ReservationServiceDep,
    StaffUser,
)
from app.schemas.circulation import (
    ExpireResult,
    OverduePage,
    PolicyOut,
    PolicyUpdate,
    ReservationCreate,
    ReservationOut,
    ReservationStatus,
)
from common.pagination import Page, PageParams

router = APIRouter()

# --- Dat cho ---------------------------------------------------------------------


@router.post(
    "/reservations",
    response_model=ReservationOut,
    status_code=status.HTTP_201_CREATED,
    tags=["reservations"],
    summary="Dat cho dau sach het tren ke (READER cho minh, thu thu dat ho)",
)
async def create_reservation(
    body: ReservationCreate, user: AnyUser, service: ReservationServiceDep
) -> ReservationOut:
    return await service.create(user, body)


@router.get(
    "/reservations",
    response_model=Page[ReservationOut],
    tags=["reservations"],
    summary="Danh sach dat cho (READER chi thay cua minh)",
)
async def list_reservations(
    user: AnyUser,
    service: ReservationServiceDep,
    params: Annotated[PageParams, Depends()],
    reader_id: Annotated[int | None, Query(gt=0)] = None,
    book_id: Annotated[int | None, Query(gt=0)] = None,
    status_: Annotated[ReservationStatus | None, Query(alias="status")] = None,
) -> Page[ReservationOut]:
    return await service.search(user, params, reader_id=reader_id, book_id=book_id, status=status_)


@router.get("/reservations/{reservation_id}", response_model=ReservationOut, tags=["reservations"])
async def get_reservation(
    reservation_id: int, user: AnyUser, service: ReservationServiceDep
) -> ReservationOut:
    return await service.get(user, reservation_id)


@router.post(
    "/reservations/{reservation_id}/cancel",
    response_model=ReservationOut,
    tags=["reservations"],
    summary="Huy dat cho (READER huy luot PENDING cua minh; READY chi thu thu)",
)
async def cancel_reservation(
    reservation_id: int, user: AnyUser, service: ReservationServiceDep
) -> ReservationOut:
    return await service.cancel(user, reservation_id)


@router.post(
    "/reservations/expire",
    response_model=ExpireResult,
    tags=["reservations"],
    summary="Quet luot giu sach qua han: EXPIRED, ban sao cho nguoi ke tiep / ve ke (thu thu)",
)
async def expire_reservations(user: StaffUser, service: ReservationServiceDep) -> ExpireResult:
    return await service.expire_overdue(user)


# --- Chinh sach muon ---------------------------------------------------------------


@router.get(
    "/policies",
    response_model=list[PolicyOut],
    tags=["policies"],
    summary="Noi quy muon theo loai ban doc (da dang nhap)",
)
async def list_policies(user: AnyUser, service: PolicyServiceDep) -> list[PolicyOut]:
    return await service.all()


@router.patch(
    "/policies/{policy_id}",
    response_model=PolicyOut,
    tags=["policies"],
    summary="Sua noi quy - chi anh huong phieu muon moi (ADMIN)",
)
async def update_policy(
    policy_id: int, body: PolicyUpdate, user: AdminUser, service: PolicyServiceDep
) -> PolicyOut:
    return await service.update(policy_id, body)


# --- Bao cao -----------------------------------------------------------------------


@router.get(
    "/reports/overdue",
    response_model=OverduePage,
    tags=["reports"],
    summary="Bao cao sach qua han, kem tien phat uoc tinh (thu thu)",
)
async def overdue_report(
    user: StaffUser,
    service: ReportServiceDep,
    params: Annotated[PageParams, Depends()],
    reader_id: Annotated[int | None, Query(gt=0)] = None,
    min_days: Annotated[int, Query(ge=1, description="Qua han it nhat bay nhieu ngay")] = 1,
) -> OverduePage:
    return await service.overdue(params, reader_id=reader_id, min_days=min_days)
