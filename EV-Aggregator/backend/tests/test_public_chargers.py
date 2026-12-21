"""Provider contract, account access and failure behaviour, without external requests."""

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from app.core.config import settings
from app.core.exceptions import AppException
from app.routers import places
from app.services import public_chargers as public
from scripts import create_admin
from scripts.check_admin import check_access


def listing(**extras):
    return (
        dict(
            publish=True,
            country_code="IN",
            party_id="VDY",
            id="one",
            coordinates={"latitude": "14.464", "longitude": "75.921"},
            evses=[
                {
                    "status": state,
                    "connectors": [
                        {"standard": "IEC_62196_T2_COMBO", "max_electric_power": 60000, "tariff_ids": ["fee"]}
                    ],
                }
                for state in ("CHARGING", "AVAILABLE")
            ],
        )
        | extras
    )


def test_directory(monkeypatch):
    import json

    monkeypatch.setattr(settings, "GEOAPIFY_API_KEY", "test-only")

    def handler(request):
        assert request.method == "POST"
        assert str(request.url) == public.GEOAPIFY
        assert request.headers["X-API-Key"] == "test-only"
        data = json.loads(request.content)
        assert data["categories"] == ["service.vehicle.charging_station"]
        assert data["filter"] == dict(type="circle", lon=75.92, lat=14.46, radius=5000)
        p = {"name": "Example", "place_id": "test-id", "formatted": "Central", "opening_hours": "24/7"}
        return httpx.Response(
            200,
            json={
                "features": [
                    {"geometry": {"coordinates": [75.92, 14.46]}, "properties": p},
                    {"properties": dict(p, lat=120, lon=80)},
                    {"properties": dict(p, lat=14.47, lon=75.91, datasource={"raw": {"access": "private"}})},
                    None,
                    {},
                ]
            },
        )

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await public.directory(client, 14.46, 75.92, 5)

    (row,) = asyncio.run(exercise())
    assert row["lat"] == 14.46 and row["lon"] == 75.92
    assert row["free"] is None and row["price"] is None
    assert "test-only" not in repr(row)


def test_tariff_and_status():
    one = dict(
        country_code="IN",
        party_id="VDY",
        currency="INR",
        id="fee",
        elements=[{"price_components": [{"type": "ENERGY", "price": 22, "vat": 18}]}],
    )
    rates = public.tariffs(
        [one, dict(one, id="foreign", currency="EUR"), dict(one, id="two", elements=one["elements"] * 2)]
    )
    assert rates == {"fee": 25.96}
    (row,) = public.operator_rows(
        [listing(), listing(publish=False), listing(coordinates=None)], rates, "stamp"
    )
    assert (row["free"], row["total"], row["power"], row["connector"], row["price"]) == (
        1,
        2,
        60,
        "CCS2",
        25.96,
    )
    item = listing()
    item["evses"][1]["status"] = "OUTOFORDER"
    assert public.operator_rows([item], rates, "stamp")[0]["free"] == 0
    item["evses"][1]["status"] = "UNKNOWN"
    assert public.operator_rows([item], rates, "stamp")[0]["free"] is None
    assert public.operator_rows([listing()], {}, None)[0]["free"] is None


def test_feed_expiry_and_tariff_outage(monkeypatch):
    monkeypatch.setattr(public, "_snapshot", None)
    stamp = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()

    async def ocpi(client, resource):
        if resource == "tariffs":
            raise ValueError
        return [listing()], stamp

    monkeypatch.setattr(public, "ocpi", ocpi)
    rows, has_rates = asyncio.run(public.operator(None))
    assert not has_rates and rows[0]["checked_at"] is None and rows[0]["free"] is None


def test_partial_failure_radius_and_dedup(monkeypatch):
    async def directory(*args):
        return public.directory_rows(
            {
                "features": [
                    {"properties": {"name": name, "lat": lat, "lon": 75.921, "place_id": name}}
                    for name, lat in [("a", 14.466), ("a", 14.466), ("far", 15), ("VDYUT", 14.464)]
                ]
            }
        )

    async def operator(*args):
        return public.operator_rows([listing()], {}, None), False

    monkeypatch.setattr(public, "directory", directory)
    monkeypatch.setattr(public, "operator", operator)
    result = asyncio.run(public.public_search(14.464, 75.921, 1))
    assert [s["id"] for s in result["stations"]] == ["vdy:one", "geo:a"]
    assert result["warnings"]

    async def failure(*args):
        raise httpx.ReadTimeout("sensitive provider value")

    monkeypatch.setattr(public, "operator", failure)
    result = asyncio.run(public.public_search(14.464, 75.921, 1))
    assert len(result["stations"]) == 2 and "sensitive" not in repr(result)
    monkeypatch.setattr(public, "directory", failure)
    with pytest.raises(AppException) as err:
        asyncio.run(public.public_search(14.464, 75.921, 1))
    assert err.value.status_code == 503 and "sensitive" not in err.value.message


def test_search_auth_and_isolation(monkeypatch, client, admin_creds):
    path = "/api/v1/places/public-chargers"
    point = {"lat": 14.46, "lon": 75.92, "radius_km": 10}
    assert client.post(path, json=point).status_code == 401
    login = client.post("/api/v1/auth/login", json={k: admin_creds[k] for k in ("email", "password")})
    headers = {"Authorization": "Bearer " + login.json()["data"]["access_token"]}
    for bad in [{"lat": 91}, {"lon": 181}, {"radius_km": 0}, {"radius_km": 500}, {"radius_km": True}]:
        assert client.post(path, json=point | bad, headers=headers).status_code == 422

    async def fake(*args):
        return {"stations": public.operator_rows([listing()], {}, None), "warnings": []}

    monkeypatch.setattr(places, "public_search", fake)
    result = client.post(path, json=point, headers=headers)
    assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
    assert result.json()["stations"][0]["id"] == "vdy:one"
    assert client.get("/api/v1/stations").json()["data"] == []


def test_owner_admin_check_and_login(monkeypatch, db_session, client):
    from sqlalchemy.orm import sessionmaker

    monkeypatch.setattr(create_admin, "SessionLocal", sessionmaker(bind=db_session.get_bind()))
    monkeypatch.setattr(settings, "ENABLE_DEMO_LOGIN", False)
    email, pwd = "owner@example.com", "Sample-Test-890!"
    assert "No account" in check_access(db_session, email)
    create_admin.create_admin(email, "Owner", pwd)
    assert "Active administrator" in check_access(db_session, email.upper())
    assert client.post("/api/v1/auth/demo-login", json={"role": "admin"}).status_code in (403, 404)
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert r.json()["data"]["user"]["role"] == "admin"
    assert client.get("/api/v1/admin/dashboard").status_code == 200
    driver = "separate@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": driver, "password": pwd, "confirm_password": pwd, "full_name": "Separate"},
    )
    assert "driver" in check_access(db_session, driver)
    assert client.get("/api/v1/admin/dashboard").status_code == 403


def test_local_email_recovery_uses_existing_admin(client, db_session, admin_creds, monkeypatch):
    from app.services import mail

    sent = []
    monkeypatch.setattr(settings, "FRONTEND_URL", "https://example.com")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(settings, "SMTP_FROM", "support@example.com")
    monkeypatch.setattr(mail, "send_link", lambda *args: sent.append(args) or True)
    assert "No account" in check_access(db_session, "absent@example.com", email_reset=True)
    assert sent == []
    email = admin_creds["email"]
    msg = check_access(db_session, email, email_reset=True)
    assert sent[0][0] == email and sent[0][2] == "reset" and sent[0][1] not in msg
    payload = {
        "token": sent[0][1],
        "new_password": "Sample-Change-42",
        "confirm_password": "Sample-Change-42",
    }
    assert client.post("/api/v1/auth/reset-password", json=payload).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json=payload).status_code == 400
    assert (
        client.post("/api/v1/auth/login", json={"email": email, "password": payload["new_password"]}).json()[
            "data"
        ]["user"]["role"]
        == "admin"
    )
