from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_roles
from app.core.exceptions import NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.host import Host
from app.models.station import ChargingStation, Favorite
from app.schemas.common import ApiResponse
from app.schemas.station import StationResponse
from app.services.station_service import serialize_station

router = APIRouter(prefix="/favorites", tags=["Favorites"])


@router.get("", response_model=ApiResponse[List[StationResponse]])
def list_favorites(
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    favs = db.query(Favorite.station_id).filter(Favorite.user_id == current_user.id).all()
    station_ids = [f[0] for f in favs]
    if not station_ids:
        return ApiResponse(data=[])
    stations = (
        db.query(ChargingStation)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.connectors),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(ChargingStation.id.in_(station_ids), ChargingStation.is_deleted.is_(False))
        .all()
    )
    fav_set = set(station_ids)
    return ApiResponse(data=[serialize_station(db, s, viewer=current_user, favorite_ids=fav_set) for s in stations])


@router.post("/{station_id}/toggle", response_model=ApiResponse[dict])
def toggle_favorite(
    station_id: int,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    station = db.query(ChargingStation).filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False)).first()
    if not station:
        raise NotFoundError("Charging station not found")
    existing = (
        db.query(Favorite)
        .filter(Favorite.user_id == current_user.id, Favorite.station_id == station_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return ApiResponse(message="Removed from favorites", data={"is_favorite": False})
    db.add(Favorite(user_id=current_user.id, station_id=station_id))
    db.commit()
    return ApiResponse(message="Added to favorites", data={"is_favorite": True})
