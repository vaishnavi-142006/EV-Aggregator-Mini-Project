from datetime import datetime, timezone
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.exceptions import NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.vehicle import Vehicle
from app.schemas.common import ApiResponse
from app.schemas.vehicle import VehicleCreateRequest, VehicleResponse, VehicleUpdateRequest

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])


def _to_response(v: Vehicle) -> VehicleResponse:
    remaining_range = round(
        Decimal(v.estimated_range_km) * (Decimal(v.current_battery_pct) / Decimal("100")), 2
    )
    return VehicleResponse(
        id=v.id,
        user_id=v.user_id,
        nickname=v.nickname,
        vehicle_category=v.vehicle_category,
        manufacturer=v.manufacturer,
        model=v.model,
        registration_number=v.registration_number,
        battery_capacity_kwh=v.battery_capacity_kwh,
        current_battery_pct=v.current_battery_pct,
        target_battery_pct=v.target_battery_pct,
        max_charging_power_kw=v.max_charging_power_kw,
        supported_connectors=v.supported_connectors,
        estimated_range_km=v.estimated_range_km,
        energy_consumption_kwh_per_km=v.energy_consumption_kwh_per_km,
        estimated_remaining_range_km=remaining_range,
        is_primary=v.is_primary,
        created_at=v.created_at,
    )


@router.get("", response_model=ApiResponse[List[VehicleResponse]])
def list_my_vehicles(
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Vehicle)
        .filter(Vehicle.user_id == current_user.id, Vehicle.is_deleted.is_(False))
        .order_by(Vehicle.is_primary.desc(), Vehicle.created_at.desc())
        .all()
    )
    return ApiResponse(data=[_to_response(v) for v in items])


@router.post("", response_model=ApiResponse[VehicleResponse], status_code=status.HTTP_201_CREATED)
def create_vehicle(
    payload: VehicleCreateRequest,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    existing_count = (
        db.query(Vehicle)
        .filter(Vehicle.user_id == current_user.id, Vehicle.is_deleted.is_(False))
        .count()
    )
    is_primary = payload.is_primary or existing_count == 0
    if is_primary:
        db.query(Vehicle).filter(Vehicle.user_id == current_user.id).update({"is_primary": False})

    vehicle = Vehicle(
        user_id=current_user.id,
        nickname=payload.nickname,
        vehicle_category=payload.vehicle_category,
        manufacturer=payload.manufacturer,
        model=payload.model,
        registration_number=payload.registration_number,
        battery_capacity_kwh=payload.battery_capacity_kwh,
        current_battery_pct=payload.current_battery_pct,
        target_battery_pct=payload.target_battery_pct,
        max_charging_power_kw=payload.max_charging_power_kw,
        supported_connectors=payload.supported_connectors,
        estimated_range_km=payload.estimated_range_km,
        energy_consumption_kwh_per_km=payload.energy_consumption_kwh_per_km,
        is_primary=is_primary,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return ApiResponse(message="Vehicle added successfully", data=_to_response(vehicle))


@router.patch("/{vehicle_id}", response_model=ApiResponse[VehicleResponse])
def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdateRequest,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.id == vehicle_id, Vehicle.user_id == current_user.id, Vehicle.is_deleted.is_(False))
        .first()
    )
    if not vehicle:
        raise NotFoundError("Vehicle not found")

    updates = payload.model_dump(exclude_unset=True)
    if updates.get("is_primary"):
        db.query(Vehicle).filter(Vehicle.user_id == current_user.id).update({"is_primary": False})
    for k, val in updates.items():
        setattr(vehicle, k, val)
    db.commit()
    db.refresh(vehicle)
    return ApiResponse(message="Vehicle updated", data=_to_response(vehicle))


@router.delete("/{vehicle_id}", response_model=ApiResponse[dict])
def delete_vehicle(
    vehicle_id: int,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.id == vehicle_id, Vehicle.user_id == current_user.id, Vehicle.is_deleted.is_(False))
        .first()
    )
    if not vehicle:
        raise NotFoundError("Vehicle not found")
    vehicle.is_deleted = True
    vehicle.deleted_at = datetime.now(timezone.utc)
    vehicle.is_primary = False
    db.commit()
    return ApiResponse(message="Vehicle removed", data={"deleted": True})
