from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register_host_user_and_admin(client, admin_creds):
    h_reg = client.post(
        "/api/v1/auth/register-host",
        json={
            "full_name": "Prakash Host",
            "email": "host1@example.com",
            "phone": "+919900110011",
            "city": "Davanagere",
            "state": "Karnataka",
            "business_name": "Prakash EV Point",
            "host_type": "home",
            "password": "HostPass@2026!",
            "confirm_password": "HostPass@2026!",
        },
    )
    assert h_reg.status_code == 201
    host_token = h_reg.json()["data"]["access_token"]

    u_reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Sneha Driver",
            "email": "driver1@example.com",
            "city": "Davanagere",
            "password": "UserPass@2026!",
            "confirm_password": "UserPass@2026!",
        },
    )
    assert u_reg.status_code == 201
    user_token = u_reg.json()["data"]["access_token"]

    a_login = client.post(
        "/api/v1/auth/login", json={"email": admin_creds["email"], "password": admin_creds["password"]}
    )
    admin_token = a_login.json()["data"]["access_token"]
    return host_token, user_token, admin_token


def test_verification_privacy_and_double_booking_prevention(client, admin_creds, db_session, attach_evidence):
    host_tok, user_tok, admin_tok = _register_host_user_and_admin(client, admin_creds)

    # Host creates charger
    st_res = client.post(
        "/api/v1/stations",
        headers=_auth_headers(host_tok),
        json={
            "name": "Vidyanagar Private Wallbox",
            "property_type": "home",
            "charger_category": "fast_ac",
            "current_type": "AC",
            "power_rating_kw": 7.4,
            "electricity_cost_per_kwh": 7.5,
            "price_per_kwh": 13.0,
            "address": "House 42, 3rd Cross, Vidyanagar, Davanagere",
            "approx_area": "Vidyanagar",
            "city": "Davanagere",
            "state": "Karnataka",
            "latitude": 14.4644123,
            "longitude": 75.9218456,
            "has_solar": True,
            "solar_capacity_kw": 5.0,
            "supported_vehicles": "car,scooter",
            "connectors": [
                {"connector_type": "Type 2", "current_type": "AC", "max_power_kw": 7.4, "port_count": 1}
            ],
        },
    )
    assert st_res.status_code == 201
    station = st_res.json()["data"]
    station_id = station["id"]
    connector_id = station["connectors"][0]["id"]

    # User adds vehicle
    v_res = client.post(
        "/api/v1/vehicles",
        headers=_auth_headers(user_tok),
        json={
            "vehicle_category": "car",
            "manufacturer": "Tata",
            "model": "Nexon EV",
            "battery_capacity_kwh": 40.5,
            "current_battery_pct": 30,
            "target_battery_pct": 80,
            "max_charging_power_kw": 50,
            "supported_connectors": "Type 2,CCS2",
            "estimated_range_km": 350,
            "energy_consumption_kwh_per_km": 0.125,
        },
    )
    assert v_res.status_code == 201
    vehicle_id = v_res.json()["data"]["id"]

    slot_start = (
        (datetime.now(timezone.utc) + timedelta(days=1))
        .replace(hour=4, minute=0, second=0, microsecond=0)
        .isoformat()
    )

    # Unverified host CANNOT receive bookings
    unverified_book = client.post(
        "/api/v1/bookings",
        headers=_auth_headers(user_tok),
        json={
            "station_id": station_id,
            "connector_id": connector_id,
            "vehicle_id": vehicle_id,
            "start_time": slot_start,
            "duration_minutes": 60,
            "initial_battery_pct": 30,
            "target_battery_pct": 80,
        },
    )
    assert unverified_book.status_code == 403

    # Host submits verification -> Admin approves
    ver_sub = client.post(
        "/api/v1/hosts/verification",
        headers=_auth_headers(host_tok),
        json={
            "applicant_name": "Prakash Host",
            "contact_phone": "+919900110011",
            "property_type": "home",
            "facility_description": "7.4kW wallbox with solar backup",
            "parking_details": "1 covered bay",
            "ownership_declaration": "Demo synthetic declaration",
            "safety_earthing_ok": True,
            "safety_dedicated_circuit_ok": True,
            "safety_earth_leakage_ok": True,
            "safety_weather_cable_ok": True,
            "safety_mcb_ok": True,
            "safety_weatherproof_ok": True,
            "consent_accepted": True,
        },
    )
    assert ver_sub.status_code == 201
    ver_id = ver_sub.json()["data"]["id"]

    rejection = client.post(
        f"/api/v1/admin/verifications/{ver_id}/decision",
        headers=_auth_headers(admin_tok),
        json=dict(decision="rejected", remarks="Need more detail"),
    )
    assert rejection.status_code == 200
    application = __import__("json").loads(ver_sub.request.content)
    for key in (
        "safety_dedicated_circuit_ok",
        "safety_earth_leakage_ok",
        "safety_weather_cable_ok",
        "consent_accepted",
    ):
        assert (
            client.post(
                "/api/v1/hosts/verification",
                headers=_auth_headers(host_tok),
                json={**application, key: False},
            ).status_code
            == 400
        )
    resubmit = client.post(
        "/api/v1/hosts/verification",
        headers=_auth_headers(host_tok),
        json=__import__("json").loads(ver_sub.request.content),
    )
    assert resubmit.status_code == 201
    ver_id = resubmit.json()["data"]["id"]
    url = f"/api/v1/hosts/verification/{ver_id}/documents"

    def send(content):
        return client.post(
            url,
            headers=_auth_headers(host_tok),
            data={"document_type": "safety_doc"},
            files={"file": ("test.pdf", content, "application/pdf")},
        )

    assert send(b"unrelated file").status_code == 400
    from io import BytesIO
    from reportlab.pdfgen.canvas import Canvas

    file = BytesIO()
    canvas = Canvas(file)
    canvas.drawString(50, 50, "Synthetic test document")
    canvas.save()
    doc = send(file.getvalue())
    assert doc.status_code == 201
    path = "/api/v1/hosts/verification/documents/" + str(doc.json()["data"]["id"]) + "/download"
    assert client.get(path, headers=_auth_headers(user_tok)).status_code == 403
    assert client.get(path, headers=_auth_headers(admin_tok)).content == file.getvalue()
    review_url = f"/api/v1/admin/verifications/{ver_id}/decision"

    def approve(**evidence):
        return client.post(
            review_url, headers=_auth_headers(admin_tok), json={"decision": "approved", **evidence}
        )

    assert approve().status_code == 400
    identity = attach_evidence(host_tok, ver_id, "identity_demo_doc", "green").json()["data"]["id"]
    assert approve(identity_document_id=identity).status_code == 400
    assert attach_evidence(host_tok, ver_id, "charger_photo", "green").status_code == 400
    assert (
        client.post(
            url,
            headers=_auth_headers(host_tok),
            data={"document_type": "charger_photo"},
            files={"file": ("test.pdf", file.getvalue(), "application/pdf")},
        ).status_code
        == 400
    )
    photo = attach_evidence(host_tok, ver_id, "charger_photo", "orange").json()["data"]["id"]
    assert approve().status_code == 400
    assert (
        approve(identity_document_id=identity, charger_photo_id=doc.json()["data"]["id"]).status_code == 400
    )
    pending = client.get("/api/v1/admin/verifications", headers=_auth_headers(admin_tok)).json()["data"]
    current = next(v for v in pending if v["id"] == ver_id)
    assert current["safety_confirmed"] and current["evidence"]["charger_photo"] == photo
    dec = client.post(
        f"/api/v1/admin/verifications/{ver_id}/decision",
        headers=_auth_headers(admin_tok),
        json={
            "decision": "approved",
            "remarks": "Verified for demo",
            "identity_document_id": identity,
            "charger_photo_id": photo,
        },
    )
    assert dec.status_code == 200
    assert approve(identity_document_id=identity, charger_photo_id=photo).status_code == 409
    assert attach_evidence(host_tok, ver_id, "charger_photo", "white").status_code == 409

    # Discovery hides exact private residential address before booking approval
    disc = client.get("/api/v1/stations", headers=_auth_headers(user_tok))
    assert disc.status_code == 200
    listed = disc.json()["data"][0]
    from app.core.config import settings

    assert listed["is_demo_sample"] == settings.demo_mode
    assert listed["host_verified"] != listed["is_demo_sample"]
    if listed["is_demo_sample"]:
        assert (
            client.get("/api/v1/stations?verified_only=true", headers=_auth_headers(user_tok)).json()["data"]
            == []
        )
    assert disc.json()["data"][0]["address_masked"] is True
    assert "House 42" not in disc.json()["data"][0]["address"]

    # Register second user for simultaneous double-booking test
    u2_reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Second Driver",
            "email": "driver2@example.com",
            "password": "UserPass@2026!",
            "confirm_password": "UserPass@2026!",
        },
    )
    u2_tok = u2_reg.json()["data"]["access_token"]
    v2_res = client.post(
        "/api/v1/vehicles",
        headers=_auth_headers(u2_tok),
        json={
            "vehicle_category": "car",
            "manufacturer": "MG",
            "model": "ZS EV",
            "battery_capacity_kwh": 50,
            "current_battery_pct": 25,
            "target_battery_pct": 80,
            "max_charging_power_kw": 50,
            "supported_connectors": "Type 2",
            "estimated_range_km": 400,
            "energy_consumption_kwh_per_km": 0.13,
        },
    )
    v2_id = v2_res.json()["data"]["id"]

    # Simultaneous booking attempts on single-port connector: only 1 may succeed!
    def attempt_book(tok, vid):
        return client.post(
            "/api/v1/bookings",
            headers=_auth_headers(tok),
            json={
                "station_id": station_id,
                "connector_id": connector_id,
                "vehicle_id": vid,
                "start_time": slot_start,
                "duration_minutes": 60,
                "initial_battery_pct": 30,
                "target_battery_pct": 80,
            },
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(lambda args: attempt_book(*args), [(user_tok, vehicle_id), (u2_tok, v2_id)]))

    assert sorted(codes) == [201, 409]

    from app.models.booking import Booking, ReservedSlot
    from app.services.timing import expire_requests

    first = db_session.query(Booking).filter_by(status="pending").one()
    first.created_at = datetime.now(timezone.utc) - timedelta(hours=3)
    db_session.commit()
    assert expire_requests(db_session) == 1
    assert not db_session.query(ReservedSlot).filter_by(is_active=True).count()
    assert attempt_book(user_tok, vehicle_id) == 201
    second = db_session.query(Booking).filter_by(status="pending").one()
    assert (
        client.post(
            f"/api/v1/bookings/{second.id}/cancel", headers=_auth_headers(user_tok), json={}
        ).status_code
        == 200
    )
    assert attempt_book(user_tok, vehicle_id) == 201
    third = db_session.query(Booking).filter_by(status="pending").one()
    assert (
        client.post(
            f"/api/v1/bookings/{third.id}/reject",
            headers=_auth_headers(host_tok),
            json={"remarks": "Unavailable"},
        ).status_code
        == 200
    )
    port = station["connectors"][0]
    updated = client.patch(
        f"/api/v1/stations/{station_id}",
        headers=_auth_headers(host_tok),
        json={"connectors": [dict(port, port_count=2)]},
    )
    assert updated.status_code == 200 and updated.json()["data"]["connectors"][0]["port_count"] == 2
