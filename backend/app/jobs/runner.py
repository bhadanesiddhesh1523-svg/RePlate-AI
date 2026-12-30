"""Advisory-locked idempotent cron job runner for all ARCHITECTURE.md §10 jobs."""

import hashlib
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.allocation import Allocation
from app.models.delivery import Delivery, HandoverToken
from app.models.identity import RefreshSession
from app.models.listing import FoodListing
from app.models.operations import IdempotencyKey, Incident, JobRun
from app.policies.escalation import check_quantity_invariant
from app.repositories.audit_repo import AuditRepository
from app.schemas.phase9 import JobRunResponse
from app.services.allocation_service import AllocationService
from app.services.donation_service import DonationService
from app.services.escalation_service import EscalationService

JOB_NAMES: frozenset[str] = frozenset(
    {
        "expire_listings",
        "expire_reservations",
        "escalate_stalled",
        "send_reminders",
        "purge_expired_tokens",
        "check_invariants",
    }
)


def _advisory_lock_id(job_name: str) -> int:
    """Deterministic signed 32-bit advisory lock ID for pg_try_advisory_xact_lock."""
    digest = hashlib.sha256(f"rescuebite-job:{job_name}".encode()).digest()
    val = int.from_bytes(digest[:4], "big", signed=False)
    return val if val < 2**31 else val - 2**31


async def _run_purge_expired_tokens(session: AsyncSession) -> int:
    now = datetime.now(UTC)
    token_cutoff = now - timedelta(hours=24)
    refresh_cutoff = now - timedelta(days=7)

    r1 = await session.execute(
        delete(HandoverToken).where(
            (HandoverToken.expires_at <= token_cutoff)
            | (HandoverToken.used_at.is_not(None) & (HandoverToken.used_at <= token_cutoff))
        )
    )
    r2 = await session.execute(
        delete(RefreshSession).where(
            (RefreshSession.expires_at <= refresh_cutoff)
            | (
                RefreshSession.revoked_at.is_not(None)
                & (RefreshSession.revoked_at <= refresh_cutoff)
            )
        )
    )
    r3 = await session.execute(
        delete(IdempotencyKey).where(IdempotencyKey.expires_at <= now)
    )
    return int(getattr(r1, "rowcount", 0) or 0) + int(getattr(r2, "rowcount", 0) or 0) + int(
        getattr(r3, "rowcount", 0) or 0
    )


async def _run_check_invariants(session: AsyncSession) -> int:
    """Check quantity invariants & failure spikes; anomalies open an admin review item only."""
    now = datetime.now(UTC)
    listings = list((await session.execute(select(FoodListing))).scalars().all())
    anomalies_created = 0

    if listings:
        # Batch-aggregate active allocations and existing open anomalies (avoids N+1 queries).
        alloc_rows = (
            await session.execute(
                select(
                    Allocation.listing_id,
                    func.coalesce(func.sum(Allocation.quantity), 0),
                )
                .where(
                    Allocation.status.in_(("reserved", "confirmed", "collected", "distributed"))
                )
                .group_by(Allocation.listing_id)
            )
        ).all()
        alloc_sum_by_listing = {row[0]: Decimal(str(row[1])) for row in alloc_rows}

        open_anomaly_listing_ids = set(
            (
                await session.execute(
                    select(Incident.listing_id).where(
                        Incident.listing_id.is_not(None),
                        Incident.category == "quantity_anomaly",
                        Incident.status.in_(("open", "reviewing")),
                    )
                )
            )
            .scalars()
            .all()
        )

        for listing in listings:
            alloc_sum = alloc_sum_by_listing.get(listing.id, Decimal("0"))
            ok = check_quantity_invariant(
                quantity_total=Decimal(str(listing.quantity_total)),
                quantity_available=Decimal(str(listing.quantity_available)),
                active_allocated_sum=alloc_sum,
            )
            if not ok and listing.id not in open_anomaly_listing_ids:
                session.add(
                    Incident(
                        listing_id=listing.id,
                        reporter_id=listing.created_by,
                        category="quantity_anomaly",
                        description=(
                            f"Quantity invariant mismatch detected for {listing.ticket_code}: "
                            f"total={listing.quantity_total}, avail={listing.quantity_available}, "
                            f"active_alloc={alloc_sum}."
                        ),
                        status="open",
                    )
                )
                open_anomaly_listing_ids.add(listing.id)
                anomalies_created += 1

    # Anomaly signal: >50% failed/cancelled deliveries in the last 24h when volume >= 5
    since = now - timedelta(hours=24)
    recent_total = int(
        (
            await session.execute(
                select(func.count(Delivery.id)).where(Delivery.created_at >= since)
            )
        ).scalar_one()
    )
    recent_bad = int(
        (
            await session.execute(
                select(func.count(Delivery.id)).where(
                    Delivery.created_at >= since,
                    Delivery.status.in_(("cancelled", "failed")),
                )
            )
        ).scalar_one()
    )
    if recent_total >= 5 and (recent_bad / recent_total) > 0.5:
        existing_spike = (
            await session.execute(
                select(Incident.id).where(
                    Incident.category == "no_show_pickup_failure",
                    Incident.status.in_(("open", "reviewing")),
                    Incident.created_at >= since,
                )
            )
        ).scalar_one_or_none()
        if existing_spike is None and listings:
            session.add(
                Incident(
                    listing_id=None,
                    reporter_id=listings[0].created_by,
                    category="no_show_pickup_failure",
                    description=(
                        f"24h delivery failure/cancellation spike flagged for admin review: "
                        f"{recent_bad}/{recent_total} deliveries cancelled or failed."
                    ),
                    status="open",
                )
            )
            anomalies_created += 1

    await AuditRepository(session).record(
        actor_id=None,
        entity_type="job_run",
        entity_id=uuid.uuid4(),
        action="check_invariants_completed",
        after={"listings_checked": len(listings), "anomalies_created": anomalies_created},
    )
    return anomalies_created


async def _run_job_body(session: AsyncSession, job_name: str) -> int:
    if job_name == "expire_listings":
        return await DonationService(session).expire_stale_listings(commit=False)
    if job_name == "expire_reservations":
        return await AllocationService(session).expire_stale_reservations(commit=False)
    if job_name == "escalate_stalled":
        return await EscalationService(session).escalate_stalled()
    if job_name == "send_reminders":
        return await EscalationService(session).send_pickup_reminders()
    if job_name == "purge_expired_tokens":
        return await _run_purge_expired_tokens(session)
    if job_name == "check_invariants":
        return await _run_check_invariants(session)
    raise AppError(code="UNKNOWN_JOB", message=f"Unknown job '{job_name}'.", status_code=404)


async def execute_scheduled_job(
    session: AsyncSession,
    job_name: str,
    *,
    override_runner: Callable[[AsyncSession, str], Awaitable[int]] | None = None,
) -> JobRunResponse:
    """Execute a named job inside a transaction guarded by pg_try_advisory_xact_lock."""
    if job_name not in JOB_NAMES:
        raise AppError(code="UNKNOWN_JOB", message=f"Unknown job '{job_name}'.", status_code=404)

    lock_id = _advisory_lock_id(job_name)
    locked = bool(
        (
            await session.execute(
                text("SELECT pg_try_advisory_xact_lock(:lid)"),
                {"lid": lock_id},
            )
        ).scalar_one()
    )
    started_at = datetime.now(UTC)

    if not locked:
        skipped = JobRun(
            job_name=job_name,
            started_at=started_at,
            finished_at=started_at,
            status="skipped",
            processed_count=0,
        )
        session.add(skipped)
        await session.commit()
        await session.refresh(skipped)
        return JobRunResponse(
            id=skipped.id,
            job_name=skipped.job_name,
            status=skipped.status,
            processed_count=0,
            lock_acquired=False,
            started_at=skipped.started_at,
            finished_at=skipped.finished_at,
        )

    run = JobRun(
        job_name=job_name,
        started_at=started_at,
        status="running",
        processed_count=0,
    )
    session.add(run)
    await session.flush()

    try:
        runner = override_runner or _run_job_body
        count = await runner(session, job_name)
        run.status = "succeeded"
        run.processed_count = count
        run.finished_at = datetime.now(UTC)
        await session.commit()
    except Exception as exc:
        await session.rollback()
        failed = JobRun(
            job_name=job_name,
            started_at=started_at,
            finished_at=datetime.now(UTC),
            status="failed",
            processed_count=0,
            error=str(exc)[:500],
        )
        session.add(failed)
        await session.commit()
        raise

    await session.refresh(run)
    return JobRunResponse(
        id=run.id,
        job_name=run.job_name,
        status=run.status,
        processed_count=run.processed_count,
        lock_acquired=True,
        started_at=run.started_at,
        finished_at=run.finished_at,
        error=run.error,
    )
