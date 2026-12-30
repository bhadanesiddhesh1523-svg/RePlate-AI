import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.core.pagination import decode_cursor, encode_cursor
from app.core.rate_limit import rate_limit_upload_user
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.donation import (
    DonationCreateRequest,
    DonationResponse,
    DonationTransitionRequest,
    DonationUpdateRequest,
    FoodImageCreateRequest,
    FoodImageResponse,
    FoodImageScanRequest,
    FoodImageScanResponse,
)
from app.schemas.phase9 import AlternateNgoSuggestion
from app.services.donation_service import DonationService
from app.services.escalation_service import EscalationService

router = APIRouter(prefix="/donations", tags=["donations"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "",
    response_model=DonationResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def create_donation_draft(
    payload: DonationCreateRequest,
    user: CurrentUser,
    session: DbSession,
) -> DonationResponse:
    return await DonationService(session).create_draft(user, payload)


@router.get("", response_model=list[DonationResponse])
async def browse_donations(
    response: Response,
    user: CurrentUser,
    session: DbSession,
    status: Annotated[str | None, Query()] = "published",
    diet_type: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    donor_org_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    requestable_only: Annotated[bool, Query()] = False,
    near_lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    near_lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
    radius_km: Annotated[float | None, Query(gt=0, le=500)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> list[DonationResponse]:
    decoded = decode_cursor(cursor) if cursor else None
    rows = await DonationService(session).list_donations(
        user=user,
        status=status,
        diet_type=diet_type,
        category=category,
        donor_org_id=donor_org_id,
        query_text=q,
        requestable_only=requestable_only,
        near_lat=near_lat,
        near_lon=near_lon,
        radius_km=radius_km,
        limit=limit,
        cursor=decoded,
    )
    if len(rows) == limit and near_lat is None and near_lon is None:
        last = rows[-1]
        response.headers["X-Next-Cursor"] = encode_cursor(last.pickup_end_at, last.id)
    return rows


@router.get("/{listing_id}", response_model=DonationResponse)
async def get_donation_detail(
    listing_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DonationResponse:
    return await DonationService(session).get_donation(listing_id, user)


@router.patch(
    "/{listing_id}",
    response_model=DonationResponse,
    dependencies=[Depends(require_csrf)],
)
async def update_donation(
    listing_id: uuid.UUID,
    payload: DonationUpdateRequest,
    user: CurrentUser,
    session: DbSession,
) -> DonationResponse:
    return await DonationService(session).update_listing(listing_id, user, payload)


@router.post(
    "/{listing_id}/publish",
    response_model=DonationResponse,
    dependencies=[Depends(require_csrf)],
)
async def publish_donation(
    listing_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DonationResponse:
    return await DonationService(session).publish_listing(listing_id, user)


@router.post(
    "/{listing_id}/close",
    response_model=DonationResponse,
    dependencies=[Depends(require_csrf)],
)
async def close_donation(
    listing_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    payload: DonationTransitionRequest | None = None,
) -> DonationResponse:
    return await DonationService(session).transition_listing(
        listing_id, "closed", user, reason=payload.reason if payload else None
    )


@router.post(
    "/{listing_id}/cancel",
    response_model=DonationResponse,
    dependencies=[Depends(require_csrf)],
)
async def cancel_donation(
    listing_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    payload: DonationTransitionRequest | None = None,
) -> DonationResponse:
    return await DonationService(session).transition_listing(
        listing_id, "cancelled", user, reason=payload.reason if payload else None
    )


@router.post(
    "/{listing_id}/images",
    response_model=FoodImageResponse,
    status_code=201,
    dependencies=[Depends(require_csrf), Depends(rate_limit_upload_user)],
)
async def register_donation_image(
    listing_id: uuid.UUID,
    payload: FoodImageCreateRequest,
    user: CurrentUser,
    session: DbSession,
) -> FoodImageResponse:
    return await DonationService(session).register_image(listing_id, user, payload)


@router.post(
    "/{listing_id}/images/{image_id}/verify-upload",
    response_model=FoodImageScanResponse,
    dependencies=[Depends(require_csrf), Depends(rate_limit_upload_user)],
)
async def verify_donation_image_upload(
    listing_id: uuid.UUID,
    image_id: uuid.UUID,
    payload: FoodImageScanRequest,
    user: CurrentUser,
    session: DbSession,
) -> FoodImageScanResponse:
    return await DonationService(session).verify_uploaded_image(
        listing_id, image_id, user, payload
    )


@router.get("/{listing_id}/alternate-ngos", response_model=list[AlternateNgoSuggestion])
async def get_alternate_ngos(
    listing_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> list[AlternateNgoSuggestion]:
    svc = DonationService(session)
    listing = await svc.repo.get_listing(listing_id)
    if listing is None:
        from app.core.errors import AppError

        raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
    donor_org = await svc._require_approved_donor_member(listing.donor_org_id, user)
    safety = await svc.repo.get_safety_record(listing.id)
    return await EscalationService(session).suggest_alternate_ngos(
        listing=listing, donor_org=donor_org, safety=safety
    )
