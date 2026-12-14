from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import AnyUser, LoanServiceDep, StaffUser
from app.schemas.circulation import LoanCreate, LoanOut, LoanStatus, RenewOut, ReturnIn, ReturnOut
from common.pagination import Page, PageParams

router = APIRouter(tags=["loans"])


@router.post(
    "/loans",
    response_model=LoanOut,
    status_code=status.HTTP_201_CREATED,
    summary="Cho muon: kiem the, kiem no, kiem gioi han, checkout tung ban (thu thu)",
)
async def borrow(body: LoanCreate, user: StaffUser, service: LoanServiceDep) -> LoanOut:
    return await service.borrow(user, body)


@router.get(
    "/loans",
    response_model=Page[LoanOut],
    summary="Danh sach phieu muon (READER chi thay cua minh)",
)
async def list_loans(
    user: AnyUser,
    service: LoanServiceDep,
    params: Annotated[PageParams, Depends()],
    reader_id: Annotated[int | None, Query(gt=0)] = None,
    status_: Annotated[LoanStatus | None, Query(alias="status")] = None,
    overdue_only: bool = False,
) -> Page[LoanOut]:
    return await service.search(
        user, params, reader_id=reader_id, status=status_, overdue_only=overdue_only
    )


@router.get("/loans/{loan_id}", response_model=LoanOut, summary="Chi tiet phieu muon")
async def get_loan(loan_id: int, user: AnyUser, service: LoanServiceDep) -> LoanOut:
    return await service.get(user, loan_id)


@router.post(
    "/returns",
    response_model=ReturnOut,
    summary="Nhan tra theo ban sao (quet ma vach); tre / mat -> billing tu lap phat (thu thu)",
)
async def return_copy(body: ReturnIn, user: StaffUser, service: LoanServiceDep) -> ReturnOut:
    return await service.return_copy(user, body)


@router.post(
    "/loan-items/{item_id}/renew",
    response_model=RenewOut,
    summary="Gia han mot cuon (thu thu)",
)
async def renew(item_id: int, user: StaffUser, service: LoanServiceDep) -> RenewOut:
    return await service.renew(user, item_id)
