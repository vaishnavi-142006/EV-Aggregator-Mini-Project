"""
Development database seeding script for EV Aggregator.
Generates clearly labelled fictional demonstration records across:
Davanagere, Bengaluru, Mysuru, Hubballi, and Shivamogga.
Never run automatically in production.
"""

import os
import secrets
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.base import Base
from app.database.connection import SessionLocal, engine
from app.ml.demand_model import train_and_persist_demand_model
from app.models.ai_energy import EnergyRecord
from app.models.auth import User, UserProfile
from app.models.booking import Booking, ChargingSession, ReservedSlot
from app.models.community import Notification, NotificationPreference, Review
from app.models.finance import HostEarning, Payment, PricingSetting
from app.models.host import Host, HostVerification
from app.models.station import ChargerAvailability, ChargerConnector, ChargingStation
from app.models.system import PlatformSetting
from app.models.vehicle import Vehicle
from app.rag.vector_store import get_vector_store
from app.services.auth_service import ensure_default_roles


def seed_database(db: Session, demo_password: str | None = None) -> dict:
    """Populate realistic synthetic demonstration data if not already seeded."""
    roles = ensure_default_roles(db)

    if db.query(ChargingStation).count() > 0:
        return {"seeded": False, "message": "Database already contains charging stations."}

    pwd = demo_password or os.environ.get("EV_DEMO_PASSWORD") or secrets.token_urlsafe(32)
    pwd_hash = hash_password(pwd)

    # 1. Demo Administrator
    admin_user = User(
        public_id=str(uuid.uuid4()),
        email="admin.demo@evaggregator.in",
        password_hash=pwd_hash,
        role_id=roles["admin"].id,
        is_active=True,
        is_email_verified=True,
    )
    db.add(admin_user)
    db.flush()
    db.add(
        UserProfile(
            user_id=admin_user.id,
            full_name="Aarav Deshpande (Demo Admin)",
            city="Davanagere",
            state="Karnataka",
        )
    )
    db.add(NotificationPreference(user_id=admin_user.id))

    # 2. Demo EV Users
    ev_user_1 = User(
        public_id=str(uuid.uuid4()),
        email="user.demo@evaggregator.in",
        password_hash=pwd_hash,
        role_id=roles["ev_user"].id,
        is_active=True,
        is_email_verified=True,
    )
    ev_user_2 = User(
        public_id=str(uuid.uuid4()),
        email="ananya.ev@evaggregator.in",
        password_hash=pwd_hash,
        role_id=roles["ev_user"].id,
        is_active=True,
        is_email_verified=True,
    )
    db.add_all([ev_user_1, ev_user_2])
    db.flush()

    db.add_all(
        [
            UserProfile(
                user_id=ev_user_1.id,
                full_name="Rohan Kulkarni (Demo User)",
                phone="+91-9845001122",
                city="Davanagere",
                state="Karnataka",
            ),
            UserProfile(
                user_id=ev_user_2.id,
                full_name="Ananya Rao",
                phone="+91-9845003344",
                city="Bengaluru",
                state="Karnataka",
            ),
            NotificationPreference(user_id=ev_user_1.id),
            NotificationPreference(user_id=ev_user_2.id),
        ]
    )

    # 3. Vehicles for Demo EV Users
    v1 = Vehicle(
        user_id=ev_user_1.id,
        nickname="Daily Nexon EV",
        vehicle_category="car",
        manufacturer="Tata",
        model="Nexon EV Max",
        registration_number="KA-17-EV-2026",
        battery_capacity_kwh=Decimal("40.50"),
        current_battery_pct=Decimal("32.00"),
        target_battery_pct=Decimal("80.00"),
        max_charging_power_kw=Decimal("50.00"),
        supported_connectors="Type 2,CCS2",
        estimated_range_km=Decimal("350.00"),
        energy_consumption_kwh_per_km=Decimal("0.1250"),
        is_primary=True,
    )
    v2 = Vehicle(
        user_id=ev_user_1.id,
        nickname="City Ather Scooter",
        vehicle_category="scooter",
        manufacturer="Ather",
        model="450X Gen 3",
        registration_number="KA-17-EV-4500",
        battery_capacity_kwh=Decimal("3.70"),
        current_battery_pct=Decimal("45.00"),
        target_battery_pct=Decimal("90.00"),
        max_charging_power_kw=Decimal("3.30"),
        supported_connectors="3-Pin 16A,Bharat AC-001",
        estimated_range_km=Decimal("110.00"),
        energy_consumption_kwh_per_km=Decimal("0.0330"),
        is_primary=False,
    )
    v3 = Vehicle(
        user_id=ev_user_2.id,
        nickname="Highway ZS EV",
        vehicle_category="car",
        manufacturer="MG",
        model="ZS EV",
        registration_number="KA-01-EV-9012",
        battery_capacity_kwh=Decimal("50.30"),
        current_battery_pct=Decimal("28.00"),
        target_battery_pct=Decimal("85.00"),
        max_charging_power_kw=Decimal("60.00"),
        supported_connectors="Type 2,CCS2",
        estimated_range_km=Decimal("420.00"),
        energy_consumption_kwh_per_km=Decimal("0.1300"),
        is_primary=True,
    )
    db.add_all([v1, v2, v3])
    db.flush()

    # 4. Demo Hosts (Approved + Pending)
    host_u1 = User(
        public_id=str(uuid.uuid4()),
        email="host.demo@evaggregator.in",
        password_hash=pwd_hash,
        role_id=roles["charging_host"].id,
        is_active=True,
        is_email_verified=True,
    )
    host_u2 = User(
        public_id=str(uuid.uuid4()),
        email="solarhost.demo@evaggregator.in",
        password_hash=pwd_hash,
        role_id=roles["charging_host"].id,
        is_active=True,
        is_email_verified=True,
    )
    host_u3 = User(
        public_id=str(uuid.uuid4()),
        email="pendinghost.demo@evaggregator.in",
        password_hash=pwd_hash,
        role_id=roles["charging_host"].id,
        is_active=True,
        is_email_verified=True,
    )
    db.add_all([host_u1, host_u2, host_u3])
    db.flush()

    db.add_all(
        [
            UserProfile(
                user_id=host_u1.id,
                full_name="Siddharth Patil (Demo Host)",
                phone="+91-9900112233",
                city="Davanagere",
                state="Karnataka",
            ),
            UserProfile(
                user_id=host_u2.id,
                full_name="Meera Hegde",
                phone="+91-9900445566",
                city="Bengaluru",
                state="Karnataka",
            ),
            UserProfile(
                user_id=host_u3.id,
                full_name="Kiran Gowda",
                phone="+91-9900778899",
                city="Mysuru",
                state="Karnataka",
            ),
            NotificationPreference(user_id=host_u1.id),
            NotificationPreference(user_id=host_u2.id),
            NotificationPreference(user_id=host_u3.id),
        ]
    )

    h1 = Host(
        user_id=host_u1.id,
        business_name="Vidyanagar Solar EV Point (Sample)",
        host_type="home",
        contact_phone="+91-9900112233",
        city="Davanagere",
        state="Karnataka",
        verification_status="approved",
        is_verified_badge=True,
        average_rating=Decimal("4.80"),
        total_reviews=2,
    )
    h2 = Host(
        user_id=host_u2.id,
        business_name="Sahyadri Green Charge Hub (Sample)",
        host_type="commercial",
        contact_phone="+91-9900445566",
        city="Bengaluru",
        state="Karnataka",
        verification_status="approved",
        is_verified_badge=True,
        average_rating=Decimal("4.60"),
        total_reviews=1,
    )
    h3 = Host(
        user_id=host_u3.id,
        business_name="Chamundi Plaza AC Point (Sample)",
        host_type="shop",
        contact_phone="+91-9900778899",
        city="Mysuru",
        state="Karnataka",
        verification_status="pending",
        is_verified_badge=False,
    )
    db.add_all([h1, h2, h3])
    db.flush()

    db.add_all(
        [
            HostVerification(
                host_id=h1.id,
                applicant_name="Siddharth Patil",
                contact_phone="+91-9900112233",
                property_type="home",
                facility_description="Covered residential driveway with 7.4kW Type 2 wallbox + 5kW rooftop solar.",
                parking_details="2 dedicated EV bays",
                ownership_declaration="Demo synthetic residential property ownership declaration",
                safety_earthing_ok=True,
                safety_mcb_ok=True,
                safety_weatherproof_ok=True,
                safety_fire_extinguisher_ok=True,
                consent_accepted=True,
                is_demo_verification=True,
                status="approved",
                admin_remarks="Demo verification approved.",
                reviewed_by_user_id=admin_user.id,
                reviewed_at=datetime.now(timezone.utc) - timedelta(days=10),
            ),
            HostVerification(
                host_id=h2.id,
                applicant_name="Meera Hegde",
                contact_phone="+91-9900445566",
                property_type="commercial",
                facility_description="Commercial solar-backed DC & AC EV charging hub.",
                parking_details="4 wide parking bays",
                ownership_declaration="Demo synthetic commercial lease agreement",
                safety_earthing_ok=True,
                safety_mcb_ok=True,
                safety_weatherproof_ok=True,
                safety_fire_extinguisher_ok=True,
                consent_accepted=True,
                is_demo_verification=True,
                status="approved",
                admin_remarks="Approved for demonstration.",
                reviewed_by_user_id=admin_user.id,
                reviewed_at=datetime.now(timezone.utc) - timedelta(days=8),
            ),
            HostVerification(
                host_id=h3.id,
                applicant_name="Kiran Gowda",
                contact_phone="+91-9900778899",
                property_type="shop",
                facility_description="Retail store front 11kW AC charger awaiting admin review.",
                parking_details="1 front bay",
                ownership_declaration="Demo synthetic shop license",
                safety_earthing_ok=True,
                safety_mcb_ok=True,
                safety_weatherproof_ok=True,
                safety_fire_extinguisher_ok=False,
                consent_accepted=True,
                is_demo_verification=True,
                status="pending",
            ),
        ]
    )

    # 5. Fictional Demonstration Charging Stations across 5 Karnataka cities
    sample_stations = [
        (
            h1,
            "Vidyanagar Home Solar Charger (Demo)",
            "home",
            "fast_ac",
            "AC",
            Decimal("7.40"),
            Decimal("7.50"),
            Decimal("12.50"),
            "14th Cross, Vidyanagar, Davanagere 577005",
            "Vidyanagar",
            "Davanagere",
            Decimal("14.4644000"),
            Decimal("75.9218000"),
            True,
            Decimal("5.00"),
            "car,scooter,motorcycle",
            "Covered Parking,WiFi,CCTV",
            [("Type 2", "AC", Decimal("7.40"), 1), ("3-Pin 16A", "AC", Decimal("3.30"), 1)],
        ),
        (
            h1,
            "PB Road Express DC Plaza (Demo)",
            "public",
            "fast_dc",
            "DC",
            Decimal("30.00"),
            Decimal("9.00"),
            Decimal("17.50"),
            "Near Shamanur Circle, PB Road, Davanagere",
            "Shamanur",
            "Davanagere",
            Decimal("14.4519000"),
            Decimal("75.9082000"),
            False,
            Decimal("0.00"),
            "car,commercial",
            "Cafe,Restroom,24x7 Security",
            [("CCS2", "DC", Decimal("30.00"), 2), ("Type 2", "AC", Decimal("11.00"), 1)],
        ),
        (
            h1,
            "Bapuji Campus Community AC (Demo)",
            "shop",
            "slow_ac",
            "AC",
            Decimal("3.30"),
            Decimal("7.00"),
            Decimal("11.00"),
            "MCC B Block, Davanagere",
            "MCC B Block",
            "Davanagere",
            Decimal("14.4695000"),
            Decimal("75.9154000"),
            True,
            Decimal("3.00"),
            "scooter,motorcycle,three_wheeler,car",
            "Waiting Lounge,Tea Stall",
            [("Bharat AC-001", "AC", Decimal("3.30"), 2), ("3-Pin 16A", "AC", Decimal("3.30"), 2)],
        ),
        (
            h2,
            "Indiranagar Green Grid Hub (Demo)",
            "commercial",
            "fast_dc",
            "DC",
            Decimal("60.00"),
            Decimal("9.50"),
            Decimal("18.50"),
            "100 Feet Road, Indiranagar, Bengaluru",
            "Indiranagar",
            "Bengaluru",
            Decimal("12.9784000"),
            Decimal("77.6408000"),
            True,
            Decimal("12.00"),
            "car,commercial",
            "Cafe,WiFi,Restroom,Valet",
            [("CCS2", "DC", Decimal("60.00"), 2), ("Type 2", "AC", Decimal("22.00"), 1)],
        ),
        (
            h2,
            "Mysuru Heritage Solar Station (Demo)",
            "public",
            "fast_ac",
            "AC",
            Decimal("11.00"),
            Decimal("7.80"),
            Decimal("13.50"),
            "Kalidasa Road, VV Mohalla, Mysuru",
            "VV Mohalla",
            "Mysuru",
            Decimal("12.3189000"),
            Decimal("76.6251000"),
            True,
            Decimal("6.50"),
            "car,scooter,motorcycle",
            "Covered Parking,Restroom",
            [("Type 2", "AC", Decimal("11.00"), 2), ("3-Pin 16A", "AC", Decimal("3.30"), 1)],
        ),
        (
            h2,
            "Hubballi Vidyanagar Highway DC (Demo)",
            "commercial",
            "fast_dc",
            "DC",
            Decimal("50.00"),
            Decimal("8.80"),
            Decimal("17.00"),
            "Gokul Road, Hubballi",
            "Gokul Road",
            "Hubballi",
            Decimal("15.3647000"),
            Decimal("75.1240000"),
            False,
            Decimal("0.00"),
            "car,commercial",
            "Food Court,CCTV,Air Pump",
            [("CCS2", "DC", Decimal("50.00"), 2)],
        ),
        (
            h1,
            "Shivamogga Malnad Eco Point (Demo)",
            "shop",
            "fast_ac",
            "AC",
            Decimal("7.40"),
            Decimal("7.20"),
            Decimal("12.00"),
            "BH Road, Vinoba Nagar, Shivamogga",
            "Vinoba Nagar",
            "Shivamogga",
            Decimal("13.9299000"),
            Decimal("75.5681000"),
            True,
            Decimal("4.00"),
            "car,scooter,motorcycle,three_wheeler",
            "Covered Parking,Drinking Water",
            [("Type 2", "AC", Decimal("7.40"), 1), ("Bharat AC-001", "AC", Decimal("3.30"), 1)],
        ),
    ]

    created_stations = []
    for (
        host_obj,
        name,
        ptype,
        cat,
        ctype,
        pwr,
        ecost,
        price,
        addr,
        area,
        city,
        lat,
        lon,
        solar,
        scap,
        sveh,
        amen,
        conns,
    ) in sample_stations:
        st = ChargingStation(
            host_id=host_obj.id,
            name=name,
            property_type=ptype,
            charger_category=cat,
            current_type=ctype,
            power_rating_kw=pwr,
            electricity_cost_per_kwh=ecost,
            price_per_kwh=price,
            address=addr,
            approx_area=area,
            city=city,
            state="Karnataka",
            latitude=lat,
            longitude=lon,
            has_solar=solar,
            solar_capacity_kw=scap,
            supported_vehicles=sveh,
            amenities=amen,
            availability_status="available",
            is_active=True,
            is_demo_sample=True,
            average_rating=Decimal("4.70"),
            review_count=1,
        )
        db.add(st)
        db.flush()
        for ct, cct, mp, pc in conns:
            db.add(
                ChargerConnector(
                    station_id=st.id,
                    connector_type=ct,
                    current_type=cct,
                    max_power_kw=mp,
                    port_count=pc,
                    status="available",
                )
            )
        for d in range(7):
            db.add(
                ChargerAvailability(
                    station_id=st.id,
                    day_of_week=d,
                    start_time="06:00",
                    end_time="23:00",
                    is_available=True,
                )
            )
        db.add(
            PricingSetting(
                host_id=host_obj.id,
                station_id=st.id,
                base_price_per_kwh=price,
                min_price_per_kwh=ecost + Decimal("2.00"),
                max_price_per_kwh=price * Decimal("1.50"),
                desired_profit_margin_pct=Decimal("25.00"),
                peak_multiplier=Decimal("1.20"),
                off_peak_discount_pct=Decimal("15.00"),
                solar_discount_pct=Decimal("10.00") if solar else Decimal("0.00"),
                auto_pricing_enabled=False,
            )
        )
        created_stations.append(st)
    db.flush()

    # 6. Historical completed + paid bookings, sessions, payments, earnings, energy records, reviews
    now = datetime.now(timezone.utc)
    st0 = created_stations[0]
    st1 = created_stations[1]
    conn0 = db.query(ChargerConnector).filter(ChargerConnector.station_id == st0.id).first()
    conn1 = db.query(ChargerConnector).filter(ChargerConnector.station_id == st1.id).first()

    for idx, (st, conn, days_ago, kwh, gross) in enumerate(
        [
            (st0, conn0, 5, Decimal("18.500"), Decimal("231.25")),
            (st1, conn1, 2, Decimal("22.000"), Decimal("385.00")),
        ]
    ):
        b_start = now - timedelta(days=days_ago, hours=3)
        b_end = b_start + timedelta(hours=2)
        b = Booking(
            booking_reference=f"EVA-DEMO{idx + 1:04d}",
            user_id=ev_user_1.id,
            host_id=st.host_id,
            station_id=st.id,
            connector_id=conn.id,
            vehicle_id=v1.id,
            start_time=b_start,
            end_time=b_end,
            duration_minutes=120,
            initial_battery_pct=Decimal("25.00"),
            target_battery_pct=Decimal("80.00"),
            estimated_energy_kwh=kwh,
            agreed_price_per_kwh=st.price_per_kwh,
            estimated_cost_inr=gross,
            status="paid",
            accepted_at=b_start - timedelta(minutes=30),
        )
        db.add(b)
        db.flush()

        sess = ChargingSession(
            session_code=f"CHG-DEMO{idx + 1:04d}",
            booking_id=b.id,
            user_id=ev_user_1.id,
            station_id=st.id,
            vehicle_id=v1.id,
            status="completed",
            is_simulated=True,
            hardware_source="simulator",
            started_at=b_start,
            ended_at=b_start + timedelta(minutes=85),
            elapsed_seconds=5100,
            initial_battery_pct=Decimal("25.00"),
            current_battery_pct=Decimal("80.00"),
            target_battery_pct=Decimal("80.00"),
            effective_power_kw=st.power_rating_kw,
            energy_delivered_kwh=(kwh * Decimal("0.90")).quantize(Decimal("0.001")),
            billable_energy_kwh=kwh,
            rate_per_kwh=st.price_per_kwh,
            total_cost_inr=gross,
            carbon_saved_kg=Decimal("16.400"),
        )
        db.add(sess)
        db.flush()

        comm = (gross * Decimal("0.10")).quantize(Decimal("0.01"))
        host_net = gross - comm
        pay = Payment(
            transaction_id=f"TXN-DEMO{idx + 1:05d}",
            invoice_number=f"INV-DEMO-00{idx + 1}",
            booking_id=b.id,
            session_id=sess.id,
            user_id=ev_user_1.id,
            host_id=st.host_id,
            payment_method="upi",
            gateway_mode="simulated",
            energy_kwh=kwh,
            rate_per_kwh=st.price_per_kwh,
            gross_amount_inr=gross,
            platform_commission_inr=comm,
            host_net_amount_inr=host_net,
            status="completed",
            paid_at=b_start + timedelta(minutes=90),
        )
        db.add(pay)
        db.flush()

        elec = (kwh * st.electricity_cost_per_kwh).quantize(Decimal("0.01"))
        db.add(
            HostEarning(
                host_id=st.host_id,
                station_id=st.id,
                payment_id=pay.id,
                gross_revenue_inr=gross,
                electricity_expense_inr=elec,
                platform_commission_inr=comm,
                net_profit_inr=gross - comm - elec,
                energy_supplied_kwh=kwh,
                earned_at=pay.paid_at,
            )
        )
        db.add(
            EnergyRecord(
                user_id=ev_user_1.id,
                host_id=st.host_id,
                station_id=st.id,
                session_id=sess.id,
                energy_kwh=kwh,
                solar_energy_kwh=kwh if st.has_solar else Decimal("0.000"),
                grid_energy_kwh=Decimal("0.000") if st.has_solar else kwh,
                estimated_cost_inr=gross,
                carbon_saved_kg=Decimal("16.400"),
                is_peak_hour=(idx == 1),
                recorded_at=sess.ended_at,
            )
        )
        db.add(
            Review(
                booking_id=b.id,
                station_id=st.id,
                reviewer_user_id=ev_user_1.id,
                target_user_id=h1.user_id,
                review_direction="user_to_host",
                rating=5 if idx == 0 else 4,
                comment="Clean parking bay, smooth charging session and accurate billing."
                if idx == 0
                else "Fast DC charger near highway!",
                is_verified_booking=True,
            )
        )

    # Upcoming accepted booking so user can immediately test Live Charging Session!
    upcoming_start = now + timedelta(hours=1)
    ready_booking = Booking(
        booking_reference="EVA-READY001",
        user_id=ev_user_1.id,
        host_id=st0.host_id,
        station_id=st0.id,
        connector_id=conn0.id,
        vehicle_id=v1.id,
        start_time=upcoming_start,
        end_time=upcoming_start + timedelta(hours=2),
        duration_minutes=120,
        initial_battery_pct=Decimal("32.00"),
        target_battery_pct=Decimal("80.00"),
        estimated_energy_kwh=Decimal("21.600"),
        agreed_price_per_kwh=st0.price_per_kwh,
        estimated_cost_inr=Decimal("270.00"),
        status="accepted",
        host_remarks="Bay #1 ready for your demo session.",
        accepted_at=now - timedelta(minutes=15),
    )
    db.add(ready_booking)
    db.flush()
    db.add(
        ReservedSlot(
            booking_id=ready_booking.id,
            station_id=st0.id,
            connector_id=conn0.id,
            start_time=upcoming_start,
            end_time=upcoming_start + timedelta(hours=2),
            is_active=True,
        )
    )

    db.add_all(
        [
            Notification(
                user_id=ev_user_1.id,
                event_type="booking_accepted",
                title="Upcoming Booking Ready",
                message="Your demo booking EVA-READY001 at Vidyanagar Home Solar Charger is accepted. You can start charging anytime!",
                is_read=False,
            ),
            Notification(
                user_id=host_u1.id,
                event_type="pricing_recommendation",
                title="Smart Pricing Tip",
                message="Evening peak demand is approaching. Review Smart Pricing recommendations for your chargers.",
                is_read=False,
            ),
            PlatformSetting(
                setting_key="platform_commission_pct",
                setting_value="10",
                description="Platform service fee percentage",
            ),
            PlatformSetting(
                setting_key="demo_mode_banner",
                setting_value="true",
                description="Display academic simulation notice",
            ),
        ]
    )

    db.commit()

    # Pre-index RAG knowledge base and train ML demand model
    try:
        get_vector_store().ingest_directory(db)
    except Exception:
        pass
    try:
        train_and_persist_demand_model(db)
    except Exception:
        pass

    return {
        "seeded": True,
        "demo_accounts": {
            "ev_user": "user.demo@evaggregator.in",
            "charging_host": "host.demo@evaggregator.in",
            "admin": "admin.demo@evaggregator.in",
        },
        "demo_password_set": bool(demo_password or os.environ.get("EV_DEMO_PASSWORD")),
        "note": "All sample stations and accounts are clearly labelled fictional demonstration data.",
    }


if __name__ == "__main__":
    if engine.dialect.name != "sqlite":
        raise SystemExit("Demo data may only be seeded into a separate SQLite demo file.")
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        result = seed_database(session)
        print(result)
    finally:
        session.close()
