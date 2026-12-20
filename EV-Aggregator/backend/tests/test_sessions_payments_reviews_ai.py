import pytest
from datetime import datetime, timedelta, timezone


def _auth(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


@pytest.mark.parametrize("gateway", [False, True])
def test_full_end_to_end_session_payment_earnings_review_ai_and_ml(
    client, admin_creds, gateway, monkeypatch, db_engine, attach_evidence
):
    # Setup Host, User, Admin
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENABLE_DEMO_LOGIN", False)
    h_tok = client.post(
        "/api/v1/auth/register-host",
        json={
            "full_name": "Meera Host",
            "email": "meera@example.com",
            "phone": "+919900220022",
            "city": "Davanagere",
            "business_name": "Meera Solar Hub",
            "host_type": "commercial",
            "password": "HostPass@2026!",
            "confirm_password": "HostPass@2026!",
        },
    ).json()["data"]["access_token"]

    u_tok = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Arjun Driver",
            "email": "arjun@example.com",
            "city": "Davanagere",
            "password": "UserPass@2026!",
            "confirm_password": "UserPass@2026!",
        },
    ).json()["data"]["access_token"]

    a_tok = client.post(
        "/api/v1/auth/login",
        json={"email": admin_creds["email"], "password": admin_creds["password"]},
    ).json()["data"]["access_token"]

    # Verify host
    ver_id = client.post(
        "/api/v1/hosts/verification",
        headers=_auth(h_tok),
        json={
            "applicant_name": "Meera Host",
            "contact_phone": "+919900220022",
            "property_type": "commercial",
            "facility_description": "Commercial 22kW solar-backed AC hub",
            "parking_details": "3 bays",
            "ownership_declaration": "Synthetic demo lease",
            "safety_earthing_ok": True,
            "safety_dedicated_circuit_ok": True,
            "safety_earth_leakage_ok": True,
            "safety_weather_cable_ok": True,
            "safety_mcb_ok": True,
            "safety_weatherproof_ok": True,
            "consent_accepted": True,
        },
    ).json()["data"]["id"]
    identity = attach_evidence(h_tok, ver_id, "identity_demo_doc", "orange").json()["data"]["id"]
    photo = attach_evidence(h_tok, ver_id, "charger_photo", "white").json()["data"]["id"]
    assert (
        client.post(
            f"/api/v1/admin/verifications/{ver_id}/decision",
            headers=_auth(a_tok),
            json={"decision": "approved", "identity_document_id": identity, "charger_photo_id": photo},
        ).status_code
        == 200
    )

    # Create station
    st = client.post(
        "/api/v1/stations",
        headers=_auth(h_tok),
        json={
            "name": "Meera Solar Hub Station",
            "property_type": "commercial",
            "charger_category": "fast_ac",
            "current_type": "AC",
            "power_rating_kw": 22.0,
            "electricity_cost_per_kwh": 7.0,
            "price_per_kwh": 14.0,
            "address": "Plot 9, PB Road, Davanagere",
            "approx_area": "PB Road",
            "city": "Davanagere",
            "latitude": 14.4644,
            "longitude": 75.9218,
            "has_solar": True,
            "solar_capacity_kw": 10.0,
            "supported_vehicles": "car,scooter",
            "connectors": [
                {"connector_type": "Type 2", "current_type": "AC", "max_power_kw": 22.0, "port_count": 2}
            ],
        },
    ).json()["data"]
    conn_id = st["connectors"][0]["id"]

    for minimum, count in [(7.4, 1), (22, 1), (23, 0)]:
        found = client.get(
            "/api/v1/stations", headers=_auth(u_tok), params={"min_power": minimum, "verified_only": True}
        )
        assert found.status_code == 200 and len(found.json()["data"]) == count
        if count:
            assert found.json()["data"][0]["host_verified"] is True
    # Create vehicle
    veh = client.post(
        "/api/v1/vehicles",
        headers=_auth(u_tok),
        json={
            "vehicle_category": "car",
            "manufacturer": "Tata",
            "model": "Nexon EV",
            "battery_capacity_kwh": 40.0,
            "current_battery_pct": 20,
            "target_battery_pct": 80,
            "max_charging_power_kw": 22.0,
            "supported_connectors": "Type 2,CCS2",
            "estimated_range_km": 320,
            "energy_consumption_kwh_per_km": 0.125,
        },
    ).json()["data"]

    # Recommendations engine returns scored result
    recs = client.get("/api/v1/recommendations", headers=_auth(u_tok))
    assert recs.status_code == 200
    assert recs.json()["data"]["algorithm_type"] == "explainable_weighted_rule_based"
    assert len(recs.json()["data"]["recommendations"]) == 1

    # Book slot at 14.0 INR/kWh
    slot_start = (
        (datetime.now(timezone.utc) + timedelta(days=1))
        .replace(hour=4, minute=0, second=0, microsecond=0)
        .isoformat()
    )
    booking = client.post(
        "/api/v1/bookings",
        headers=_auth(u_tok),
        json={
            "station_id": st["id"],
            "connector_id": conn_id,
            "vehicle_id": veh["id"],
            "start_time": slot_start,
            "duration_minutes": 120,
            "initial_battery_pct": 20,
            "target_battery_pct": 80,
        },
    ).json()["data"]

    # Host changes station price to 20 INR/kWh -> existing booking MUST retain agreed 14.0 INR/kWh!
    assert (
        client.post(
            f"/api/v1/pricing/stations/{st['id']}/apply",
            headers=_auth(h_tok),
            json={"new_price_per_kwh": 20.0, "reason": "Peak pricing"},
        ).status_code
        == 200
    )

    # Scheduled price changes must respect bounds and leave existing bookings untouched.
    from app.services import maintenance
    from sqlalchemy.orm import sessionmaker

    monkeypatch.setattr(maintenance, "SessionLocal", sessionmaker(bind=db_engine))
    url = f"/api/v1/pricing/stations/{st['id']}/settings"
    assert client.patch(url, headers=_auth(h_tok), json={"max_price_per_kwh": 5}).status_code == 400
    assert client.patch(
        url,
        headers=_auth(h_tok),
        json={"auto_pricing_enabled": True, "min_price_per_kwh": 15, "max_price_per_kwh": 15},
    ).is_success
    maintenance.tick()
    assert (
        float(
            client.get(f"/api/v1/stations/{st['id']}", headers=_auth(u_tok)).json()["data"]["price_per_kwh"]
        )
        == 15
    )
    # Host accepts booking
    acc = client.post(f"/api/v1/bookings/{booking['id']}/accept", headers=_auth(h_tok), json={})
    assert acc.status_code == 200
    assert float(acc.json()["data"]["agreed_price_per_kwh"]) == 14.0

    # A connected account must wait for the actual booked time tomorrow.
    early = client.post("/api/v1/sessions/start", headers=_auth(u_tok), json={"booking_id": booking["id"]})
    assert early.status_code == 400
    assert "booked time window" in early.json()["error"]["message"]
    # Only the isolated demonstration allows an early start or fast-forward.
    monkeypatch.setattr(settings, "ENABLE_DEMO_LOGIN", True)
    # Start simulated charging session -> fast-forward -> stop
    sess = client.post(
        "/api/v1/sessions/start", headers=_auth(u_tok), json={"booking_id": booking["id"]}
    ).json()["data"]
    if gateway:
        from app.models.booking import ChargingSession

        with sessionmaker(bind=db_engine)() as timer:
            timer.get(ChargingSession, sess["id"]).simulated_extra_seconds = 7300
            timer.commit()
        maintenance.tick()
        ff = client.get(f"/api/v1/sessions/{sess['id']}", headers=_auth(u_tok)).json()["data"]
        assert ff["status"] == "completed"
    else:
        ff = client.post(
            f"/api/v1/sessions/{sess['id']}/fast-forward", headers=_auth(u_tok), json={"minutes": 30}
        ).json()["data"]
    assert float(ff["billable_energy_kwh"]) > 0
    if ff["status"] == "active":
        ff = client.post(f"/api/v1/sessions/{sess['id']}/stop", headers=_auth(u_tok)).json()["data"]
    assert ff["status"] == "completed"

    if not gateway:
        # Simulated failure then retry payment
        fail_pay = client.post(
            "/api/v1/payments",
            headers=_auth(u_tok),
            json={"booking_id": booking["id"], "payment_method": "upi", "simulate_failure": True},
        )
        assert fail_pay.status_code == 201
        assert fail_pay.json()["data"]["status"] == "failed"

        ok_pay = client.post(
            "/api/v1/payments",
            headers=_auth(u_tok),
            json={"booking_id": booking["id"], "payment_method": "upi", "simulate_failure": False},
        )
        assert ok_pay.status_code == 201
        pay_data = ok_pay.json()["data"]
    else:
        from app.services import payment_service as ps
        import hmac, hashlib, json

        for k, v in dict(
            RAZORPAY_TEST_MODE=True,
            RAZORPAY_KEY_ID="rzp_test_fixture",
            RAZORPAY_KEY_SECRET="fixture",
            RAZORPAY_WEBHOOK_SECRET="callback",
        ).items():
            monkeypatch.setattr(ps.settings, k, v)
        captured = dict(id="pay_fixture", currency="INR", order_id="order_fixture", status="captured")

        def gateway_stub(method, path, body=None):
            if path == "orders":
                captured.update(amount=body["amount"])
                return dict(id="order_fixture", **body)
            if path.endswith("/refund"):
                return dict(id="rfnd_fixture", payment_id="pay_fixture", status="pending", **body)
            assert path == "payments/pay_fixture"
            return captured

        monkeypatch.setattr(ps, "remote", gateway_stub)
        payload = dict(booking_id=booking["id"], payment_method="razorpay_test")
        order = client.post("/api/v1/payments", headers=_auth(u_tok), json=payload).json()["data"]
        assert order["status"] == "pending"
        assert (
            client.post("/api/v1/payments", headers=_auth(u_tok), json=payload).json()["data"]["id"]
            == order["id"]
        )
        assert (
            client.get(f"/api/v1/payments/{order['id']}/receipt.pdf", headers=_auth(u_tok)).status_code == 403
        )
        verify = dict(
            payment_id=order["id"],
            razorpay_order_id="order_fixture",
            razorpay_payment_id="pay_fixture",
            razorpay_signature="bad",
        )
        verify_url = "/api/v1/payments/razorpay/verify"
        assert client.post(verify_url, headers=_auth(u_tok), json=verify).status_code == 400
        verify["razorpay_signature"] = hmac.new(
            b"fixture", b"order_fixture|pay_fixture", hashlib.sha256
        ).hexdigest()
        assert client.post(verify_url, headers=_auth(h_tok), json=verify).status_code == 403

        def callback(event, entity, valid=True):
            body = json.dumps(dict(event=event, payload={event.split(".")[0]: dict(entity=entity)})).encode()
            sig = hmac.new(b"callback", body, hashlib.sha256).hexdigest() if valid else "bad"
            return client.post(
                "/api/v1/payments/razorpay/webhook", content=body, headers={"X-Razorpay-Signature": sig}
            ).status_code

        assert callback("payment.captured", captured, False) == 403
        assert callback("payment.captured", dict(captured, amount=0)) == 409
        assert callback("payment.captured", captured) == 200
        assert callback("payment.captured", captured) == 200
        pay_data = client.post(verify_url, headers=_auth(u_tok), json=verify).json()["data"]
    assert pay_data["status"] == "completed"
    assert float(pay_data["rate_per_kwh"]) == 14.0

    # Duplicate payment prevented
    dup_pay = client.post(
        "/api/v1/payments",
        headers=_auth(u_tok),
        json={"booking_id": booking["id"], "payment_method": "upi"},
    )
    assert dup_pay.status_code == 409

    # PDF receipt downloadable
    pdf_resp = client.get(f"/api/v1/payments/{pay_data['id']}/receipt.pdf", headers=_auth(u_tok))
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"

    # Host earnings updated
    earn = client.get("/api/v1/earnings/summary?period=monthly", headers=_auth(h_tok))
    assert earn.status_code == 200
    assert float(earn.json()["data"]["gross_revenue_inr"]) == float(pay_data["gross_amount_inr"])

    # Two-way reviews
    rev_u = client.post(
        "/api/v1/reviews",
        headers=_auth(u_tok),
        json={"booking_id": booking["id"], "rating": 5, "comment": "Excellent solar station!"},
    )
    assert rev_u.status_code == 201
    # Duplicate review prevented
    assert (
        client.post(
            "/api/v1/reviews",
            headers=_auth(u_tok),
            json={"booking_id": booking["id"], "rating": 4},
        ).status_code
        == 409
    )

    host_review = client.post(
        "/api/v1/reviews",
        headers=_auth(h_tok),
        json={"booking_id": booking["id"], "rating": 4, "comment": "On time"},
    )
    assert host_review.status_code == 201 and host_review.json()["data"]["review_direction"] == "host_to_user"
    # ML Demand Prediction
    ml_res = client.get("/api/v1/ml/demand-forecast?city=Davanagere&charger_type=AC", headers=_auth(h_tok))
    assert ml_res.status_code == 200
    assert len(ml_res.json()["data"]["hourly_forecast"]) == 24
    forecast = ml_res.json()["data"]
    assert forecast["is_synthetic_dataset"] is True
    assert forecast["evaluation"]["evaluation_split"] == "chronological_80_20"
    assert forecast["evaluation"]["model_mae"] >= 0 and forecast["evaluation"]["baseline_mae"] >= 0

    # AI Assistant RAG + Fallback
    ai_res = client.post(
        "/api/v1/assistant/chat",
        headers=_auth(u_tok),
        json={"message": "Recommend a charger and check my recent bookings", "language": "en"},
    )
    assert ai_res.status_code == 200
    assert ai_res.json()["data"]["reply"]
    assert ai_res.json()["data"]["mode_used"] in {"local_rag_fallback", "llm_rag"}

    refund = client.post(
        f"/api/v1/admin/payments/{pay_data['id']}/refund",
        headers=_auth(a_tok),
        json=dict(reason="Requested by test driver"),
    )
    assert refund.status_code == 200
    if gateway:
        assert (
            callback(
                "refund.processed",
                dict(id="rfnd_fixture", payment_id="pay_fixture", amount=captured["amount"]),
            )
            == 200
        )
    assert (
        float(
            client.get("/api/v1/earnings/summary?period=monthly", headers=_auth(h_tok)).json()["data"][
                "gross_revenue_inr"
            ]
        )
        == 0
    )
