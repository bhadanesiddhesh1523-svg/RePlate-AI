from fastapi import APIRouter

from app.api.v1.routes import (
    admin,
    ai,
    allocations,
    analytics,
    auth,
    deliveries,
    demo,
    donations,
    geo,
    health,
    incidents,
    internal_jobs,
    matching,
    notifications,
    organizations,
    requests,
    volunteers,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(demo.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(organizations.router)
api_v1_router.include_router(volunteers.router)
api_v1_router.include_router(donations.router)
api_v1_router.include_router(requests.router)
api_v1_router.include_router(allocations.router)
api_v1_router.include_router(matching.router)
api_v1_router.include_router(deliveries.router)
api_v1_router.include_router(geo.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(incidents.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(internal_jobs.router)
api_v1_router.include_router(admin.router)
