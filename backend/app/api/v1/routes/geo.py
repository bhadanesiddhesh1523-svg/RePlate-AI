import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.deps import get_current_user, require_csrf
from app.core.rate_limit import rate_limit_geocode_user
from app.models.identity import User
from app.schemas.delivery import GeocodeRequest, GeocodeResponse
from app.services.geo_service import geocode_address

router = APIRouter(prefix="/geo", tags=["geo"])
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "/geocode",
    response_model=GeocodeResponse,
    dependencies=[Depends(require_csrf), Depends(rate_limit_geocode_user)],
)
async def geocode(
    payload: GeocodeRequest,
    _user: CurrentUser,
) -> GeocodeResponse:
    res = await asyncio.to_thread(geocode_address, query=payload.query, settings=get_settings())
    return GeocodeResponse(
        geocoding_configured=res.geocoding_configured,
        lat=res.lat,
        lon=res.lon,
        public_lat=res.public_lat,
        public_lon=res.public_lon,
        display_name=res.display_name,
    )
