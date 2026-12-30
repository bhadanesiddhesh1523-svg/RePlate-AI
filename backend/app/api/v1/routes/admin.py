import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_admin, require_csrf
from app.core.errors import AppError
from app.core.pagination import decode_cursor, encode_cursor
from app.db.session import get_db_session
from app.models.identity import User
from app.models.operations import AppConfig
from app.policies.escalation import (
    ALLOWED_CONFIG_KEYS,
    DEFAULT_ESCALATION_POLICY,
    merge_escalation_policy,
)
from app.repositories.audit_repo import AuditRepository
from app.schemas.admin import (
    AdminDecisionRequest,
    AdminReviewQueueResponse,
    AuditLogResponse,
)
from app.schemas.organization import OrganizationResponse, VolunteerProfileResponse
from app.schemas.phase9 import (
    AppConfigResponse,
    AppConfigUpdateRequest,
    IncidentResolveRequest,
    IncidentResponse,
)
from app.services.admin_service import AdminService
from app.services.incident_service import IncidentService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/review-queue", response_model=AdminReviewQueueResponse)
async def get_review_queue(
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> AdminReviewQueueResponse:
    return await AdminService(session).get_review_queue()


@router.post(
    "/organizations/{org_id}/approve",
    response_model=OrganizationResponse,
    dependencies=[Depends(require_csrf)],
)
async def approve_organization(
    org_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await AdminService(session).transition_organization(
        org_id=org_id,
        target_status="approved",
        admin_user=admin_user,
        note=payload.note if payload else None,
    )


@router.post(
    "/organizations/{org_id}/reject",
    response_model=OrganizationResponse,
    dependencies=[Depends(require_csrf)],
)
async def reject_organization(
    org_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await AdminService(session).transition_organization(
        org_id=org_id,
        target_status="rejected",
        admin_user=admin_user,
        note=payload.note if payload else None,
    )


@router.post(
    "/organizations/{org_id}/suspend",
    response_model=OrganizationResponse,
    dependencies=[Depends(require_csrf)],
)
async def suspend_organization(
    org_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    return await AdminService(session).transition_organization(
        org_id=org_id,
        target_status="suspended",
        admin_user=admin_user,
        note=payload.note if payload else None,
    )


@router.post(
    "/volunteers/{user_id}/approve",
    response_model=VolunteerProfileResponse,
    dependencies=[Depends(require_csrf)],
)
async def approve_volunteer(
    user_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> VolunteerProfileResponse:
    return await AdminService(session).transition_volunteer(
        user_id=user_id,
        target_status="approved",
        admin_user=admin_user,
        note=payload.note if payload else None,
    )


@router.post(
    "/volunteers/{user_id}/reject",
    response_model=VolunteerProfileResponse,
    dependencies=[Depends(require_csrf)],
)
async def reject_volunteer(
    user_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> VolunteerProfileResponse:
    return await AdminService(session).transition_volunteer(
        user_id=user_id,
        target_status="rejected",
        admin_user=admin_user,
        note=payload.note if payload else None,
    )


@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    response: Response,
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=256),
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> list[AuditLogResponse]:
    decoded = decode_cursor(cursor) if cursor else None
    rows = await AdminService(session).list_audit_logs(limit=limit, cursor=decoded)
    if len(rows) == limit:
        last = rows[-1]
        response.headers["X-Next-Cursor"] = encode_cursor(last.created_at, last.id)
    return rows


@router.get("/incidents", response_model=list[IncidentResponse])
async def list_incidents(
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[IncidentResponse]:
    return await IncidentService(session).list_incidents(limit=limit)


@router.patch(
    "/incidents/{incident_id}",
    response_model=IncidentResponse,
    dependencies=[Depends(require_csrf)],
)
async def resolve_incident(
    incident_id: uuid.UUID,
    payload: IncidentResolveRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> IncidentResponse:
    return await IncidentService(session).resolve_incident(
        incident_id=incident_id,
        admin_user=admin_user,
        payload=payload,
    )


@router.get("/config/{key}", response_model=AppConfigResponse)
async def get_app_config(
    key: str,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AppConfigResponse:
    if key not in ALLOWED_CONFIG_KEYS:
        raise AppError(
            code="INVALID_CONFIG_KEY",
            message=f"Unknown configuration key '{key}'.",
            status_code=422,
        )
    cfg = await session.get(AppConfig, key)
    if cfg is None:
        default_val: dict[str, object] = (
            dict(DEFAULT_ESCALATION_POLICY) if key == "escalation_policy" else {}
        )
        return AppConfigResponse(
            key=key,
            value=default_val,
            version=1,
            updated_at=datetime.now(UTC),
        )
    return AppConfigResponse(
        key=cfg.key,
        value=cfg.value,
        version=cfg.version,
        updated_at=cfg.updated_at,
    )


@router.put(
    "/config/{key}",
    response_model=AppConfigResponse,
    dependencies=[Depends(require_csrf)],
)
async def update_app_config(
    key: str,
    payload: AppConfigUpdateRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AppConfigResponse:
    if key not in ALLOWED_CONFIG_KEYS:
        raise AppError(
            code="INVALID_CONFIG_KEY",
            message=f"Unknown configuration key '{key}'.",
            status_code=422,
        )
    now = datetime.now(UTC)
    new_val: dict[str, object] = (
        dict(merge_escalation_policy(payload.value))
        if key == "escalation_policy"
        else dict(payload.value)
    )
    cfg = await session.get(AppConfig, key)
    if cfg is None:
        cfg = AppConfig(
            key=key,
            value=new_val,
            version=1,
            updated_by=admin_user.id,
            updated_at=now,
        )
        session.add(cfg)
    else:
        cfg.value = new_val
        cfg.version += 1
        cfg.updated_by = admin_user.id
        cfg.updated_at = now

    await AuditRepository(session).record(
        actor_id=admin_user.id,
        entity_type="app_config",
        entity_id=uuid.uuid5(uuid.NAMESPACE_DNS, f"config:{key}"),
        action="config_updated",
        after={"key": key, "version": cfg.version, "value": new_val},
    )
    await session.commit()
    await session.refresh(cfg)
    return AppConfigResponse(
        key=cfg.key,
        value=cfg.value,
        version=cfg.version,
        updated_at=cfg.updated_at,
    )
