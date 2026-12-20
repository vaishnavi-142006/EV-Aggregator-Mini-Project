import asyncio
import logging
from decimal import Decimal
from app.database.connection import SessionLocal
from app.models.booking import ChargingSession
from app.models.finance import PricingHistory, PricingSetting
from app.models.station import ChargingStation
from app.services.timing import expire_requests
from app.services.session_service import _compute_and_refresh_session
from app.services.pricing_service import compute_smart_price_recommendation


def tick():
    with SessionLocal() as db:
        expire_requests(db)
        for (sid,) in db.query(ChargingSession.id).filter_by(status="active").all():
            session = (
                db.query(ChargingSession).filter_by(id=sid, status="active").with_for_update().first()
            )
            if session:
                _compute_and_refresh_session(db, session)
        pairs = (
            db.query(ChargingStation, PricingSetting)
            .join(PricingSetting, PricingSetting.station_id == ChargingStation.id)
            .filter(
                PricingSetting.auto_pricing_enabled.is_(True),
                ChargingStation.is_active.is_(True),
                ChargingStation.is_deleted.is_(False),
            )
            .with_for_update()
            .all()
        )
        for station, settings in pairs:
            rec = compute_smart_price_recommendation(db, station, settings)
            price = Decimal(str(rec["suggested_price_per_kwh"]))
            if price == station.price_per_kwh or price > settings.max_price_per_kwh:
                continue
            db.add(
                PricingHistory(
                    station_id=station.id,
                    old_price_per_kwh=station.price_per_kwh,
                    applied_price_per_kwh=price,
                    suggested_price_per_kwh=price,
                    reason_summary=" ".join(rec["reasons"]),
                    applied_by="auto",
                )
            )
            station.price_per_kwh = price
        db.commit()


async def run():
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Maintenance deferred (%s). Run the database doctor.", type(exc).__name__
            )
        await asyncio.sleep(60)
