import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.identity import User
from app.models.listing import FoodListing, FoodSafetyRecord
from app.models.organization import NgoPreference, Organization, OrganizationMember
from app.policies.listings import compute_urgency_level
from app.policies.location import (
    compute_match_breakdown,
    estimate_travel_minutes,
    haversine_km,
    passes_matching_feasibility,
)
from app.schemas.delivery import MatchRecommendationResponse


class MatchingService:
    """Deterministic feasibility-filtered matching recommendations (human confirms)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def recommend_for_ngo(
        self,
        *,
        user: User,
        ngo_org_id: uuid.UUID | None = None,
        limit: int = 20,
    ) -> list[MatchRecommendationResponse]:
        if ngo_org_id is None:
            stmt = (
                select(Organization)
                .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
                .where(
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.active.is_(True),
                    Organization.type == "ngo",
                    Organization.verification_status == "approved",
                )
                .limit(1)
            )
            ngo_org = (await self.session.execute(stmt)).scalar_one_or_none()
        else:
            ngo_org = await self.session.get(Organization, ngo_org_id)
            if ngo_org is not None and not user.is_platform_admin:
                member_stmt = select(OrganizationMember.id).where(
                    OrganizationMember.organization_id == ngo_org.id,
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.active.is_(True),
                )
                if (await self.session.execute(member_stmt)).scalar_one_or_none() is None:
                    raise AppError(
                        code="FORBIDDEN_ORG_MEMBERSHIP",
                        message="Active NGO organization membership required.",
                        status_code=403,
                    )

        if ngo_org is None or ngo_org.type != "ngo" or ngo_org.verification_status != "approved":
            raise AppError(
                code="ORG_NOT_APPROVED",
                message="Approved NGO organization required for matching recommendations.",
                status_code=403,
            )

        pref = await self.session.get(NgoPreference, ngo_org.id)
        accepted_diets = pref.accepted_diets if pref else []
        accepted_categories = pref.accepted_categories if pref else []
        service_radius_km = pref.service_radius_km if pref else 25.0
        max_capacity = Decimal(str(pref.max_daily_capacity)) if pref else Decimal("0")

        settings = get_settings()
        now = datetime.now(UTC)

        rows = (
            await self.session.execute(
                select(FoodListing, Organization, FoodSafetyRecord)
                .join(Organization, Organization.id == FoodListing.donor_org_id)
                .outerjoin(FoodSafetyRecord, FoodSafetyRecord.listing_id == FoodListing.id)
                .where(
                    FoodListing.lifecycle_status == "published",
                    FoodListing.pickup_end_at > now,
                    FoodListing.quantity_available > 0,
                    Organization.verification_status == "approved",
                )
            )
        ).all()

        recommendations: list[MatchRecommendationResponse] = []
        for listing, donor_org, safety in rows:
            ngo_lat = ngo_org.lat if ngo_org.lat is not None else ngo_org.public_lat
            ngo_lon = ngo_org.lon if ngo_org.lon is not None else ngo_org.public_lon
            donor_lat = donor_org.lat if donor_org.lat is not None else donor_org.public_lat
            donor_lon = donor_org.lon if donor_org.lon is not None else donor_org.public_lon

            dist_km: float | None = None
            if (
                ngo_lat is not None
                and ngo_lon is not None
                and donor_lat is not None
                and donor_lon is not None
            ):
                dist_km = haversine_km(ngo_lat, ngo_lon, donor_lat, donor_lon)

            feasible, _ = passes_matching_feasibility(
                now=now,
                lifecycle_status=listing.lifecycle_status,
                pickup_end_at=listing.pickup_end_at,
                declared_last_consumption_at=listing.declared_last_consumption_at,
                quantity_available=Decimal(str(listing.quantity_available)),
                donor_approved=donor_org.verification_status == "approved",
                ngo_approved=ngo_org.verification_status == "approved",
                listing_diet=listing.diet_type,
                ngo_accepted_diets=accepted_diets,
                handling_declaration=bool(safety and safety.handling_declaration),
                prep_buffer_minutes=settings.PREP_BUFFER_MINUTES,
                transit_buffer_minutes=settings.TRANSIT_BUFFER_MINUTES,
                distance_km=dist_km,
                ngo_service_radius_km=service_radius_km if dist_km is not None else None,
            )
            if not feasible:
                continue

            breakdown = compute_match_breakdown(
                now=now,
                pickup_start_at=listing.pickup_start_at,
                pickup_end_at=listing.pickup_end_at,
                quantity_available=Decimal(str(listing.quantity_available)),
                ngo_max_daily_capacity=max_capacity,
                distance_km=dist_km,
                ngo_service_radius_km=service_radius_km,
                accepted_diets=accepted_diets,
                accepted_categories=accepted_categories,
                listing_diet=listing.diet_type,
                listing_category=listing.category,
            )
            recommendations.append(
                MatchRecommendationResponse(
                    listing_id=listing.id,
                    ticket_code=listing.ticket_code,
                    title=listing.title,
                    donor_name=donor_org.display_name,
                    area_label=f"{donor_org.city}, {donor_org.state}",
                    public_lat=donor_org.public_lat,
                    public_lon=donor_org.public_lon,
                    distance_km=dist_km,
                    estimated_travel_minutes=estimate_travel_minutes(dist_km),
                    urgency_level=compute_urgency_level(
                        now=now,
                        pickup_start_at=listing.pickup_start_at,
                        pickup_end_at=listing.pickup_end_at,
                        lifecycle_status=listing.lifecycle_status,
                    ),
                    quantity_available=Decimal(str(listing.quantity_available)),
                    unit=listing.unit,
                    pickup_end_at=listing.pickup_end_at,
                    score=breakdown["total"],
                    weights_version=1,
                    breakdown=breakdown,
                    server_time=now,
                )
            )

        recommendations.sort(key=lambda item: item.score, reverse=True)
        return recommendations[: min(limit, 100)]
