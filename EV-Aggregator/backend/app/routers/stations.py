from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_host, get_optional_user
from app.core.exceptions import NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.host import Host
from app.models.station import ChargingStation, Favorite
from app.schemas.common import ApiResponse
from app.schemas.station import (
    AvailabilityRuleInput,
    AvailabilityRuleResponse,
    PublicPlatformStats,
    StationCreateRequest,
    StationResponse,
    StationUpdateRequest,
)
from app.services.station_service import (
    create_station_for_host,
    delete_station_for_host,
    discover_stations,
    get_public_platform_stats,
    serialize_station,
    update_station_for_host,
    update_station_schedule,
)

router = APIRouter(prefix="/stations", tags=["Charging Stations"])


@router.get("/public-stats", response_model=ApiResponse[PublicPlatformStats])
def public_stats(db: Session = Depends(get_db)):
    return ApiResponse(data=get_public_platform_stats(db))


@router.get("", response_model=ApiResponse[List[StationResponse]])
def list_stations(
    lat: Optional[float] = Query(default=None),
    lon: Optional[float] = Query(default=None),
    radius_km: Optional[float] = Query(default=None, gt=0, le=500),
    city: Optional[str] = Query(default=None),
    query: Optional[str] = Query(default=None),
    max_price: Optional[Decimal] = Query(default=None, gt=0),
    min_power: Optional[Decimal] = Query(default=None, gt=0),
    current_type: Optional[str] = Query(default=None),
    connector_type: Optional[str] = Query(default=None),
    vehicle_category: Optional[str] = Query(default=None),
    availability_status: Optional[str] = Query(default=None),
    min_rating: Optional[Decimal] = Query(default=None, ge=0, le=5),
    verified_only: bool = Query(default=False),
    solar_only: bool = Query(default=False),
    sort_by: str = Query(default="nearest", pattern="^(nearest|cheapest|fastest|highest_rated)$"),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    items = discover_stations(
        db=db,
        viewer=viewer,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        city=city,
        query=query,
        max_price=max_price,
        min_power=min_power,
        current_type=current_type,
        connector_type=connector_type,
        vehicle_category=vehicle_category,
        availability_status=availability_status,
        min_rating=min_rating,
        verified_only=verified_only,
        solar_only=solar_only,
        sort_by=sort_by,
    )
    return ApiResponse(data=items)


@router.get("/host/mine", response_model=ApiResponse[List[StationResponse]])
def list_host_stations(
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    stations = (
        db.query(ChargingStation)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.connectors),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(ChargingStation.host_id == host.id, ChargingStation.is_deleted.is_(False))
        .order_by(ChargingStation.created_at.desc())
        .all()
    )
    viewer = db.query(User).options(joinedload(User.role)).filter(User.id == host.user_id).first()
    return ApiResponse(data=[serialize_station(db, s, viewer=viewer) for s in stations])


@router.get("/{station_id}", response_model=ApiResponse[StationResponse])
def get_station_detail(
    station_id: int,
    lat: Optional[float] = Query(default=None),
    lon: Optional[float] = Query(default=None),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    station = (
        db.query(ChargingStation)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.connectors),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")
    fav_ids = set()
    if viewer:
        fav_ids = {
            r[0]
            for r in db.query(Favorite.station_id)
            .filter(Favorite.user_id == viewer.id, Favorite.station_id == station.id)
            .all()
        }
    return ApiResponse(data=serialize_station(db, station, viewer=viewer, ref_lat=lat, ref_lon=lon, favorite_ids=fav_ids))


@router.post("", response_model=ApiResponse[StationResponse], status_code=status.HTTP_201_CREATED)
def create_station(
    payload: StationCreateRequest,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    station = create_station_for_host(db, host, payload)
    viewer = db.query(User).options(joinedload(User.role)).filter(User.id == host.user_id).first()
    return ApiResponse(message="Charging station created successfully", data=serialize_station(db, station, viewer=viewer))


@router.patch("/{station_id}", response_model=ApiResponse[StationResponse])
def update_station(
    station_id: int,
    payload: StationUpdateRequest,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    station = update_station_for_host(db, host, station_id, payload)
    viewer = db.query(User).options(joinedload(User.role)).filter(User.id == host.user_id).first()
    return ApiResponse(message="Charging station updated", data=serialize_station(db, station, viewer=viewer))


@router.delete("/{station_id}", response_model=ApiResponse[dict])
def delete_station(
    station_id: int,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    delete_station_for_host(db, host, station_id)
    return ApiResponse(message="Charging station deleted", data={"deleted": True})


@router.put("/{station_id}/schedule", response_model=ApiResponse[List[AvailabilityRuleResponse]])
def put_station_schedule(
    station_id: int,
    rules: List[AvailabilityRuleInput],
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    saved = update_station_schedule(db, host, station_id, rules)
    return ApiResponse(
        message="Availability schedule saved",
        data=[AvailabilityRuleResponse.model_validate(r, from_attributes=True) for r in saved],
    )
