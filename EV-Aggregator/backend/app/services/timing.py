"""Scheduling rules shared by discovery, booking, and maintenance."""

from datetime import datetime, timedelta, timezone, time
from sqlalchemy import or_
from app.core.config import settings
from app.models.booking import Booking, ReservedSlot

IST = timezone(timedelta(hours=5, minutes=30), "Asia/Kolkata")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def service_window(station, day):
    weekday = day.weekday()
    if DAYS[weekday] not in {d.strip() for d in station.available_days.split(",")}:
        return None
    rule = next((r for r in station.availability_rules if r.day_of_week == weekday), None)
    if rule and not rule.is_available:
        return None
    start = datetime.combine(day, time.fromisoformat(rule.start_time if rule else station.open_time), IST)
    end = datetime.combine(day, time.fromisoformat(rule.end_time if rule else station.close_time), IST)
    if end <= start:
        end += timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def within_schedule(station, start, end):
    day = start.astimezone(IST).date()
    for d in [day, day - timedelta(days=1)]:
        window = service_window(station, d)
        if window and window[0] <= start < end <= window[1]:
            return True
    return False


def occupied_peak(windows, start, end):
    # A two-hour block overlapping two consecutive one-hour reservations only uses one port.
    events = []
    for a, b in windows:
        if a < end and b > start:
            events.extend([(max(start, a), 1), (min(end, b), -1)])
    used = peak = 0
    for _, delta in sorted(events):
        used += delta
        peak = max(peak, used)
    return peak


def expire_requests(db):
    now = datetime.now(timezone.utc)
    expired = (
        db.query(Booking)
        .filter(
            Booking.status == "pending",
            or_(
                Booking.created_at <= now - timedelta(minutes=max(1, settings.PENDING_MINUTES)),
                Booking.start_time <= now,
            ),
        )
        .order_by(Booking.id)
        .with_for_update()
        .all()
    )
    if expired:
        for booking in expired:
            booking.status = "expired"
        db.query(ReservedSlot).filter(ReservedSlot.booking_id.in_([b.id for b in expired])).update(
            {"is_active": False}, synchronize_session=False
        )
        db.commit()
    return len(expired)
