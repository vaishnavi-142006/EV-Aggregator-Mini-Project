from datetime import timedelta
import uuid
from datetime import datetime, timezone
from app.services.timing import IST
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.models.ai_energy import EnergyRecord
from app.models.auth import User
from app.models.booking import Booking, ChargingSession, ReservedSlot
from app.models.host import Host
from app.models.station import ChargerConnector, ChargingStation
from app.models.vehicle import Vehicle
from app.schemas.session import ChargingSessionResponse
from app.services.audit_service import record_audit_log
from app.services.hardware_interface import get_hardware_adapter
from app.services.notification_service import create_notification


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def estimated_solar(station, started, seconds, billable):
    """Upper estimate for a dedicated array during the 09:00–17:00 IST solar window."""
    if not station.has_solar or seconds <= 0:
        return Decimal("0.000")
    start = _ensure_utc(started).astimezone(IST)
    end = start + timedelta(seconds=seconds)
    dawn = start.replace(hour=9, minute=0, second=0, microsecond=0)
    usable = sum(
        max(0, (min(end, d + timedelta(hours=8)) - max(start, d)).total_seconds())
        for d in (dawn, dawn + timedelta(days=1))
    )
    share = Decimal(str(usable / seconds))
    return min(
        billable * share, Decimal(str(station.solar_capacity_kw or 0)) * Decimal(str(usable / 3600))
    ).quantize(Decimal("0.001"))


def _compute_and_refresh_session(
    db: Session, session_obj: ChargingSession, auto_complete: bool = True
) -> ChargingSession:
    booking = db.query(Booking).filter(Booking.id == session_obj.booking_id).first()
    vehicle = db.query(Vehicle).filter(Vehicle.id == session_obj.vehicle_id).first()
    station = db.query(ChargingStation).filter(ChargingStation.id == session_obj.station_id).first()
    if not booking or not vehicle or not station:
        return session_obj

    if session_obj.status == "active":
        now = datetime.now(timezone.utc)
        limit = max(
            0,
            int(
                (
                    _ensure_utc(booking.end_time)
                    - max(_ensure_utc(session_obj.started_at), _ensure_utc(booking.start_time))
                ).total_seconds()
            ),
        )
        real_elapsed = int(max(0, (now - _ensure_utc(session_obj.started_at)).total_seconds()))
        total_elapsed = min(limit, real_elapsed + session_obj.simulated_extra_seconds)

        adapter = get_hardware_adapter()
        reading = adapter.read_telemetry(
            initial_battery_pct=session_obj.initial_battery_pct,
            target_battery_pct=session_obj.target_battery_pct,
            battery_capacity_kwh=vehicle.battery_capacity_kwh,
            effective_power_kw=session_obj.effective_power_kw,
            elapsed_seconds=total_elapsed,
        )

        eff = session_obj.charging_efficiency or Decimal(str(settings.DEFAULT_CHARGING_EFFICIENCY))
        billable = (reading.energy_delivered_kwh / eff).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        cost = (billable * session_obj.rate_per_kwh).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Carbon savings compared to petrol ICE car (~6.5 km/kWh * petrol CO2 - grid/solar CO2)
        km_driven = reading.energy_delivered_kwh / max(
            Decimal("0.01"), vehicle.energy_consumption_kwh_per_km
        )
        petrol_co2 = km_driven * Decimal(str(settings.PETROL_CO2_KG_PER_KM))
        solar = estimated_solar(station, session_obj.started_at, total_elapsed, billable)
        ev_co2 = (billable - solar) * Decimal(str(settings.GRID_CO2_KG_PER_KWH)) + solar * Decimal(
            str(settings.SOLAR_CO2_KG_PER_KWH)
        )
        carbon_saved = max(Decimal("0.000"), (petrol_co2 - ev_co2).quantize(Decimal("0.001")))

        session_obj.elapsed_seconds = total_elapsed
        session_obj.current_battery_pct = reading.battery_pct
        session_obj.energy_delivered_kwh = reading.energy_delivered_kwh
        session_obj.billable_energy_kwh = billable
        session_obj.total_cost_inr = cost
        session_obj.carbon_saved_kg = carbon_saved

        if auto_complete and (
            total_elapsed >= limit or reading.battery_pct >= session_obj.target_battery_pct
        ):
            _finalize_session(db, session_obj, booking, vehicle, station)
        else:
            db.commit()
            db.refresh(session_obj)
    return session_obj


def _finalize_session(
    db: Session,
    session_obj: ChargingSession,
    booking: Booking,
    vehicle: Vehicle,
    station: ChargingStation,
) -> None:
    session_obj.status = "completed"
    session_obj.ended_at = datetime.now(timezone.utc)
    booking.status = "completed"
    vehicle.current_battery_pct = session_obj.current_battery_pct

    slot = db.query(ReservedSlot).filter(ReservedSlot.booking_id == booking.id).first()
    if slot:
        slot.is_active = False

    # Avoid duplicate energy record if already finalized
    existing_er = db.query(EnergyRecord).filter(EnergyRecord.session_id == session_obj.id).first()
    if not existing_er:
        solar_kwh = estimated_solar(
            station, session_obj.started_at, session_obj.elapsed_seconds, session_obj.billable_energy_kwh
        )
        grid_kwh = session_obj.billable_energy_kwh - solar_kwh
        hr = _ensure_utc(session_obj.started_at).astimezone(IST).hour
        is_peak = hr in {8, 9, 10, 18, 19, 20, 21}
        db.add(
            EnergyRecord(
                user_id=session_obj.user_id,
                host_id=booking.host_id,
                station_id=station.id,
                session_id=session_obj.id,
                energy_kwh=session_obj.billable_energy_kwh,
                solar_energy_kwh=solar_kwh,
                grid_energy_kwh=grid_kwh,
                estimated_cost_inr=session_obj.total_cost_inr,
                carbon_saved_kg=session_obj.carbon_saved_kg,
                is_peak_hour=is_peak,
                recorded_at=session_obj.ended_at,
            )
        )

    create_notification(
        db,
        user_id=session_obj.user_id,
        event_type="charging_completed",
        title="Charging Session Completed",
        message=f"Session {session_obj.session_code} completed ({session_obj.billable_energy_kwh} kWh, INR {session_obj.total_cost_inr}). Please complete payment.",
        related_entity_type="charging_session",
        related_entity_id=session_obj.id,
    )
    host = db.query(Host).filter(Host.id == booking.host_id).first()
    if host:
        create_notification(
            db,
            user_id=host.user_id,
            event_type="charging_completed",
            title="Host Charging Session Completed",
            message=f"Session {session_obj.session_code} at {station.name} finished. Awaiting user payment of INR {session_obj.total_cost_inr}.",
            related_entity_type="charging_session",
            related_entity_id=session_obj.id,
        )
    db.commit()
    db.refresh(session_obj)


def serialize_session(db: Session, s: ChargingSession) -> ChargingSessionResponse:
    booking = (
        db.query(Booking).options(joinedload(Booking.payment)).filter(Booking.id == s.booking_id).first()
    )
    station = db.query(ChargingStation).filter(ChargingStation.id == s.station_id).first()
    vehicle = db.query(Vehicle).filter(Vehicle.id == s.vehicle_id).first()

    total_span = max(Decimal("1"), s.target_battery_pct - s.initial_battery_pct)
    gained = max(Decimal("0"), s.current_battery_pct - s.initial_battery_pct)
    progress = min(Decimal("100.00"), ((gained / total_span) * Decimal("100")).quantize(Decimal("0.01")))

    rem_seconds = 0
    if s.status == "active" and vehicle and s.effective_power_kw > 0:
        rem_pct = max(Decimal("0"), s.target_battery_pct - s.current_battery_pct)
        rem_kwh = vehicle.battery_capacity_kwh * (rem_pct / Decimal("100"))
        rem_seconds = int((rem_kwh / s.effective_power_kw) * Decimal("3600"))

    return ChargingSessionResponse(
        id=s.id,
        session_code=s.session_code,
        booking_id=s.booking_id,
        booking_reference=booking.booking_reference if booking else "",
        user_id=s.user_id,
        station_id=s.station_id,
        station_name=station.name if station else "Station",
        station_city=station.city if station else "",
        vehicle_id=s.vehicle_id,
        vehicle_label=f"{vehicle.manufacturer} {vehicle.model}" if vehicle else "EV",
        battery_capacity_kwh=vehicle.battery_capacity_kwh if vehicle else Decimal("40"),
        status=s.status,
        is_simulated=s.is_simulated,
        hardware_source=s.hardware_source,
        started_at=s.started_at,
        ended_at=s.ended_at,
        elapsed_seconds=s.elapsed_seconds,
        remaining_estimated_seconds=rem_seconds,
        initial_battery_pct=s.initial_battery_pct,
        current_battery_pct=s.current_battery_pct,
        target_battery_pct=s.target_battery_pct,
        progress_pct=progress,
        effective_power_kw=s.effective_power_kw,
        charging_efficiency=s.charging_efficiency,
        energy_delivered_kwh=s.energy_delivered_kwh,
        billable_energy_kwh=s.billable_energy_kwh,
        rate_per_kwh=s.rate_per_kwh,
        total_cost_inr=s.total_cost_inr,
        carbon_saved_kg=s.carbon_saved_kg,
        has_solar=station.has_solar if station else False,
        payment_status=booking.payment.status if booking and booking.payment else None,
    )


def start_charging_session(db: Session, actor: User, booking_id: int) -> ChargingSession:
    booking = db.query(Booking).filter(Booking.id == booking_id).with_for_update().first()
    if not booking:
        raise NotFoundError("Booking not found")

    role_name = actor.role.name if actor.role else ""
    host = db.query(Host).filter(Host.id == booking.host_id).first()
    is_owner = booking.user_id == actor.id
    is_station_host = bool(host and host.user_id == actor.id)
    if not (is_owner or is_station_host or role_name == "admin"):
        raise ForbiddenError("Not authorized to start charging for this booking")

    now = datetime.now(timezone.utc)
    if not host or host.verification_status != "approved":
        raise ForbiddenError("This host cannot start sessions.")
    if now >= _ensure_utc(booking.end_time) or (
        now < _ensure_utc(booking.start_time) and not settings.demo_mode
    ):
        raise AppException("Start charging during the booked time window.")
    if booking.status != "accepted":
        raise AppException(
            f"Charging can only start for 'accepted' bookings (current: '{booking.status}')."
        )

    existing = db.query(ChargingSession).filter(ChargingSession.booking_id == booking.id).first()
    if existing:
        raise ConflictError("A charging session already exists for this booking.")

    station = db.query(ChargingStation).filter(ChargingStation.id == booking.station_id).first()
    connector = db.query(ChargerConnector).filter(ChargerConnector.id == booking.connector_id).first()
    vehicle = db.query(Vehicle).filter(Vehicle.id == booking.vehicle_id).first()
    if not station or not connector or not vehicle:
        raise NotFoundError("Related station, connector, or vehicle missing")

    if (
        not station.is_active
        or station.is_deleted
        or station.availability_status in {"offline", "maintenance"}
        or connector.status in {"offline", "maintenance"}
    ):
        raise AppException("Charger is unavailable. Contact the host.")
    effective_power = min(connector.max_power_kw, vehicle.max_charging_power_kw, station.power_rating_kw)
    adapter = get_hardware_adapter()
    adapter.start_transaction(station.id, connector.id, booking.booking_reference)

    session_obj = ChargingSession(
        session_code=f"CHG-{uuid.uuid4().hex[:8].upper()}",
        booking_id=booking.id,
        user_id=booking.user_id,
        station_id=station.id,
        vehicle_id=vehicle.id,
        status="active",
        is_simulated=True,
        hardware_source="simulator",
        started_at=datetime.now(timezone.utc),
        initial_battery_pct=booking.initial_battery_pct,
        current_battery_pct=booking.initial_battery_pct,
        target_battery_pct=booking.target_battery_pct,
        effective_power_kw=effective_power,
        charging_efficiency=Decimal(str(settings.DEFAULT_CHARGING_EFFICIENCY)),
        rate_per_kwh=booking.agreed_price_per_kwh,
    )
    booking.status = "charging"
    db.add(session_obj)
    db.flush()

    create_notification(
        db,
        user_id=booking.user_id,
        event_type="charging_started",
        title="Charging Session Started",
        message=f"Simulated charging started at {station.name} ({effective_power} kW).",
        related_entity_type="charging_session",
        related_entity_id=session_obj.id,
    )
    if host:
        create_notification(
            db,
            user_id=host.user_id,
            event_type="charging_started",
            title="Charger In Use",
            message=f"Session {session_obj.session_code} started at {station.name}.",
            related_entity_type="charging_session",
            related_entity_id=session_obj.id,
        )
    record_audit_log(
        db,
        action="SESSION_STARTED",
        entity_type="charging_session",
        entity_id=str(session_obj.id),
        actor_user_id=actor.id,
    )
    db.commit()
    db.refresh(session_obj)
    return session_obj


def get_authorized_session(db: Session, actor: User, session_id: int) -> ChargingSession:
    s = db.query(ChargingSession).filter(ChargingSession.id == session_id).with_for_update().first()
    if not s:
        raise NotFoundError("Charging session not found")
    role_name = actor.role.name if actor.role else ""
    booking = db.query(Booking).filter(Booking.id == s.booking_id).first()
    host = db.query(Host).filter(Host.id == booking.host_id).first() if booking else None
    if role_name != "admin" and s.user_id != actor.id and (not host or host.user_id != actor.id):
        raise ForbiddenError("You are not authorized to view this charging session")
    return _compute_and_refresh_session(db, s)


def fast_forward_demo_session(db: Session, actor: User, session_id: int, minutes: int) -> ChargingSession:
    if not settings.demo_mode:
        raise ForbiddenError("Fast-forward simulation is restricted to demonstration mode.")
    s = get_authorized_session(db, actor, session_id)
    if s.status != "active":
        raise AppException("Can only fast-forward an active charging session.")
    s.simulated_extra_seconds += minutes * 60
    db.commit()
    return _compute_and_refresh_session(db, s)


def stop_charging_session(db: Session, actor: User, session_id: int) -> ChargingSession:
    s = get_authorized_session(db, actor, session_id)
    if s.status != "active":
        return s
    booking = db.query(Booking).filter(Booking.id == s.booking_id).first()
    vehicle = db.query(Vehicle).filter(Vehicle.id == s.vehicle_id).first()
    station = db.query(ChargingStation).filter(ChargingStation.id == s.station_id).first()
    _finalize_session(db, s, booking, vehicle, station)
    record_audit_log(
        db,
        action="SESSION_STOPPED",
        entity_type="charging_session",
        entity_id=str(s.id),
        actor_user_id=actor.id,
    )
    db.commit()
    db.refresh(s)
    return s
