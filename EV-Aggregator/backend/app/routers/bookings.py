from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_host, get_current_user, require_roles
from app.database.connection import get_db
from app.models.auth import User
from app.models.booking import Booking
from app.models.host import Host
from app.schemas.booking import (
    BookingActionRequest,
    BookingCreateRequest,
    BookingResponse,
    TimeSlotAvailability,
)
from app.schemas.common import ApiResponse
from app.services.booking_service import (
    _build_booking_response,
    create_booking_with_context,
    get_station_day_slots,
    host_accept_booking,
    host_reject_booking,
    serialize_booking,
    serialize_bookings_batch,
    user_cancel_booking,
)

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.get("/stations/{station_id}/slots", response_model=ApiResponse[List[TimeSlotAvailability]])
def station_slots(
    station_id: int,
    slot_date: date = Query(...),
    duration: int = Query(60, ge=15, le=720),
    connector_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    return ApiResponse(data=get_station_day_slots(db, station_id, slot_date, connector_id, duration))


@router.post("", response_model=ApiResponse[BookingResponse], status_code=status.HTTP_201_CREATED)
def book_slot(
    payload: BookingCreateRequest,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    booking, station, connector, vehicle = create_booking_with_context(db, current_user, payload)
    response_dto = _build_booking_response(
        booking,
        current_user,
        station.host,
        station,
        connector,
        vehicle,
        viewer=current_user,
    )
    return ApiResponse(message="Booking request submitted", data=response_dto)


@router.get("/mine", response_model=ApiResponse[List[BookingResponse]])
def my_bookings(
    status_filter: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Booking)
        .options(joinedload(Booking.session), joinedload(Booking.payment))
        .filter(Booking.user_id == current_user.id)
    )
    if status_filter:
        q = q.filter(Booking.status == status_filter)
    items = q.order_by(Booking.created_at.desc()).all()
    return ApiResponse(
        data=serialize_bookings_batch(
            db,
            items,
            viewer=current_user,
            preloaded_users={current_user.id: current_user},
        )
    )


@router.get("/host", response_model=ApiResponse[List[BookingResponse]])
def host_bookings(
    status_filter: Optional[str] = Query(default=None),
    host: Host = Depends(get_current_host),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Booking)
        .options(joinedload(Booking.session), joinedload(Booking.payment))
        .filter(Booking.host_id == host.id)
    )
    if status_filter:
        q = q.filter(Booking.status == status_filter)
    items = q.order_by(Booking.created_at.desc()).all()
    return ApiResponse(
        data=serialize_bookings_batch(
            db,
            items,
            viewer=current_user,
            preloaded_hosts={host.id: host},
        )
    )


@router.post("/{booking_id}/accept", response_model=ApiResponse[BookingResponse])
def accept_booking(
    booking_id: int,
    payload: BookingActionRequest = BookingActionRequest(),
    host: Host = Depends(get_current_host),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = host_accept_booking(db, host, booking_id, payload.remarks)
    return ApiResponse(
        message="Booking accepted",
        data=serialize_booking(db, booking, viewer=current_user, preloaded_hosts={host.id: host}),
    )


@router.post("/{booking_id}/reject", response_model=ApiResponse[BookingResponse])
def reject_booking(
    booking_id: int,
    payload: BookingActionRequest = BookingActionRequest(),
    host: Host = Depends(get_current_host),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = host_reject_booking(db, host, booking_id, payload.remarks)
    return ApiResponse(
        message="Booking rejected",
        data=serialize_booking(db, booking, viewer=current_user, preloaded_hosts={host.id: host}),
    )


@router.post("/{booking_id}/cancel", response_model=ApiResponse[BookingResponse])
def cancel_booking(
    booking_id: int,
    payload: BookingActionRequest = BookingActionRequest(),
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    booking = user_cancel_booking(db, current_user, booking_id, payload.remarks)
    return ApiResponse(
        message="Booking cancelled", data=serialize_booking(db, booking, viewer=current_user)
    )
