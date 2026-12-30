import secrets
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.identity import User
from app.models.listing import FoodImage, FoodListing, FoodSafetyRecord
from app.models.organization import Organization
from app.policies.listings import (
    MAX_FOOD_IMAGE_BYTES,
    MAX_IMAGES_PER_LISTING,
    can_transition_listing_status,
    compute_fulfilment_status,
    compute_urgency_level,
    ensure_utc,
    is_listing_requestable,
    validate_food_image,
    validate_listing_deadlines,
)
from app.policies.upload_security import scan_uploaded_bytes
from app.repositories.audit_repo import AuditRepository
from app.repositories.donation_repo import DonationRepository
from app.schemas.donation import (
    DonationCreateRequest,
    DonationResponse,
    DonationSafetySummary,
    DonationUpdateRequest,
    FoodImageCreateRequest,
    FoodImageResponse,
    FoodImageScanRequest,
    FoodImageScanResponse,
)
from app.services.storage_service import generate_presigned_put

_IMAGE_EXT_BY_MIME = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


def _generate_ticket_code() -> str:
    return f"RB-{secrets.token_hex(3).upper()}"


def _to_image_response(img: FoodImage, storage_configured: bool) -> FoodImageResponse:
    return FoodImageResponse(
        id=img.id,
        listing_id=img.listing_id,
        storage_key=img.storage_key,
        content_type=img.content_type,
        size_bytes=img.size_bytes,
        storage_configured=storage_configured,
        created_at=img.created_at,
    )


def _to_donation_response(
    listing: FoodListing,
    org: Organization,
    safety: FoodSafetyRecord | None,
    *,
    reveal_exact_address: bool,
    now: datetime,
    images: list[FoodImage] | None = None,
    storage_configured: bool = False,
    distance_km: float | None = None,
) -> DonationResponse:
    qty_total = Decimal(str(listing.quantity_total))
    qty_avail = Decimal(str(listing.quantity_available))
    return DonationResponse(
        id=listing.id,
        ticket_code=listing.ticket_code,
        donor_org_id=listing.donor_org_id,
        donor_name=org.display_name,
        title=listing.title,
        description=listing.description,
        category=listing.category,
        diet_type=listing.diet_type,
        quantity_total=qty_total,
        quantity_available=qty_avail,
        unit=listing.unit,
        prepared_at=listing.prepared_at,
        declared_last_consumption_at=listing.declared_last_consumption_at,
        pickup_start_at=listing.pickup_start_at,
        pickup_end_at=listing.pickup_end_at,
        storage_notes=listing.storage_notes,
        lifecycle_status=listing.lifecycle_status,
        fulfilment_status=compute_fulfilment_status(
            quantity_total=qty_total, quantity_available=qty_avail
        ),
        urgency_level=compute_urgency_level(
            now=now,
            pickup_start_at=listing.pickup_start_at,
            pickup_end_at=listing.pickup_end_at,
            lifecycle_status=listing.lifecycle_status,
        ),
        is_requestable=is_listing_requestable(
            lifecycle_status=listing.lifecycle_status,
            pickup_end_at=listing.pickup_end_at,
            quantity_available=qty_avail,
            now=now,
        ),
        area_label=f"{org.city}, {org.state}",
        public_lat=org.public_lat,
        public_lon=org.public_lon,
        distance_km=distance_km,
        exact_address=(
            f"{org.address_line}, {org.city}, {org.state} {org.postal_code}"
            if reveal_exact_address
            else None
        ),
        contact_phone=org.contact_phone if reveal_exact_address else None,
        safety=(
            DonationSafetySummary(
                food_source=safety.food_source,
                allergens=safety.allergens,
                allergens_known=safety.allergens_known,
                storage_condition=safety.storage_condition,
                handling_declaration=safety.handling_declaration,
                is_packaged=safety.is_packaged,
                package_label_notes=safety.package_label_notes,
                declaration_accepted_at=safety.declaration_accepted_at,
            )
            if safety
            else None
        ),
        images=[_to_image_response(img, storage_configured) for img in (images or [])],
        server_time=now,
        created_at=listing.created_at,
    )


class DonationService:
    """Donor listing lifecycle, food safety declarations, and role-scoped projections."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = DonationRepository(session)
        self.audit = AuditRepository(session)

    async def _require_approved_donor_member(
        self, org_id: uuid.UUID, user: User
    ) -> Organization:
        org = await self.repo.get_org(org_id)
        if org is None or org.type != "donor":
            raise AppError(
                code="DONOR_ORG_NOT_FOUND",
                message="Donor organization not found.",
                status_code=404,
            )
        if org.verification_status != "approved":
            raise AppError(
                code="ORG_NOT_APPROVED",
                message="Donor organization must be approved before creating listings.",
                status_code=403,
            )
        if not user.is_platform_admin:
            member = await self.repo.get_active_member(org_id, user.id)
            if member is None:
                raise AppError(
                    code="FORBIDDEN_ORG_MEMBERSHIP",
                    message="Active donor organization membership required.",
                    status_code=403,
                )
        return org

    async def create_draft(
        self, user: User, payload: DonationCreateRequest
    ) -> DonationResponse:
        org = await self._require_approved_donor_member(payload.donor_org_id, user)
        settings = get_settings()
        now = datetime.now(UTC)

        prepared_at = ensure_utc(payload.prepared_at)
        pickup_start_at = ensure_utc(payload.pickup_start_at)
        pickup_end_at = ensure_utc(payload.pickup_end_at)
        declared_last_consumption_at = ensure_utc(payload.declared_last_consumption_at)

        ok, err = validate_listing_deadlines(
            now=now,
            prepared_at=prepared_at,
            pickup_start_at=pickup_start_at,
            pickup_end_at=pickup_end_at,
            declared_last_consumption_at=declared_last_consumption_at,
            transit_buffer_minutes=settings.TRANSIT_BUFFER_MINUTES,
        )
        if not ok:
            raise AppError(
                code="INVALID_DEADLINE", message=err or "Invalid dates.", status_code=422
            )

        listing = FoodListing(
            ticket_code=_generate_ticket_code(),
            donor_org_id=org.id,
            created_by=user.id,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            category=payload.category.strip(),
            diet_type=payload.diet_type.strip(),
            quantity_total=float(payload.quantity_total),
            quantity_available=float(payload.quantity_total),
            unit=payload.unit.strip(),
            prepared_at=prepared_at,
            declared_last_consumption_at=declared_last_consumption_at,
            pickup_start_at=pickup_start_at,
            pickup_end_at=pickup_end_at,
            storage_notes=payload.storage_notes.strip() if payload.storage_notes else None,
            lifecycle_status="draft",
        )
        self.session.add(listing)
        await self.session.flush()

        safety = FoodSafetyRecord(
            listing_id=listing.id,
            food_source=payload.safety.food_source.strip(),
            preparation_at=prepared_at,
            last_consumption_at=declared_last_consumption_at,
            allergens=payload.safety.allergens,
            allergens_known=payload.safety.allergens_known,
            storage_condition=payload.safety.storage_condition.strip(),
            handling_declaration=payload.safety.handling_declaration,
            is_packaged=payload.safety.is_packaged,
            package_label_notes=payload.safety.package_label_notes,
            declaration_accepted_at=now if payload.safety.handling_declaration else None,
            declared_by=user.id,
        )
        self.session.add(safety)
        await self.repo.record_status_history(
            listing_id=listing.id,
            from_status=None,
            to_status="draft",
            actor_id=user.id,
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="food_listing",
            entity_id=listing.id,
            action="draft_created",
            after={"ticket_code": listing.ticket_code, "lifecycle_status": "draft"},
        )
        await self.session.commit()
        await self.session.refresh(listing)
        await self.session.refresh(safety)
        return _to_donation_response(
            listing,
            org,
            safety,
            reveal_exact_address=True,
            now=datetime.now(UTC),
            storage_configured=bool(settings.OBJECT_STORAGE_PROVIDER),
        )

    async def update_listing(
        self, listing_id: uuid.UUID, user: User, payload: DonationUpdateRequest
    ) -> DonationResponse:
        listing = await self.repo.get_listing_for_update(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        org = await self._require_approved_donor_member(listing.donor_org_id, user)
        if listing.lifecycle_status not in ("draft", "published"):
            raise AppError(
                code="LISTING_NOT_EDITABLE",
                message="Closed, cancelled, or expired listings cannot be edited.",
                status_code=409,
            )

        is_published = listing.lifecycle_status == "published"
        if is_published:
            locked_updates = (
                payload.category is not None,
                payload.diet_type is not None,
                payload.quantity_total is not None,
                payload.unit is not None,
                payload.prepared_at is not None,
                payload.pickup_start_at is not None,
                payload.declared_last_consumption_at is not None,
            )
            if any(locked_updates):
                raise AppError(
                    code="LISTING_FIELD_LOCKED_AFTER_PUBLISH",
                    message=(
                        "Quantity, diet, category, preparation time, and consumption "
                        "deadline cannot be changed after publishing."
                    ),
                    status_code=409,
                )
            if payload.safety is not None and not payload.safety.handling_declaration:
                raise AppError(
                    code="DECLARATION_REQUIRED",
                    message="Handling declaration cannot be withdrawn on a published listing.",
                    status_code=422,
                )

        now = datetime.now(UTC)
        settings = get_settings()

        if payload.title is not None:
            listing.title = payload.title.strip()
        if payload.description is not None:
            listing.description = payload.description.strip() or None
        if payload.storage_notes is not None:
            listing.storage_notes = payload.storage_notes.strip() or None

        if not is_published:
            if payload.category is not None:
                listing.category = payload.category.strip()
            if payload.diet_type is not None:
                listing.diet_type = payload.diet_type.strip()
            if payload.quantity_total is not None:
                listing.quantity_total = float(payload.quantity_total)
                listing.quantity_available = float(payload.quantity_total)
            if payload.unit is not None:
                listing.unit = payload.unit.strip()
            if payload.prepared_at is not None:
                listing.prepared_at = ensure_utc(payload.prepared_at)
            if payload.pickup_start_at is not None:
                listing.pickup_start_at = ensure_utc(payload.pickup_start_at)
            if payload.declared_last_consumption_at is not None:
                listing.declared_last_consumption_at = ensure_utc(
                    payload.declared_last_consumption_at
                )

        if payload.pickup_end_at is not None:
            listing.pickup_end_at = ensure_utc(payload.pickup_end_at)

        if any(
            x is not None
            for x in (
                payload.prepared_at,
                payload.pickup_start_at,
                payload.pickup_end_at,
                payload.declared_last_consumption_at,
            )
        ):
            ok, err = validate_listing_deadlines(
                now=now,
                prepared_at=listing.prepared_at,
                pickup_start_at=listing.pickup_start_at,
                pickup_end_at=listing.pickup_end_at,
                declared_last_consumption_at=listing.declared_last_consumption_at,
                transit_buffer_minutes=settings.TRANSIT_BUFFER_MINUTES,
            )
            if not ok:
                raise AppError(
                    code="INVALID_DEADLINE", message=err or "Invalid dates.", status_code=422
                )

        safety = await self.repo.get_safety_record(listing.id)
        if safety is not None:
            safety.preparation_at = listing.prepared_at
            safety.last_consumption_at = listing.declared_last_consumption_at
            if payload.safety is not None:
                safety.food_source = payload.safety.food_source.strip()
                safety.allergens = payload.safety.allergens
                safety.allergens_known = payload.safety.allergens_known
                safety.storage_condition = payload.safety.storage_condition.strip()
                safety.handling_declaration = payload.safety.handling_declaration
                safety.is_packaged = payload.safety.is_packaged
                safety.package_label_notes = payload.safety.package_label_notes
                if payload.safety.handling_declaration:
                    if safety.declaration_accepted_at is None:
                        safety.declaration_accepted_at = now
                else:
                    safety.declaration_accepted_at = None

        await self.audit.record(
            actor_id=user.id,
            entity_type="food_listing",
            entity_id=listing.id,
            action="updated",
            after={"lifecycle_status": listing.lifecycle_status},
        )
        await self.session.commit()
        await self.session.refresh(listing)
        images = await self.repo.list_images(listing.id)
        return _to_donation_response(
            listing,
            org,
            safety,
            reveal_exact_address=True,
            now=datetime.now(UTC),
            images=images,
            storage_configured=bool(settings.OBJECT_STORAGE_PROVIDER),
        )

    async def publish_listing(self, listing_id: uuid.UUID, user: User) -> DonationResponse:
        listing = await self.repo.get_listing_for_update(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        org = await self._require_approved_donor_member(listing.donor_org_id, user)
        if not can_transition_listing_status(listing.lifecycle_status, "published"):
            raise AppError(
                code="INVALID_LISTING_TRANSITION",
                message=f"Cannot publish listing from '{listing.lifecycle_status}'.",
                status_code=409,
            )

        safety = await self.repo.get_safety_record(listing.id)
        if (
            safety is None
            or not safety.handling_declaration
            or safety.declaration_accepted_at is None
        ):
            raise AppError(
                code="DECLARATION_REQUIRED",
                message="Donor handling declaration must be accepted before publishing.",
                status_code=422,
            )

        now = datetime.now(UTC)
        settings = get_settings()
        ok, err = validate_listing_deadlines(
            now=now,
            prepared_at=listing.prepared_at,
            pickup_start_at=listing.pickup_start_at,
            pickup_end_at=listing.pickup_end_at,
            declared_last_consumption_at=listing.declared_last_consumption_at,
            transit_buffer_minutes=settings.TRANSIT_BUFFER_MINUTES,
        )
        if not ok:
            raise AppError(
                code="INVALID_DEADLINE", message=err or "Invalid deadline.", status_code=422
            )

        before = listing.lifecycle_status
        listing.lifecycle_status = "published"
        listing.published_at = now
        await self.repo.record_status_history(
            listing_id=listing.id,
            from_status=before,
            to_status="published",
            actor_id=user.id,
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="food_listing",
            entity_id=listing.id,
            action="published",
            before={"lifecycle_status": before},
            after={"lifecycle_status": "published"},
        )
        await self.session.commit()
        await self.session.refresh(listing)
        images = await self.repo.list_images(listing.id)
        return _to_donation_response(
            listing,
            org,
            safety,
            reveal_exact_address=True,
            now=datetime.now(UTC),
            images=images,
            storage_configured=bool(settings.OBJECT_STORAGE_PROVIDER),
        )

    async def transition_listing(
        self, listing_id: uuid.UUID, target_status: str, user: User, reason: str | None = None
    ) -> DonationResponse:
        listing = await self.repo.get_listing_for_update(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        org = await self._require_approved_donor_member(listing.donor_org_id, user)
        if not can_transition_listing_status(listing.lifecycle_status, target_status):
            raise AppError(
                code="INVALID_LISTING_TRANSITION",
                message=(
                    f"Cannot transition listing from '{listing.lifecycle_status}' "
                    f"to '{target_status}'."
                ),
                status_code=409,
            )

        now = datetime.now(UTC)
        pending_requests = await self.repo.get_pending_requests_for_update(listing.id)
        allocations = await self.repo.get_listing_allocations_for_update(listing.id)

        if target_status == "cancelled":
            if any(a.status in ("collected", "distributed") for a in allocations):
                raise AppError(
                    code="CANNOT_CANCEL_COLLECTED_LISTING",
                    message=(
                        "Cannot cancel a listing after food has been collected; "
                        "close it instead."
                    ),
                    status_code=409,
                )
            for alloc in allocations:
                if alloc.status in ("reserved", "confirmed"):
                    before_alloc = alloc.status
                    avail = Decimal(str(listing.quantity_available))
                    restored = avail + Decimal(str(alloc.quantity))
                    alloc.status = "released"
                    alloc.released_at = now
                    alloc.release_reason = reason or "listing_cancelled"
                    listing.quantity_available = float(restored)
                    listing.row_version += 1
                    await self.audit.record(
                        actor_id=user.id,
                        entity_type="allocation",
                        entity_id=alloc.id,
                        action="released",
                        before={"status": before_alloc, "quantity_available": str(avail)},
                        after={
                            "status": "released",
                            "quantity_available": str(restored),
                            "reason": alloc.release_reason,
                        },
                    )

        if target_status == "closed":
            if any(a.status in ("reserved", "confirmed") for a in allocations):
                raise AppError(
                    code="ACTIVE_ALLOCATIONS_EXIST",
                    message="Release or complete active reservations before closing the listing.",
                    status_code=409,
                )

        if target_status in ("closed", "cancelled", "expired"):
            for req in pending_requests:
                req.status = "expired"
                req.decided_by = user.id
                req.decided_at = now
                await self.audit.record(
                    actor_id=user.id,
                    entity_type="donation_request",
                    entity_id=req.id,
                    action="request_expired",
                    after={"reason": f"listing_{target_status}"},
                )
            listing.closed_at = now

        before = listing.lifecycle_status
        listing.lifecycle_status = target_status
        await self.repo.record_status_history(
            listing_id=listing.id,
            from_status=before,
            to_status=target_status,
            actor_id=user.id,
            reason=reason,
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="food_listing",
            entity_id=listing.id,
            action=f"listing_{target_status}",
            before={"lifecycle_status": before},
            after={"lifecycle_status": target_status, "reason": reason},
        )
        await self.session.commit()
        await self.session.refresh(listing)
        safety = await self.repo.get_safety_record(listing.id)
        images = await self.repo.list_images(listing.id)
        settings = get_settings()
        return _to_donation_response(
            listing,
            org,
            safety,
            reveal_exact_address=True,
            now=datetime.now(UTC),
            images=images,
            storage_configured=bool(settings.OBJECT_STORAGE_PROVIDER),
        )

    async def register_image(
        self, listing_id: uuid.UUID, user: User, payload: FoodImageCreateRequest
    ) -> FoodImageResponse:
        listing = await self.repo.get_listing(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        await self._require_approved_donor_member(listing.donor_org_id, user)
        if listing.lifecycle_status not in ("draft", "published"):
            raise AppError(
                code="LISTING_NOT_EDITABLE",
                message="Images can only be added to draft or published listings.",
                status_code=409,
            )
        ok, err = validate_food_image(payload.content_type, payload.size_bytes)
        if not ok:
            raise AppError(code="INVALID_IMAGE", message=err or "Invalid image.", status_code=422)
        if await self.repo.count_images(listing.id) >= MAX_IMAGES_PER_LISTING:
            raise AppError(
                code="MAX_IMAGES_EXCEEDED",
                message=f"At most {MAX_IMAGES_PER_LISTING} images are allowed per listing.",
                status_code=422,
            )

        ext = _IMAGE_EXT_BY_MIME[payload.content_type]
        storage_key = f"food-images/{listing.id}/{uuid.uuid4()}.{ext}"
        img = await self.repo.add_image(
            listing_id=listing.id,
            storage_key=storage_key,
            content_type=payload.content_type,
            size_bytes=payload.size_bytes,
        )
        settings = get_settings()
        presigned = generate_presigned_put(
            settings=settings,
            storage_key=storage_key,
            content_type=payload.content_type,
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="food_listing",
            entity_id=listing.id,
            action="image_upload_requested",
            after={
                "image_id": str(img.id),
                "storage_key": storage_key,
                "storage_configured": presigned.storage_configured,
            },
        )
        await self.session.commit()
        await self.session.refresh(img)
        return FoodImageResponse(
            id=img.id,
            listing_id=img.listing_id,
            storage_key=img.storage_key,
            content_type=img.content_type,
            size_bytes=img.size_bytes,
            storage_configured=presigned.storage_configured,
            upload_url=presigned.upload_url,
            upload_method=presigned.upload_method,
            upload_headers=presigned.upload_headers,
            expires_in_seconds=presigned.expires_in_seconds,
            created_at=img.created_at,
        )

    async def verify_uploaded_image(
        self,
        listing_id: uuid.UUID,
        image_id: uuid.UUID,
        user: User,
        payload: FoodImageScanRequest,
    ) -> FoodImageScanResponse:
        """Post-upload magic-byte & polyglot verification (ClamAV requires external infra)."""
        import base64
        import binascii

        listing = await self.repo.get_listing(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        await self._require_approved_donor_member(listing.donor_org_id, user)
        img = await self.session.get(FoodImage, image_id)
        if img is None or img.listing_id != listing.id:
            raise AppError(code="IMAGE_NOT_FOUND", message="Image not found.", status_code=404)
        try:
            raw_bytes = base64.b64decode(payload.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise AppError(
                code="INVALID_BASE64",
                message="Upload verification payload must be valid base64.",
                status_code=422,
            ) from exc

        scan = scan_uploaded_bytes(
            data=raw_bytes,
            declared_content_type=img.content_type,
            expected_size_bytes=img.size_bytes,
            max_bytes=MAX_FOOD_IMAGE_BYTES,
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="food_image",
            entity_id=img.id,
            action="image_scan_passed" if scan.safe else "image_scan_rejected",
            after={
                "safe": scan.safe,
                "detected_mime": scan.detected_mime,
                "sha256": scan.sha256,
                "reason": scan.reason,
            },
        )
        await self.session.commit()
        if not scan.safe:
            raise AppError(
                code="UPLOAD_SCAN_FAILED",
                message=scan.reason or "Uploaded file failed content verification.",
                status_code=422,
                details={"detected_mime": scan.detected_mime, "sha256": scan.sha256},
            )
        return FoodImageScanResponse(
            image_id=img.id,
            listing_id=listing.id,
            safe=True,
            detected_mime=scan.detected_mime,
            sha256=scan.sha256,
            malware_scan_status="magic_bytes_verified_antivirus_unconfigured",
        )

    async def list_donations(
        self,
        *,
        user: User,
        status: str | None = "published",
        diet_type: str | None = None,
        category: str | None = None,
        donor_org_id: uuid.UUID | None = None,
        query_text: str | None = None,
        requestable_only: bool = False,
        near_lat: float | None = None,
        near_lon: float | None = None,
        radius_km: float | None = None,
        limit: int = 20,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[DonationResponse]:
        if not user.is_platform_admin:
            has_approved_org = await self.repo.user_has_any_approved_org(user.id)
            if not has_approved_org:
                raise AppError(
                    code="ORG_NOT_APPROVED",
                    message=(
                        "Approved donor or NGO organization membership required "
                        "to browse donations."
                    ),
                    status_code=403,
                )
            if status != "published":
                is_donor = (
                    donor_org_id is not None
                    and (await self.repo.get_active_member(donor_org_id, user.id)) is not None
                )
                if not is_donor:
                    raise AppError(
                        code="FORBIDDEN",
                        message="Only donor members or admins can view non-published listings.",
                        status_code=403,
                    )

        now = datetime.now(UTC)
        rows = await self.repo.list_donations(
            status=status,
            diet_type=diet_type,
            category=category,
            donor_org_id=donor_org_id,
            query_text=query_text,
            requestable_only=requestable_only,
            near_lat=near_lat,
            near_lon=near_lon,
            radius_km=radius_km,
            now=now,
            limit=limit,
            cursor=cursor,
        )
        images_by_listing = await self.repo.list_images_for_listings(
            [listing.id for listing, _, _, _ in rows]
        )
        settings = get_settings()
        storage_configured = bool(settings.OBJECT_STORAGE_PROVIDER)
        return [
            _to_donation_response(
                listing,
                org,
                safety,
                reveal_exact_address=False,
                now=now,
                images=images_by_listing.get(listing.id, []),
                storage_configured=storage_configured,
                distance_km=dist_km,
            )
            for listing, org, safety, dist_km in rows
        ]

    async def get_donation(self, listing_id: uuid.UUID, user: User) -> DonationResponse:
        listing = await self.repo.get_listing(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        org = await self.repo.get_org(listing.donor_org_id)
        if org is None:
            raise AppError(code="ORG_NOT_FOUND", message="Donor org not found.", status_code=404)

        is_donor_member = (
            user.is_platform_admin
            or (await self.repo.get_active_member(listing.donor_org_id, user.id)) is not None
        )
        if listing.lifecycle_status == "draft" and not is_donor_member:
            raise AppError(
                code="FORBIDDEN",
                message="Draft listings are visible only to the donor organization.",
                status_code=403,
            )

        if not is_donor_member and not await self.repo.user_has_any_approved_org(user.id):
            raise AppError(
                code="ORG_NOT_APPROVED",
                message="Approved organization membership required to view listing details.",
                status_code=403,
            )

        safety = await self.repo.get_safety_record(listing.id)
        images = await self.repo.list_images(listing.id)
        has_allocation = (
            True
            if is_donor_member
            else await self.repo.user_has_accepted_allocation_for_listing(listing.id, user.id)
        )
        settings = get_settings()
        return _to_donation_response(
            listing,
            org,
            safety,
            reveal_exact_address=has_allocation,
            now=datetime.now(UTC),
            images=images,
            storage_configured=bool(settings.OBJECT_STORAGE_PROVIDER),
        )

    async def expire_stale_listings(self, *, commit: bool = True) -> int:
        """Close or expire published listings past pickup_end_at per STATE_MACHINES.md §1."""
        now = datetime.now(UTC)
        candidate_ids = await self.repo.list_expired_published_listing_ids(now)
        transitioned = 0
        for listing_id in candidate_ids:
            listing = await self.repo.get_listing_for_update(listing_id)
            if (
                listing is None
                or listing.lifecycle_status != "published"
                or listing.pickup_end_at > now
            ):
                continue
            pending_requests = await self.repo.get_pending_requests_for_update(listing.id)
            for req in pending_requests:
                req.status = "expired"
                req.decided_at = now
                await self.audit.record(
                    actor_id=None,
                    entity_type="donation_request",
                    entity_id=req.id,
                    action="request_expired",
                    after={"reason": "pickup_window_ended"},
                )

            allocations = await self.repo.get_listing_allocations_for_update(listing.id)
            has_active = any(a.status in ("reserved", "confirmed") for a in allocations)
            if has_active:
                if commit:
                    await self.session.commit()
                continue

            has_collected = any(a.status in ("collected", "distributed") for a in allocations)
            target_status = "closed" if has_collected else "expired"
            listing.lifecycle_status = target_status
            listing.closed_at = now
            await self.repo.record_status_history(
                listing_id=listing.id,
                from_status="published",
                to_status=target_status,
                actor_id=None,
                reason="pickup_window_ended",
            )
            await self.audit.record(
                actor_id=None,
                entity_type="food_listing",
                entity_id=listing.id,
                action=f"listing_{target_status}",
                before={"lifecycle_status": "published"},
                after={"lifecycle_status": target_status, "reason": "pickup_window_ended"},
            )
            if commit:
                await self.session.commit()
            transitioned += 1
        return transitioned
