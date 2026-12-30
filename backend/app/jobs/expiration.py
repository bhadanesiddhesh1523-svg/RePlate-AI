"""Idempotent expiration helpers for Phase 6 (reservations & listings)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.allocation_service import AllocationService
from app.services.donation_service import DonationService


async def expire_reservations_and_listings(session: AsyncSession) -> dict[str, int]:
    """Expire stale unconfirmed reservations first, then close/expire past-window listings."""
    expired_reservations = await AllocationService(session).expire_stale_reservations()
    expired_listings = await DonationService(session).expire_stale_listings()
    return {
        "expired_reservations": expired_reservations,
        "expired_listings": expired_listings,
    }
