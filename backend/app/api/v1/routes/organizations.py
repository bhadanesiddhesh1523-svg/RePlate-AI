import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.core.rate_limit import rate_limit_upload_user
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationMemberAddRequest,
    OrganizationMemberResponse,
    OrganizationResponse,
    OrganizationUpdateRequest,
    VerificationDocumentCreateRequest,
    VerificationDocumentResponse,
)
from app.services.org_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def create_organization(
    payload: OrganizationCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await OrganizationService(session).create_organization(user, payload)


@router.get("/me", response_model=list[OrganizationResponse])
async def list_my_organizations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[OrganizationResponse]:
    return await OrganizationService(session).list_my_organizations(user)


@router.get("/{org_id}", response_model=OrganizationResponse)
async def get_organization(
    org_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await OrganizationService(session).get_organization(org_id, user)


@router.patch(
    "/{org_id}",
    response_model=OrganizationResponse,
    dependencies=[Depends(require_csrf)],
)
async def update_organization(
    org_id: uuid.UUID,
    payload: OrganizationUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await OrganizationService(session).update_organization(org_id, user, payload)


@router.post(
    "/{org_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def add_organization_member(
    org_id: uuid.UUID,
    payload: OrganizationMemberAddRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationMemberResponse:
    return await OrganizationService(session).add_member(org_id, user, payload)


@router.post(
    "/{org_id}/verification-documents",
    response_model=VerificationDocumentResponse,
    status_code=201,
    dependencies=[Depends(require_csrf), Depends(rate_limit_upload_user)],
)
async def register_verification_document(
    org_id: uuid.UUID,
    payload: VerificationDocumentCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> VerificationDocumentResponse:
    return await OrganizationService(session).add_verification_document(org_id, user, payload)


@router.post(
    "/{org_id}/submit-verification",
    response_model=OrganizationResponse,
    dependencies=[Depends(require_csrf)],
)
async def submit_verification(
    org_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await OrganizationService(session).submit_verification(org_id, user)
