import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.identity import Consent, User
from app.models.organization import (
    Organization,
    OrganizationDocument,
    OrganizationMember,
    VolunteerProfile,
)
from app.policies.location import round_coarse_coord
from app.policies.verification import (
    can_transition_org_status,
    validate_verification_document,
)
from app.repositories.audit_repo import AuditRepository
from app.repositories.org_repo import OrganizationRepository
from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationMemberAddRequest,
    OrganizationMemberResponse,
    OrganizationResponse,
    OrganizationUpdateRequest,
    VerificationDocumentCreateRequest,
    VerificationDocumentResponse,
    VolunteerProfileResponse,
    VolunteerProfileUpsertRequest,
)


def _to_org_response(org: Organization) -> OrganizationResponse:
    return OrganizationResponse(
        id=org.id,
        type=org.type,
        donor_kind=org.donor_kind,
        legal_name=org.legal_name,
        display_name=org.display_name,
        address_line=org.address_line,
        city=org.city,
        state=org.state,
        postal_code=org.postal_code,
        public_lat=org.public_lat,
        public_lon=org.public_lon,
        contact_phone=org.contact_phone,
        verification_status=org.verification_status,
        verified_at=org.verified_at,
        created_at=org.created_at,
    )


class OrganizationService:
    """Organization onboarding, membership, verification, and volunteer profile use-cases."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = OrganizationRepository(session)
        self.audit = AuditRepository(session)

    async def create_organization(
        self, user: User, payload: OrganizationCreateRequest
    ) -> OrganizationResponse:
        if payload.type == "donor" and not payload.donor_kind:
            raise AppError(
                code="DONOR_KIND_REQUIRED",
                message="Donor organizations must specify donor_kind.",
                status_code=422,
            )

        has_coords = payload.lat is not None or payload.lon is not None
        if has_coords and (payload.lat is None or payload.lon is None):
            raise AppError(
                code="INCOMPLETE_COORDINATES",
                message="Provide both latitude and longitude together.",
                status_code=422,
            )
        if has_coords and not payload.location_consent:
            raise AppError(
                code="LOCATION_CONSENT_REQUIRED",
                message="Explicit location consent is required before storing coordinates.",
                status_code=422,
            )

        public_lat = round_coarse_coord(payload.lat) if payload.lat is not None else None
        public_lon = round_coarse_coord(payload.lon) if payload.lon is not None else None

        org = Organization(
            type=payload.type,
            donor_kind=payload.donor_kind if payload.type == "donor" else None,
            legal_name=payload.legal_name.strip(),
            display_name=payload.display_name.strip(),
            address_line=payload.address_line.strip(),
            city=payload.city.strip(),
            state=payload.state.strip(),
            postal_code=payload.postal_code.strip(),
            contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
            lat=payload.lat,
            lon=payload.lon,
            public_lat=public_lat,
            public_lon=public_lon,
            verification_status="draft",
        )
        self.session.add(org)
        await self.session.flush()

        member = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            membership_role="owner",
            active=True,
        )
        self.session.add(member)
        if has_coords:
            self.session.add(
                Consent(user_id=user.id, consent_type="location", version="1.0")
            )
        await self.audit.record(
            actor_id=user.id,
            entity_type="organization",
            entity_id=org.id,
            action="created",
            before=None,
            after={"type": org.type, "verification_status": org.verification_status},
        )
        await self.session.commit()
        await self.session.refresh(org)
        return _to_org_response(org)

    async def list_my_organizations(self, user: User) -> list[OrganizationResponse]:
        orgs = await self.repo.list_user_organizations(user.id)
        return [_to_org_response(org) for org in orgs]

    async def _require_org_access(
        self,
        org_id: uuid.UUID,
        user: User,
        allowed_roles: tuple[str, ...] | None = None,
    ) -> Organization:
        org = await self.repo.get_by_id(org_id)
        if org is None:
            raise AppError(code="ORG_NOT_FOUND", message="Organization not found.", status_code=404)
        if user.is_platform_admin:
            return org
        member = await self.repo.get_member(org_id, user.id)
        if member is None:
            raise AppError(
                code="FORBIDDEN_ORG_MEMBERSHIP",
                message="You do not belong to this organization.",
                status_code=403,
            )
        if allowed_roles and member.membership_role not in allowed_roles:
            raise AppError(
                code="FORBIDDEN_ORG_ROLE",
                message="Insufficient organization role for this action.",
                status_code=403,
            )
        return org

    async def get_organization(self, org_id: uuid.UUID, user: User) -> OrganizationResponse:
        org = await self._require_org_access(org_id, user)
        return _to_org_response(org)

    async def update_organization(
        self, org_id: uuid.UUID, user: User, payload: OrganizationUpdateRequest
    ) -> OrganizationResponse:
        org = await self._require_org_access(org_id, user, allowed_roles=("owner", "manager"))
        has_coords = payload.lat is not None or payload.lon is not None
        if has_coords and (payload.lat is None or payload.lon is None):
            raise AppError(
                code="INCOMPLETE_COORDINATES",
                message="Provide both latitude and longitude together.",
                status_code=422,
            )
        if has_coords and not payload.location_consent:
            raise AppError(
                code="LOCATION_CONSENT_REQUIRED",
                message="Explicit location consent is required before storing coordinates.",
                status_code=422,
            )
        before = {
            "display_name": org.display_name,
            "city": org.city,
            "address_updated": False,
            "contact_updated": False,
            "coords_updated": False,
        }
        for field in (
            "display_name",
            "address_line",
            "city",
            "state",
            "postal_code",
            "contact_phone",
        ):
            val = getattr(payload, field)
            if val is not None:
                trimmed = val.strip()
                if field == "contact_phone":
                    setattr(org, field, trimmed or None)
                elif trimmed:
                    setattr(org, field, trimmed)
        coords_updated = payload.lat is not None and payload.lon is not None
        if coords_updated and payload.lat is not None and payload.lon is not None:
            org.lat = payload.lat
            org.lon = payload.lon
            org.public_lat = round_coarse_coord(payload.lat)
            org.public_lon = round_coarse_coord(payload.lon)
            self.session.add(
                Consent(user_id=user.id, consent_type="location", version="1.0")
            )

        await self.audit.record(
            actor_id=user.id,
            entity_type="organization",
            entity_id=org.id,
            action="updated",
            before=before,
            after={
                "display_name": org.display_name,
                "city": org.city,
                "address_updated": payload.address_line is not None
                or payload.postal_code is not None,
                "contact_updated": payload.contact_phone is not None,
                "coords_updated": coords_updated,
            },
        )
        await self.session.commit()
        await self.session.refresh(org)
        return _to_org_response(org)

    async def add_member(
        self, org_id: uuid.UUID, user: User, payload: OrganizationMemberAddRequest
    ) -> OrganizationMemberResponse:
        await self._require_org_access(org_id, user, allowed_roles=("owner",))
        target_user = await self.repo.get_user_by_email(payload.email)
        if target_user is None:
            raise AppError(
                code="TARGET_USER_NOT_FOUND",
                message="User must sign in at least once before being added to an organization.",
                status_code=404,
            )
        existing = await self.repo.get_member(org_id, target_user.id)
        if existing is not None:
            raise AppError(
                code="MEMBER_ALREADY_EXISTS",
                message="User is already an active member of this organization.",
                status_code=409,
            )

        member = OrganizationMember(
            organization_id=org_id,
            user_id=target_user.id,
            membership_role=payload.membership_role,
            active=True,
        )
        self.session.add(member)
        await self.audit.record(
            actor_id=user.id,
            entity_type="organization_member",
            entity_id=org_id,
            action="member_added",
            after={"target_user_id": str(target_user.id), "role": payload.membership_role},
        )
        await self.session.commit()
        await self.session.refresh(member)
        return OrganizationMemberResponse(
            id=member.id,
            organization_id=member.organization_id,
            user_id=member.user_id,
            membership_role=member.membership_role,
            active=member.active,
        )

    async def add_verification_document(
        self, org_id: uuid.UUID, user: User, payload: VerificationDocumentCreateRequest
    ) -> VerificationDocumentResponse:
        await self._require_org_access(org_id, user, allowed_roles=("owner", "manager"))
        ok, error_msg = validate_verification_document(payload.content_type, payload.size_bytes)
        if not ok:
            raise AppError(
                code="INVALID_DOCUMENT",
                message=error_msg or "Invalid document.",
                status_code=422,
            )

        storage_key = f"org-verification/{org_id}/{uuid.uuid4()}"
        doc = OrganizationDocument(
            organization_id=org_id,
            document_type=payload.document_type.strip(),
            storage_key=storage_key,
            content_type=payload.content_type,
            size_bytes=payload.size_bytes,
            review_status="pending",
        )
        self.session.add(doc)
        await self.audit.record(
            actor_id=user.id,
            entity_type="organization_document",
            entity_id=org_id,
            action="document_registered",
            after={"document_type": doc.document_type, "content_type": doc.content_type},
        )
        await self.session.commit()
        await self.session.refresh(doc)
        settings = get_settings()
        return VerificationDocumentResponse(
            id=doc.id,
            organization_id=doc.organization_id,
            document_type=doc.document_type,
            storage_key=doc.storage_key,
            content_type=doc.content_type,
            size_bytes=doc.size_bytes,
            review_status=doc.review_status,
            storage_configured=bool(settings.OBJECT_STORAGE_PROVIDER),
            created_at=doc.created_at,
        )

    async def submit_verification(self, org_id: uuid.UUID, user: User) -> OrganizationResponse:
        org = await self._require_org_access(org_id, user, allowed_roles=("owner", "manager"))
        if not can_transition_org_status(org.verification_status, "submitted"):
            raise AppError(
                code="INVALID_ORG_TRANSITION",
                message=f"Cannot submit organization from status '{org.verification_status}'.",
                status_code=409,
            )
        docs = await self.repo.list_documents(org_id)
        if not docs:
            raise AppError(
                code="VERIFICATION_DOCUMENTS_REQUIRED",
                message="Upload at least one verification document before submitting.",
                status_code=422,
            )

        before_status = org.verification_status
        org.verification_status = "submitted"
        await self.audit.record(
            actor_id=user.id,
            entity_type="organization",
            entity_id=org.id,
            action="verification_submitted",
            before={"verification_status": before_status},
            after={"verification_status": "submitted"},
        )
        await self.session.commit()
        await self.session.refresh(org)
        return _to_org_response(org)

    async def get_my_volunteer_profile(self, user: User) -> VolunteerProfileResponse | None:
        profile = await self.session.get(VolunteerProfile, user.id)
        if profile is None:
            return None
        return VolunteerProfileResponse(
            user_id=profile.user_id,
            service_radius_km=profile.service_radius_km,
            has_vehicle=profile.has_vehicle,
            coarse_lat=profile.coarse_lat,
            coarse_lon=profile.coarse_lon,
            availability=profile.availability,
            verification_status=profile.verification_status,
        )

    async def upsert_my_volunteer_profile(
        self, user: User, payload: VolunteerProfileUpsertRequest
    ) -> VolunteerProfileResponse:
        has_coords = payload.coarse_lat is not None or payload.coarse_lon is not None
        if has_coords and (payload.coarse_lat is None or payload.coarse_lon is None):
            raise AppError(
                code="INCOMPLETE_COORDINATES",
                message="Provide both coarse latitude and longitude together.",
                status_code=422,
            )
        if has_coords and not payload.location_consent:
            raise AppError(
                code="LOCATION_CONSENT_REQUIRED",
                message="Explicit location consent is required before storing coordinates.",
                status_code=422,
            )
        profile = await self.session.get(VolunteerProfile, user.id)
        coarse_lat = (
            round_coarse_coord(payload.coarse_lat) if payload.coarse_lat is not None else None
        )
        coarse_lon = (
            round_coarse_coord(payload.coarse_lon) if payload.coarse_lon is not None else None
        )
        if has_coords:
            self.session.add(
                Consent(user_id=user.id, consent_type="location", version="1.0")
            )
        if profile is None:
            profile = VolunteerProfile(
                user_id=user.id,
                service_radius_km=payload.service_radius_km,
                has_vehicle=payload.has_vehicle,
                coarse_lat=coarse_lat,
                coarse_lon=coarse_lon,
                availability=payload.availability,
                verification_status="pending",
            )
            self.session.add(profile)
            action = "volunteer_profile_created"
        else:
            profile.service_radius_km = payload.service_radius_km
            profile.has_vehicle = payload.has_vehicle
            profile.coarse_lat = coarse_lat
            profile.coarse_lon = coarse_lon
            profile.availability = payload.availability
            action = "volunteer_profile_updated"

        await self.audit.record(
            actor_id=user.id,
            entity_type="volunteer_profile",
            entity_id=user.id,
            action=action,
            after={"verification_status": profile.verification_status},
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
