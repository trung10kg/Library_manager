"""Ho so ban doc, the thu vien, tu cach muon sach, the PDF.

Router mount o goc (khong prefix con): prefix /api/readers cua service da la
ten tai nguyen.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.v1.deps import AnyUser, CardServiceDep, ReaderServiceDep, StaffUser
from app.schemas.reader import (
    CardIssueIn,
    CardOut,
    CardRenewIn,
    CardStatusIn,
    EligibilityOut,
    ReaderCreate,
    ReaderDetailOut,
    ReaderOut,
    ReaderType,
    ReaderUpdate,
)
from common.pagination import Page, PageParams

router = APIRouter(tags=["readers"])


# --- Ban doc -------------------------------------------------------------------


@router.get("", response_model=Page[ReaderOut], summary="Tim ban doc (thu thu)")
async def search_readers(
    user: StaffUser,
    service: ReaderServiceDep,
    params: Annotated[PageParams, Depends()],
    q: Annotated[
        str | None,
        Query(max_length=100, description="Ten, SDT, email, CCCD hoac so the"),
    ] = None,
    reader_type: ReaderType | None = None,
    has_valid_card: bool | None = None,
) -> Page[ReaderOut]:
    return await service.search(
        params, q=q.strip() if q else None, reader_type=reader_type, has_valid_card=has_valid_card
    )


@router.get("/me", response_model=ReaderDetailOut, summary="Ho so ban doc cua toi (READER)")
async def my_profile(user: AnyUser, service: ReaderServiceDep) -> ReaderDetailOut:
    return await service.me(user)


@router.get(
    "/{reader_id}",
    response_model=ReaderDetailOut,
    summary="Chi tiet ban doc kem moi the (thu thu, hoac chinh ban doc do)",
)
async def get_reader(reader_id: int, user: AnyUser, service: ReaderServiceDep) -> ReaderDetailOut:
    return await service.get(user, reader_id)


@router.post(
    "",
    response_model=ReaderDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Lap ho so ban doc (thu thu)",
)
async def create_reader(
    body: ReaderCreate, user: StaffUser, service: ReaderServiceDep
) -> ReaderDetailOut:
    return await service.create(body)


@router.patch("/{reader_id}", response_model=ReaderDetailOut, summary="Sua ho so (thu thu)")
async def update_reader(
    reader_id: int, body: ReaderUpdate, user: StaffUser, service: ReaderServiceDep
) -> ReaderDetailOut:
    return await service.update(reader_id, body)


# --- Hop dong voi circulation-service ------------------------------------------


@router.get(
    "/{reader_id}/eligibility",
    response_model=EligibilityOut,
    summary="Ban doc co duoc muon khong - circulation goi truoc khi cho muon",
)
async def reader_eligibility(
    reader_id: int, user: AnyUser, service: ReaderServiceDep
) -> EligibilityOut:
    return await service.eligibility(user, reader_id)


# --- The PDF -------------------------------------------------------------------


@router.get(
    "/{reader_id}/card.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "File PDF the"}},
    summary="Xuat the thu vien ra PDF (thu thu, hoac chinh ban doc do)",
)
async def reader_card_pdf(reader_id: int, user: AnyUser, service: ReaderServiceDep) -> Response:
    content, filename = await service.card_pdf(user, reader_id)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


# --- The thu vien --------------------------------------------------------------


@router.get(
    "/{reader_id}/cards",
    response_model=list[CardOut],
    summary="Moi the cua ban doc, moi nhat truoc (thu thu, hoac chinh ban doc do)",
)
async def list_cards(reader_id: int, user: AnyUser, service: CardServiceDep) -> list[CardOut]:
    return await service.list(user, reader_id)


@router.post(
    "/{reader_id}/cards",
    response_model=CardOut,
    status_code=status.HTTP_201_CREATED,
    summary="Cap the moi - toi da mot the ACTIVE moi ban doc (thu thu)",
)
async def issue_card(
    reader_id: int, user: StaffUser, service: CardServiceDep, body: CardIssueIn | None = None
) -> CardOut:
    return await service.issue(reader_id, body or CardIssueIn())


@router.post(
    "/cards/{card_id}/renew",
    response_model=CardOut,
    summary="Gia han the ACTIVE hoac EXPIRED (thu thu)",
)
async def renew_card(
    card_id: int, user: StaffUser, service: CardServiceDep, body: CardRenewIn | None = None
) -> CardOut:
    return await service.renew(card_id, body or CardRenewIn())


@router.post(
    "/cards/{card_id}/status",
    response_model=CardOut,
    summary="Khoa / mo khoa / bao mat the (thu thu)",
)
async def set_card_status(
    card_id: int, body: CardStatusIn, user: StaffUser, service: CardServiceDep
) -> CardOut:
    return await service.set_status(card_id, body)
