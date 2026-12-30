from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation, DonationRequest
from app.models.delivery import Delivery
from app.models.identity import User
from app.models.listing import FoodListing
from app.models.operations import DemandHistory, Incident
from app.models.organization import Organization, OrganizationMember
from app.policies.escalation import evaluate_demand_forecast
from app.policies.listings import compute_urgency_level
from app.schemas.phase9 import (
    CategoryDemandSummary,
    DemandForecastSummary,
    ImpactAnalyticsResponse,
)


class AnalyticsService:
    """Verified operational analytics keeping all quantity stages strictly separate."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_impact(self, user: User) -> ImpactAnalyticsResponse:
        now = datetime.now(UTC)

        donor_org_ids: list[object] = []
        ngo_org_ids: list[object] = []
        if not user.is_platform_admin:
            org_rows = (
                await self.session.execute(
                    select(Organization.id, Organization.type)
                    .join(
                        OrganizationMember,
                        OrganizationMember.organization_id == Organization.id,
                    )
                    .where(
                        OrganizationMember.user_id == user.id,
                        OrganizationMember.active.is_(True),
                    )
                )
            ).all()
            donor_org_ids = [oid for oid, otype in org_rows if otype == "donor"]
            ngo_org_ids = [oid for oid, otype in org_rows if otype == "ngo"]

        # 1. Posted quantity (non-draft, non-cancelled listings)
        listing_stmt = select(FoodListing).where(
            FoodListing.lifecycle_status.not_in(("draft", "cancelled"))
        )
        if not user.is_platform_admin:
            if donor_org_ids:
                listing_stmt = listing_stmt.where(FoodListing.donor_org_id.in_(donor_org_ids))
            else:
                listing_stmt = listing_stmt.where(FoodListing.id.is_(None))
        listings = list((await self.session.execute(listing_stmt)).scalars().all())
        posted_qty = sum((Decimal(str(item.quantity_total)) for item in listings), Decimal("0"))

        at_risk_count = sum(
            1
            for item in listings
            if item.lifecycle_status == "published"
            and Decimal(str(item.quantity_available)) > Decimal("0")
            and compute_urgency_level(
                now=now,
                pickup_start_at=item.pickup_start_at,
                pickup_end_at=item.pickup_end_at,
                lifecycle_status=item.lifecycle_status,
            )
            in ("tight", "critical")
        )

        # 2. Requested quantity (non-cancelled requests)
        req_stmt = select(func.coalesce(func.sum(DonationRequest.requested_quantity), 0)).where(
            DonationRequest.status != "cancelled"
        )
        if not user.is_platform_admin:
            if ngo_org_ids:
                req_stmt = req_stmt.where(DonationRequest.ngo_org_id.in_(ngo_org_ids))
            elif donor_org_ids:
                req_stmt = req_stmt.join(
                    FoodListing, FoodListing.id == DonationRequest.listing_id
                ).where(FoodListing.donor_org_id.in_(donor_org_ids))
            else:
                req_stmt = req_stmt.where(DonationRequest.id.is_(None))
        requested_qty = Decimal(str((await self.session.execute(req_stmt)).scalar_one()))

        # 3. Allocated / Collected / Distributed quantities (strictly separate!)
        alloc_stmt = select(Allocation).where(
            Allocation.status.in_(("reserved", "confirmed", "collected", "distributed"))
        )
        if not user.is_platform_admin:
            if ngo_org_ids:
                alloc_stmt = alloc_stmt.where(Allocation.ngo_org_id.in_(ngo_org_ids))
            elif donor_org_ids:
                alloc_stmt = alloc_stmt.join(
                    FoodListing, FoodListing.id == Allocation.listing_id
                ).where(FoodListing.donor_org_id.in_(donor_org_ids))
            else:
                alloc_stmt = alloc_stmt.where(Allocation.id.is_(None))
        allocs = list((await self.session.execute(alloc_stmt)).scalars().all())
        allocated_qty = sum((Decimal(str(a.quantity)) for a in allocs), Decimal("0"))
        collected_qty = sum(
            (Decimal(str(a.quantity)) for a in allocs if a.collected_at is not None),
            Decimal("0"),
        )
        distributed_allocs = [a for a in allocs if a.distributed_at is not None]
        distributed_qty = sum(
            (Decimal(str(a.quantity)) for a in distributed_allocs), Decimal("0")
        )

        # 4. Delivery failures/cancellations (strictly scoped to caller), pending orgs, incidents
        failed_stmt = select(func.count(Delivery.id)).where(
            Delivery.status.in_(("cancelled", "failed"))
        )
        if not user.is_platform_admin:
            if ngo_org_ids:
                failed_stmt = failed_stmt.join(
                    Allocation, Allocation.id == Delivery.allocation_id
                ).where(Allocation.ngo_org_id.in_(ngo_org_ids))
            elif donor_org_ids:
                failed_stmt = (
                    failed_stmt.join(Allocation, Allocation.id == Delivery.allocation_id)
                    .join(FoodListing, FoodListing.id == Allocation.listing_id)
                    .where(FoodListing.donor_org_id.in_(donor_org_ids))
                )
            else:
                failed_stmt = failed_stmt.where(Delivery.volunteer_id == user.id)
        failed_delivs = int((await self.session.execute(failed_stmt)).scalar_one())
        awaiting_orgs = (
            int(
                (
                    await self.session.execute(
                        select(func.count(Organization.id)).where(
                            Organization.verification_status == "submitted"
                        )
                    )
                ).scalar_one()
            )
            if user.is_platform_admin
            else 0
        )
        open_incidents = (
            int(
                (
                    await self.session.execute(
                        select(func.count(Incident.id)).where(
                            Incident.status.in_(("open", "reviewing"))
                        )
                    )
                ).scalar_one()
            )
            if user.is_platform_admin
            else 0
        )

        # 5. Descriptive demand statistics & conservative forecast (strictly scoped)
        demand_stmt = select(DemandHistory).order_by(DemandHistory.requested_at.asc())
        if not user.is_platform_admin:
            if ngo_org_ids:
                demand_stmt = demand_stmt.where(DemandHistory.ngo_org_id.in_(ngo_org_ids))
            else:
                demand_stmt = demand_stmt.where(DemandHistory.id.is_(None))
        demand_rows = list((await self.session.execute(demand_stmt)).scalars().all())

        by_cat_map: dict[tuple[str, str], dict[str, object]] = {}
        daily_map: dict[str, float] = {}
        for row in demand_rows:
            key = (row.category, row.unit)
            bucket = by_cat_map.setdefault(
                key,
                {
                    "records": 0,
                    "req": Decimal("0"),
                    "served": Decimal("0"),
                },
            )
            bucket["records"] = int(bucket["records"]) + 1  # type: ignore[call-overload]
            bucket["req"] = Decimal(str(bucket["req"])) + Decimal(str(row.requested_quantity))
            bucket["served"] = Decimal(str(bucket["served"])) + Decimal(str(row.served_quantity))

            day_key = row.requested_at.date().isoformat()
            daily_map[day_key] = daily_map.get(day_key, 0.0) + float(row.requested_quantity)

        by_category = [
            CategoryDemandSummary(
                category=cat,
                records=int(vals["records"]),  # type: ignore[call-overload]
                total_requested=Decimal(str(vals["req"])),
                total_served=Decimal(str(vals["served"])),
                unit=unit,
            )
            for (cat, unit), vals in sorted(by_cat_map.items())
        ]
        daily_totals = [daily_map[d] for d in sorted(daily_map.keys())]
        fb = evaluate_demand_forecast(daily_totals)

        forecast_status: Literal["insufficient_data", "baseline_available"] = (
            "baseline_available"
            if fb.status == "baseline_available"
            else "insufficient_data"
        )
        return ImpactAnalyticsResponse(
            posted_quantity=posted_qty,
            requested_quantity=requested_qty,
            allocated_quantity=allocated_qty,
            collected_quantity=collected_qty,
            distributed_quantity=distributed_qty,
            has_recipient_confirmation=len(distributed_allocs) > 0,
            at_risk_listings_count=at_risk_count,
            failed_or_cancelled_deliveries_count=failed_delivs,
            organizations_awaiting_verification=awaiting_orgs,
            open_incidents_count=open_incidents,
            demand_records_count=len(demand_rows),
            demand_by_category=by_category,
            forecast=DemandForecastSummary(
                status=forecast_status,
                coverage_days=fb.coverage_days,
                required_days=fb.required_days,
                predicted_next_day_qty=fb.predicted_next_day_qty,
                mae=fb.mae,
                rmse=fb.rmse,
                uncertainty_note=fb.uncertainty_note,
                evaluation_plan=fb.evaluation_plan,
            ),
            server_time=now,
        )
