import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_db_session
from app.jobs.runner import execute_scheduled_job
from app.schemas.phase9 import JobRunResponse

router = APIRouter(prefix="/internal/jobs", tags=["internal-jobs"], include_in_schema=False)
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


def _verify_cron_secret(
    x_cron_secret: Annotated[str | None, Header(alias="X-Cron-Secret")] = None,
) -> None:
    settings = get_settings()
    if settings.APP_ENV in ("staging", "production") and settings.CRON_SECRET.startswith(
        "replace_me"
    ):
        raise AppError(
            code="CRON_NOT_CONFIGURED",
            message="Cron secret is not configured.",
            status_code=503,
        )
    if not x_cron_secret or not hmac.compare_digest(x_cron_secret, settings.CRON_SECRET):
        raise AppError(
            code="FORBIDDEN_CRON",
            message="Invalid or missing cron secret.",
            status_code=403,
        )


@router.post(
    "/{job_name}",
    response_model=JobRunResponse,
    dependencies=[Depends(_verify_cron_secret)],
)
async def run_internal_job(
    job_name: str,
    session: DbSession,
) -> JobRunResponse:
    return await execute_scheduled_job(session, job_name)
