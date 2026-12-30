import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.identity import User
from app.models.organization import VolunteerProfile
from app.policies.verification import (
    can_transition_org_status,
    can_transition_volunteer_status,
)
from app.repositories.audit_repo import AuditRepository
from app.repositories.org_repo import OrganizationRepository
from app.schemas.admin import AdminReviewQueueResponse, AuditLogResponse
from app.schemas.organization import OrganizationResponse, VolunteerProfileResponse
from app.services.org_service import _to_org_response


class AdminService:
    """Admin verification review queue and audit log use-cases."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.org_repo = OrganizationRepository(session)
        self.audit = AuditRepository(session)

    async def get_review_queue(self) -> AdminReviewQueueResponse:
        orgs = await self.org_repo.list_submitted_organizations()
        vols = await self.org_repo.list_pending_volunteers()
        return AdminReviewQueueResponse(
            organizations=[_to_org_response(o) for o in orgs],
            volunteers=[
                VolunteerProfileResponse(
                    user_id=v.user_id,
                    service_radius_km=v.service_radius_km,
                    has_vehicle=v.has_vehicle,
                    coarse_lat=v.coarse_lat,
                    coarse_lon=v.coarse_lon,
                    availability=v.availability,
                    verification_status=v.verification_status,
                )
                for v in vols
            ],
        )

    async def transition_organization(
        self,
        *,
        org_id: uuid.UUID,
        target_status: str,
        admin_user: User,
        note: str | None = None,
    ) -> OrganizationResponse:
        from sqlalchemy import select

        from app.models.organization import Organization

        org = (
            await self.session.execute(
                select(Organization)
                .where(Organization.id == org_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if org is None:
            raise AppError(code="ORG_NOT_FOUND", message="Organization not found.", status_code=404)
        if not can_transition_org_status(org.verification_status, target_status):
            raise AppError(
                code="INVALID_ORG_TRANSITION",
                message=(
                    f"Cannot transition organization from '{org.verification_status}' "
                    f"to '{target_status}'."
                ),
                status_code=409,
            )

        before_status = org.verification_status
        org.verification_status = target_status
        if target_status == "approved":
            org.verified_at = datetime.now(UTC)
            org.verified_by = admin_user.id

        await self.audit.record(
            actor_id=admin_user.id,
            entity_type="organization",
            entity_id=org.id,
            action=f"verification_{target_status}",
            before={"verification_status": before_status},
            after={"verification_status": target_status, "note": note},
        )
        await self.session.commit()
        await self.session.refresh(org)
        return _to_org_response(org)

    async def transition_volunteer(
        self,
        *,
        user_id: uuid.UUID,
        target_status: str,
        admin_user: User,
        note: str | None = None,
    ) -> VolunteerProfileResponse:
        from sqlalchemy import select

        profile = (
            await self.session.execute(
                select(VolunteerProfile)
                .where(VolunteerProfile.user_id == user_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if profile is None:
            raise AppError(
                code="VOLUNTEER_PROFILE_NOT_FOUND",
                message="Volunteer profile not found.",
                status_code=404,
            )
        if not can_transition_volunteer_status(profile.verification_status, target_status):
            raise AppError(
                code="INVALID_VOLUNTEER_TRANSITION",
                message=(
                    f"Cannot transition volunteer from '{profile.verification_status}' "
                    f"to '{target_status}'."
                ),
                status_code=409,
            )

        before_status = profile.verification_status
        profile.verification_status = target_status
        await self.audit.record(
            actor_id=admin_user.id,
            entity_type="volunteer_profile",
            entity_id=profile.user_id,
            action=f"volunteer_{target_status}",
            before={"verification_status": before_status},
            after={"verification_status": target_status, "note": note},
        )
        await self.session.commit()
        await self.session.refresh(profile)
        return VolunteerProfileResponse(
            user_id=profile.user_id,
            service_radius_km=profile.service_radius_km,
            has_vehicle=profile.has_vehicle,
            coarse_lat=profile.coarse_lat,
            coarse_lon=profile.coarse_lon,
            availability=profile.availability,
            verification_status=profile.verification_status,
        )

    async def list_audit_logs(
        self,
        limit: int = 50,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[AuditLogResponse]:
        logs = await self.audit.list_recent(limit=limit, cursor=cursor)
        return [
            AuditLogResponse(
                id=entry.id,
                actor_id=entry.actor_id,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                action=entry.action,
                before=entry.before,
                after=entry.after,
                request_id=entry.request_id,
                created_at=entry.created_at,
            )
            for entry in logs
        ]
