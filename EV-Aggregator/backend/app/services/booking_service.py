import uuid
from app.services.timing import IST, service_window, within_schedule, expire_requests, occupied_peak
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Lock
from typing import List

_connector_locks: dict[int, Lock] = defaultdict(Lock)
_connector_locks_guard = Lock()


def _get_connector_lock(connector_id: int) -> Lock:
    with _connector_locks_guard:
        return _connector_locks[connector_id]


from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.models.auth import User
from app.models.booking import Booking, ReservedSlot
from app.models.host import Host
from app.models.station import ChargerAvailability, ChargerConnector, ChargingStation
from app.models.vehicle import Vehicle
from app.schemas.booking import BookingCreateRequest, BookingResponse, TimeSlotAvailability
from app.services.audit_service import record_audit_log
from app.services.calculator_service import compute_charging_metrics
from app.services.notification_service import create_notification, emit_notification_ws

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _build_booking_response(
    b: Booking,
    user: User | None,
    host: Host | None,
    station: ChargingStation | None,
    connector: ChargerConnector | None,
    vehicle: Vehicle | None,
    viewer: User | None = None,
) -> BookingResponse:
    host_name = "Host"
    if host:
        host_name = host.business_name or (
            host.user.profile.full_name if host.user and host.user.profile else "Host"
        )

    # Mask private address until accepted/charging/completed/paid unless viewer is host or admin
    show_exact = False
    if station:
        if station.property_type == "public" or b.status in {
            "accepted",
            "charging",
            "completed",
            "paid",
            "refunded",
        }:
            show_exact = True
        elif viewer and (
            (viewer.role and viewer.role.name == "admin") or (host and host.user_id == viewer.id)
        ):
            show_exact = True

    addr = ""
    if station:
        addr = station.address if show_exact else f"{station.approx_area}, {station.city}"

    return BookingResponse(
        id=b.id,
        booking_reference=b.booking_reference,
        user_id=b.user_id,
        user_name=user.profile.full_name if user and user.profile else (user.email if user else None),
        host_id=b.host_id,
        host_name=host_name,
        station_id=b.station_id,
        station_name=station.name if station else "Station",
        station_city=station.city if station else "",
        station_address=addr,
        connector_id=b.connector_id,
        connector_type=connector.connector_type if connector else "",
        vehicle_id=b.vehicle_id,
        vehicle_label=f"{vehicle.manufacturer} {vehicle.model}" if vehicle else "EV",
        start_time=_ensure_utc(b.start_time),
        end_time=_ensure_utc(b.end_time),
        duration_minutes=b.duration_minutes,
        initial_battery_pct=b.initial_battery_pct,
        target_battery_pct=b.target_battery_pct,
        estimated_energy_kwh=b.estimated_energy_kwh,
        agreed_price_per_kwh=b.agreed_price_per_kwh,
        estimated_cost_inr=b.estimated_cost_inr,
        final_cost_inr=b.session.total_cost_inr if b.session else None,
        status=b.status,
        host_remarks=b.host_remarks,
        cancellation_reason=b.cancellation_reason,
        session_id=b.session.id if b.session else None,
        payment_id=b.payment.id if b.payment else None,
        payment_status=b.payment.status if b.payment else None,
        created_at=b.created_at,
    )


def serialize_bookings_batch(
    db: Session,
    bookings: list[Booking],
    viewer: User | None = None,
    *,
    preloaded_users: dict[int, User] | None = None,
    preloaded_hosts: dict[int, Host] | None = None,
    preloaded_stations: dict[int, ChargingStation] | None = None,
    preloaded_connectors: dict[int, ChargerConnector] | None = None,
    preloaded_vehicles: dict[int, Vehicle] | None = None,
) -> list[BookingResponse]:
    if not bookings:
        return []
    user_ids = {b.user_id for b in bookings}
    host_ids = {b.host_id for b in bookings}
    station_ids = {b.station_id for b in bookings}
    connector_ids = {b.connector_id for b in bookings}
    vehicle_ids = {b.vehicle_id for b in bookings}

    users = dict(preloaded_users) if preloaded_users else {}
    missing_users = user_ids - users.keys()
    if missing_users:
        for u in (
            db.query(User).options(joinedload(User.profile)).filter(User.id.in_(missing_users)).all()
        ):
            users[u.id] = u

    hosts = dict(preloaded_hosts) if preloaded_hosts else {}
    missing_hosts = host_ids - hosts.keys()
    if missing_hosts:
        for h in (
            db.query(Host)
            .options(joinedload(Host.user).joinedload(User.profile))
            .filter(Host.id.in_(missing_hosts))
            .all()
        ):
            hosts[h.id] = h

    stations = dict(preloaded_stations) if preloaded_stations else {}
    missing_stations = station_ids - stations.keys()
    if missing_stations:
        for s in db.query(ChargingStation).filter(ChargingStation.id.in_(missing_stations)).all():
            stations[s.id] = s

    connectors = dict(preloaded_connectors) if preloaded_connectors else {}
    missing_connectors = connector_ids - connectors.keys()
    if missing_connectors:
        for c in db.query(ChargerConnector).filter(ChargerConnector.id.in_(missing_connectors)).all():
            connectors[c.id] = c

    vehicles = dict(preloaded_vehicles) if preloaded_vehicles else {}
    missing_vehicles = vehicle_ids - vehicles.keys()
    if missing_vehicles:
        for v in db.query(Vehicle).filter(Vehicle.id.in_(missing_vehicles)).all():
            vehicles[v.id] = v

    return [
        _build_booking_response(
            b,
            users.get(b.user_id),
            hosts.get(b.host_id),
            stations.get(b.station_id),
            connectors.get(b.connector_id),
            vehicles.get(b.vehicle_id),
            viewer=viewer,
        )
        for b in bookings
    ]


def serialize_booking(
    db: Session,
    b: Booking,
    viewer: User | None = None,
    *,
    preloaded_users: dict[int, User] | None = None,
    preloaded_hosts: dict[int, Host] | None = None,
) -> BookingResponse:
    return serialize_bookings_batch(
        db,
        [b],
        viewer=viewer,
        preloaded_users=preloaded_users,
        preloaded_hosts=preloaded_hosts,
    )[0]


def get_station_day_slots(
    db: Session,
    station_id: int,
    target_date: date,
    connector_id: int | None = None,
    duration: int = 60,
) -> List[TimeSlotAvailability]:
    expire_requests(db)
    station = (
        db.query(ChargingStation)
        .options(joinedload(ChargingStation.connectors))
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")

    connector = None
    if connector_id:
        connector = next((c for c in station.connectors if c.id == connector_id), None)
    elif station.connectors:
        connector = station.connectors[0]

    if not connector:
        raise NotFoundError("No connector found for this station")

    if (
        not station.host
        or station.host.verification_status != "approved"
        or station.host.user.is_suspended
        or not station.host.user.is_active
    ):
        return []
    window = service_window(station, target_date)
    if not window or duration > station.max_booking_minutes:
        return []
    ist = IST
    day_start, day_end = window
    active_slots = (
        db.query(ReservedSlot)
        .filter(
            ReservedSlot.connector_id == connector.id,
            ReservedSlot.is_active.is_(True),
            ReservedSlot.start_time < day_end,
            ReservedSlot.end_time > day_start,
        )
        .all()
    )
    active_bookings = (
        db.query(Booking)
        .filter(
            Booking.connector_id == connector.id,
            Booking.status.in_(["pending", "accepted", "charging"]),
            Booking.start_time < day_end,
            Booking.end_time > day_start,
        )
        .all()
    )
    slot_booking_ids = {s.booking_id for s in active_slots}
    occupied_windows = [(_ensure_utc(s.start_time), _ensure_utc(s.end_time)) for s in active_slots] + [
        (_ensure_utc(b.start_time), _ensure_utc(b.end_time))
        for b in active_bookings
        if b.id not in slot_booking_ids
    ]

    slots: List[TimeSlotAvailability] = []
    cursor = day_start
    now = datetime.now(timezone.utc)
    while cursor + timedelta(minutes=duration) <= day_end:
        slot_end = cursor + timedelta(minutes=duration)
        booked = occupied_peak(occupied_windows, cursor, slot_end)
        free = max(0, connector.port_count - booked)
        local_start = cursor.astimezone(ist)
        local_end = slot_end.astimezone(ist)
        is_avail = (
            free > 0
            and cursor > now
            and station.is_active
            and station.availability_status not in ("offline", "maintenance")
            and connector.status not in ("offline", "maintenance")
        )
        slots.append(
            TimeSlotAvailability(
                start_time=cursor,
                end_time=slot_end,
                label=f"{local_start.strftime('%H:%M')} - {local_end.strftime('%H:%M')}",
                available_ports=free,
                total_ports=connector.port_count,
                is_available=is_avail,
            )
        )
        cursor += timedelta(minutes=30)
    return slots


def create_booking_with_context(
    db: Session, user: User, payload: BookingCreateRequest
) -> tuple[Booking, ChargingStation, ChargerConnector, Vehicle]:
    expire_requests(db)
    start_dt = _ensure_utc(payload.start_time)
    end_dt = start_dt + timedelta(minutes=payload.duration_minutes)

    if start_dt < datetime.now(timezone.utc):
        raise AppException("Booking start time cannot be in the past.")
    if payload.target_battery_pct <= payload.initial_battery_pct:
        raise AppException("Target battery percentage must exceed initial battery percentage.")

    station = (
        db.query(ChargingStation)
        .options(
            joinedload(ChargingStation.host).joinedload(Host.user).joinedload(User.profile),
            joinedload(ChargingStation.availability_rules),
        )
        .filter(ChargingStation.id == payload.station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not station:
        raise NotFoundError("Charging station not found")
    if not station.is_active or station.availability_status in {"offline", "maintenance"}:
        raise AppException("This charging station is currently unavailable for bookings.")
    if (
        not station.host
        or station.host.verification_status != "approved"
        or not station.host.user.is_active
        or station.host.user.is_suspended
        or station.host.user.is_deleted
    ):
        raise ForbiddenError("Bookings are not permitted because the host is not verified and approved.")
    if payload.duration_minutes > station.max_booking_minutes:
        raise AppException(
            f"Maximum booking duration for this charger is {station.max_booking_minutes} minutes."
        )

    if not within_schedule(station, start_dt, end_dt):
        raise AppException("The full reservation must fit within the charger schedule (IST).")

    # Validate vehicle ownership & compatibility
    vehicle = (
        db.query(Vehicle)
        .filter(
            Vehicle.id == payload.vehicle_id, Vehicle.user_id == user.id, Vehicle.is_deleted.is_(False)
        )
        .first()
    )
    if not vehicle:
        raise NotFoundError("Selected vehicle not found in your account")

    supported_vehicles = [v.strip().lower() for v in station.supported_vehicles.split(",")]
    if vehicle.vehicle_category.lower() not in supported_vehicles:
        raise AppException(f"Station does not support {vehicle.vehicle_category} vehicles.")

    # Serialize concurrent reservations by this driver across stations on PostgreSQL.
    db.query(User.id).filter(User.id == user.id).with_for_update().one()
    # Lock connector in-process AND at DB row level (SELECT ... FOR UPDATE in PostgreSQL/Supabase)
    with _get_connector_lock(payload.connector_id):
        connector = (
            db.query(ChargerConnector)
            .filter(
                ChargerConnector.id == payload.connector_id, ChargerConnector.station_id == station.id
            )
            .with_for_update()
            .first()
        )
        if not connector:
            raise NotFoundError("Selected connector not found at this station")
        if connector.status in {"offline", "maintenance"}:
            raise AppException("Selected connector is currently offline.")

        vehicle_connectors = [c.strip().lower() for c in vehicle.supported_connectors.split(",")]
        if connector.connector_type.lower() not in vehicle_connectors:
            raise AppException(
                f"Connector '{connector.connector_type}' is incompatible with your vehicle ({vehicle.supported_connectors})."
            )

        # Single query checks both user duplicate booking and connector port capacity
        active_overlaps = (
            db.query(Booking)
            .filter(
                Booking.status.in_(["pending", "accepted", "charging"]),
                Booking.start_time < end_dt,
                Booking.end_time > start_dt,
                (Booking.connector_id == connector.id) | (Booking.user_id == user.id),
            )
            .all()
        )
        duplicate = next(
            (b for b in active_overlaps if b.user_id == user.id),
            None,
        )
        if duplicate:
            ist = timezone(timedelta(hours=5, minutes=30))
            d_start = _ensure_utc(duplicate.start_time).astimezone(ist).strftime("%H:%M")
            d_end = _ensure_utc(duplicate.end_time).astimezone(ist).strftime("%H:%M")
            raise ConflictError(
                f"You already have {duplicate.status} booking {duplicate.booking_reference} ({d_start}–{d_end} IST). Please choose another free slot or manage it in My Bookings."
            )

        overlapping_count = occupied_peak(
            [
                (_ensure_utc(b.start_time), _ensure_utc(b.end_time))
                for b in active_overlaps
                if b.connector_id == connector.id
            ],
            start_dt,
            end_dt,
        )
        if overlapping_count >= connector.port_count:
            raise ConflictError("This time slot is already fully reserved. Please pick another slot.")

        calc = compute_charging_metrics(
            battery_capacity_kwh=vehicle.battery_capacity_kwh,
            current_pct=payload.initial_battery_pct,
            target_pct=payload.target_battery_pct,
            vehicle_max_power_kw=vehicle.max_charging_power_kw,
            charger_power_kw=connector.max_power_kw,
            price_per_kwh=station.price_per_kwh,
            consumption_kwh_per_km=vehicle.energy_consumption_kwh_per_km,
        )

        booking = Booking(
            booking_reference=f"EVA-{uuid.uuid4().hex[:8].upper()}",
            user_id=user.id,
            host_id=station.host_id,
            station_id=station.id,
            connector_id=connector.id,
            vehicle_id=vehicle.id,
            start_time=start_dt,
            end_time=end_dt,
            duration_minutes=payload.duration_minutes,
            initial_battery_pct=payload.initial_battery_pct,
            target_battery_pct=payload.target_battery_pct,
            estimated_energy_kwh=calc["billable_energy_kwh"],
            agreed_price_per_kwh=station.price_per_kwh,
            estimated_cost_inr=calc["estimated_cost_inr"],
            status="pending",
        )
        db.add(booking)
        db.flush()

        db.add(
            ReservedSlot(
                booking_id=booking.id,
                station_id=station.id,
                connector_id=connector.id,
                start_time=start_dt,
                end_time=end_dt,
                is_active=True,
            )
        )
        record_audit_log(
            db,
            action="BOOKING_CREATED",
            entity_type="booking",
            entity_id=str(booking.id),
            actor_user_id=user.id,
            details={"station_id": station.id, "ref": booking.booking_reference},
        )
        notif = create_notification(
            db,
            user_id=station.host.user_id,
            event_type="booking_requested",
            title="New Charging Booking Request",
            message=f"Booking {booking.booking_reference} requested at {station.name} for {payload.duration_minutes} mins.",
            related_entity_type="booking",
            related_entity_id=booking.id,
            flush=False,
            emit_ws=False,
        )
        db.commit()
        if notif is not None:
            emit_notification_ws(notif)
        return booking, station, connector, vehicle


def create_booking(db: Session, user: User, payload: BookingCreateRequest) -> Booking:
    booking, _, _, _ = create_booking_with_context(db, user, payload)
    return booking


def host_accept_booking(db: Session, host: Host, booking_id: int, remarks: str | None = None) -> Booking:
    expire_requests(db)
    booking = db.query(Booking).filter(Booking.id == booking_id).with_for_update().first()
    if not booking:
        raise NotFoundError("Booking not found")
    if booking.host_id != host.id:
        raise ForbiddenError("You can only manage bookings for your own stations")
    if host.verification_status != "approved":
        raise ForbiddenError("Approved host required.")
    if booking.status != "pending":
        raise AppException(f"Cannot accept booking in '{booking.status}' status.")

    station = db.get(ChargingStation, booking.station_id)
    if (
        not station
        or not station.is_active
        or station.is_deleted
        or station.availability_status in {"offline", "maintenance"}
    ):
        raise ConflictError("The station is no longer available.")
    booking.status = "accepted"
    booking.host_remarks = remarks
    booking.accepted_at = datetime.now(timezone.utc)
    notif = create_notification(
        db,
        user_id=booking.user_id,
        event_type="booking_accepted",
        title="Booking Accepted",
        message=f"Your booking {booking.booking_reference} has been accepted by the host. Exact station address is now unlocked.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        flush=False,
        emit_ws=False,
    )
    record_audit_log(
        db,
        action="BOOKING_ACCEPTED",
        entity_type="booking",
        entity_id=str(booking.id),
        actor_user_id=host.user_id,
    )
    db.commit()
    if notif is not None:
        emit_notification_ws(notif)
    return booking


def host_reject_booking(db: Session, host: Host, booking_id: int, remarks: str | None = None) -> Booking:
    booking = db.query(Booking).filter(Booking.id == booking_id).with_for_update().first()
    if not booking:
        raise NotFoundError("Booking not found")
    if booking.host_id != host.id:
        raise ForbiddenError("You can only manage bookings for your own stations")
    if booking.status not in {"pending", "accepted"}:
        raise AppException(f"Cannot reject booking in '{booking.status}' status.")

    booking.status = "rejected"
    booking.host_remarks = remarks or "Rejected by host"
    db.query(ReservedSlot).filter(
        ReservedSlot.booking_id == booking.id,
        ReservedSlot.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    notif = create_notification(
        db,
        user_id=booking.user_id,
        event_type="booking_rejected",
        title="Booking Rejected",
        message=f"Your booking {booking.booking_reference} was rejected. Reason: {booking.host_remarks}",
        related_entity_type="booking",
        related_entity_id=booking.id,
        flush=False,
        emit_ws=False,
    )
    record_audit_log(
        db,
        action="BOOKING_REJECTED",
        entity_type="booking",
        entity_id=str(booking.id),
        actor_user_id=host.user_id,
    )
    db.commit()
    if notif is not None:
        emit_notification_ws(notif)
    return booking


def user_cancel_booking(db: Session, user: User, booking_id: int, reason: str | None = None) -> Booking:
    booking = db.query(Booking).filter(Booking.id == booking_id).with_for_update().first()
    if not booking:
        raise NotFoundError("Booking not found")
    if booking.user_id != user.id:
        raise ForbiddenError("You can only cancel your own bookings")
    if booking.status not in {"pending", "accepted"}:
        raise AppException(f"Cannot cancel booking in '{booking.status}' status.")

    booking.status = "cancelled"
    booking.cancellation_reason = reason or "Cancelled by EV user"
    booking.cancelled_at = datetime.now(timezone.utc)
    db.query(ReservedSlot).filter(
        ReservedSlot.booking_id == booking.id,
        ReservedSlot.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    host = db.query(Host).filter(Host.id == booking.host_id).first()
    notif = None
    if host:
        notif = create_notification(
            db,
            user_id=host.user_id,
            event_type="booking_cancelled",
            title="Booking Cancelled",
            message=f"Booking {booking.booking_reference} was cancelled by the EV user.",
            related_entity_type="booking",
            related_entity_id=booking.id,
            flush=False,
            emit_ws=False,
        )
    record_audit_log(
        db,
        action="BOOKING_CANCELLED",
        entity_type="booking",
        entity_id=str(booking.id),
        actor_user_id=user.id,
    )
    db.commit()
    if notif is not None:
        emit_notification_ws(notif)
    return booking
