from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database.connection import get_db
from app.models.auth import User
from app.schemas.common import ApiResponse
from app.services.recommendation_service import recommend_stations

router = APIRouter(prefix="/recommendations", tags=["Smart Recommendations"])


@router.get("", response_model=ApiResponse[dict])
def get_recommendations(
    lat: Optional[float] = Query(default=None),
    lon: Optional[float] = Query(default=None),
    vehicle_id: Optional[int] = Query(default=None),
    prefer_solar: bool = Query(default=False),
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    data = recommend_stations(
        db=db,
        user=current_user,
        lat=lat,
        lon=lon,
        vehicle_id=vehicle_id,
        prefer_solar=prefer_solar,
    )
    return ApiResponse(data=data)
