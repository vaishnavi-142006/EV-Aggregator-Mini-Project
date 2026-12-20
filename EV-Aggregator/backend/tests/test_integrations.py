"""No network or real credentials. Latitudes and road data below are test fixtures."""

import asyncio
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from starlette.websockets import WebSocketDisconnect
from app.core.config import settings
from app.core.exceptions import AppException
from app.routers import places
from app.services.timing import within_schedule, occupied_peak
from app.services import mail
from app.ai import assistant_service as ai


@pytest.mark.parametrize(
    "origin,destination",
    [
        ("Vidyanagar, Davangere", "MCC B Block, Davanagere"),
        ("UBDT College of Engineering", "Davanagere Railway Station"),
        ("S S Layout", "Shamanur"),
        ("Kunduvada village", "Vidyanagar"),
        ("Davanagere", "Bengaluru"),
        ("GPS pin", "registered station"),
        ("pin A", "pin B"),
    ],
)
def test_map_contract(monkeypatch, origin, destination):
    a, b = places.Point(lat=13.01, lon=76.42), places.Point(lat=13.07, lon=76.45)
    calls = []

    async def remote(user, path, **kw):
        calls.append(path)
        if path == "routing":
            assert kw["waypoints"] == "13.01,76.42|13.07,76.45"
            return {
                "features": [
                    {
                        "geometry": {
                            "type": "MultiLineString",
                            "coordinates": [[[76.42, 13.01], [76.45, 13.07]]],
                        },
                        "properties": {
                            "distance": 8521,
                            "time": 800,
                            "legs": [{"steps": [{"instruction": {"text": "Turn right"}}]}],
                        },
                    }
                ]
            }
        if path == "geocode/reverse":
            return {"results": [dict(lat=13, lon=76, formatted="Address")]}
        assert "davangere" not in kw["text"].lower()
        assert kw["filter"] == "countrycode:in"
        return {
            "results": [
                dict(lat=p.lat, lon=p.lon, formatted=kw["text"]) for p in [a if len(calls) == 1 else b]
            ]
        }

    monkeypatch.setattr(places, "provider", remote)
    for q, expected in [(origin, a), (destination, b)]:
        hit = asyncio.run(places.search(places.Search(query=q, near=a), None))[0]
        assert (hit["lat"], hit["lon"]) == (expected.lat, expected.lon)
    assert asyncio.run(places.reverse(a, None))["lat"] == a.lat
    road = asyncio.run(places.route(places.Trip(start=a, end=b), None))
    assert road == dict(metres=8521, seconds=800, path=[[13.01, 76.42], [13.07, 76.45]], steps=["Turn right"])


def test_no_key_or_invalid_route(monkeypatch):
    p = places.Point(lat=14, lon=75)
    with pytest.raises(AppException, match="distinct"):
        asyncio.run(places.route(places.Trip(start=p, end=p), None))
    with pytest.raises(AppException, match="Geoapify"):
        asyncio.run(places.search(places.Search(query="577004", near=p), SimpleNamespace(id=1)))

    async def none(*args, **kwargs):
        return {"features": []}

    monkeypatch.setattr(places, "provider", none)
    with pytest.raises(AppException, match="No driving route"):
        asyncio.run(places.route(places.Trip(start=p, end=dict(lat=14, lon=76)), None))


def test_smtp(monkeypatch):
    assert not mail.send_link("driver@example.com", "unused", "verify")
    server = MagicMock()
    monkeypatch.setattr(mail.smtplib, "SMTP", lambda *a, **k: server)
    monkeypatch.setattr(settings, "SMTP_HOST", "example.invalid")
    monkeypatch.setattr(settings, "SMTP_FROM", "app@example.com")
    for kind, path in [("verify", "verify-email"), ("reset", "forgot-password")]:
        assert mail.send_link("driver@example.com", "fixture", kind)
        assert path + "#token=fixture" in server.send_message.call_args.args[0].get_content()
    assert server.starttls.call_count == 2


def test_overnight_and_peak():
    station = SimpleNamespace(
        open_time="22:00", close_time="04:00", available_days="Mon", availability_rules=[]
    )
    start = datetime(2026, 12, 14, 19, tzinfo=timezone.utc)
    assert within_schedule(station, start, start + timedelta(hours=2))
    assert not within_schedule(station, start, start + timedelta(hours=4))
    assert occupied_peak([(1, 2), (2, 3)], 1, 3) == 1
    assert occupied_peak([(1, 3), (2, 4)], 1, 4) == 2


def test_assistant_and_reconnect(client, monkeypatch):
    reg = client.post(
        "/api/v1/auth/register",
        json=dict(
            full_name="Test Driver",
            email="websocket@example.com",
            password="UserPass@2026!",
            confirm_password="UserPass@2026!",
        ),
    )
    assert reg.status_code == 201
    for _ in range(2):
        with client.websocket_connect("/ws/notifications") as ws:
            assert ws.receive_json()["type"] == "connected"
            ws.send_text("ping")
            assert ws.receive_json()["type"] == "pong"
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/notifications", headers={"origin": "https://unknown.invalid"}):
            pass
    token = reg.json()["data"]["csrf_token"]
    assert client.post("/api/v1/assistant/chat", json=dict(message="test")).status_code == 403
    sent = []

    class Provider:
        def __init__(self, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kw):
            sent.append(str(kw["json"]))
            return SimpleNamespace(
                status_code=200,
                json=lambda: dict(choices=[dict(message=dict(content="Battery guidance."))]),
            )

    monkeypatch.setattr(ai.httpx, "AsyncClient", Provider)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "LLM_API_KEY", "fixture")

    def ask(q, lang):
        return client.post(
            "/api/v1/assistant/chat", headers={"X-CSRF-Token": token}, json=dict(message=q, language=lang)
        ).json()["data"]

    assert "ಇತ್ತೀಚಿನ ಬುಕಿಂಗ್" in ask("ನನ್ನ ಬುಕಿಂಗ್", "kn")["reply"]
    assert "भुगतान" in ask("भुगतान", "hi")["reply"]
    assert len(sent) == 0
    answer = ask("battery health websocket@example.com secretinfo", "en")
    assert answer["mode_used"] == "llm_rag" and answer["sources"]
    assert len(sent) == 1 and "secretinfo" not in sent[0] and "websocket@example.com" not in sent[0]


def test_solar_capacity_and_night():
    from decimal import Decimal as D
    from app.services.session_service import estimated_solar

    st = SimpleNamespace(has_solar=True, solar_capacity_kw=2)
    noon = datetime(2026, 12, 14, 6, 30, tzinfo=timezone.utc)
    assert estimated_solar(st, noon, 3600, D("6")) == 2
    assert estimated_solar(st, noon + timedelta(hours=10), 3600, D("6")) == 0


@pytest.mark.parametrize(
    "query",
    [
        "What is the warranty on an imported 2030 e-bike?",
        "What is the capital of Mongolia?",
        "Does my EV battery have a warranty?",
        "quasar nebula zyxwvuquasar",
    ],
)
def test_unknown_topics_do_not_return_random_guides(query):
    from app.rag.grounding import guide_topics, normalized

    assert not guide_topics(normalized(query))


def test_rag_citations_and_privacy(client, monkeypatch):
    from app.rag.grounding import public_question

    registration = client.post(
        "/api/v1/auth/register",
        json=dict(
            full_name="Example Driver",
            email="guide-test@example.org",
            password="UserPass@2026!",
            confirm_password="UserPass@2026!",
        ),
    )
    token = registration.json()["data"]["csrf_token"]

    def chat(text):
        res = client.post("/api/v1/assistant/chat", headers={"X-CSRF-Token": token}, json={"message": text})
        assert res.status_code == 200
        return res.json()["data"]

    for text in ("What is the warranty on an imported 2030 e-bike?", "Name the capital of Mongolia"):
        answer = chat(text)
        assert answer["mode_used"] == "no_evidence" and answer["sources"] == []
        assert "couldn't find" in answer["reply"]
    answer = chat("What is the difference between Type 2 and CCS2 connectors?")
    assert "CCS2" in answer["reply"] and "Type 2" in answer["reply"]
    assert len(answer["sources"]) == 1 and "02_connectors" in answer["sources"][0]["source"]
    assert "CCS2" in answer["sources"][0]["excerpt"]
    assert "06_platform" in chat("Can I cancel my booking?")["sources"][0]["source"]
    assert "05_host" in chat("What are host verification rules?")["sources"][0]["source"]
    prompt = public_question(
        "compare ccs2 vs type 2. Call Daisy 919900991111 daisy@example.com", ["connector"]
    )
    assert "ccs2" in prompt and "type 2" in prompt
    assert "daisy" not in prompt.lower() and "9900" not in prompt and "@" not in prompt
    monkeypatch.setattr("app.ai.assistant_service.get_vector_store", lambda: None)
    unavailable = chat("What is CCS2?")
    assert unavailable["mode_used"] == "no_evidence" and unavailable["sources"] == []


def test_smart_price_respects_bounds_time_and_demand(monkeypatch):
    from decimal import Decimal as D
    from app.services import pricing_service as pricing

    db = MagicMock()
    db.query.return_value.filter.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.scalar.return_value = 2
    station = SimpleNamespace(
        id=1, name="Test", electricity_cost_per_kwh=D("7"), price_per_kwh=D("10"), has_solar=False
    )
    setting = SimpleNamespace(
        min_price_per_kwh=D("8"),
        max_price_per_kwh=D("13"),
        base_price_per_kwh=D("10"),
        desired_profit_margin_pct=D("20"),
        peak_multiplier=D("1.25"),
        off_peak_discount_pct=D("10"),
        solar_discount_pct=D("20"),
    )

    def price(hour, demand=0):
        monkeypatch.setattr(
            pricing,
            "datetime",
            SimpleNamespace(now=lambda zone: datetime(2026, 12, 14, hour, 0, tzinfo=zone)),
        )
        return pricing.compute_smart_price_recommendation(db, station, setting, demand)[
            "suggested_price_per_kwh"
        ]

    assert price(12) == 10 and price(18) == 12.5 and price(18, 6) == 13
    assert price(14) == 9
    station.has_solar = True
    assert price(14) == 8


def test_mail_links_local_and_public(monkeypatch):
    server = MagicMock()
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", lambda *a, **k: server)
    for k, v in dict(
        SMTP_HOST="smtp.gmail.com",
        SMTP_FROM="app@example.com",
        SMTP_USER="app@example.com",
        SMTP_PASSWORD="abcd efgh ijkl mnop",
        SMTP_IMPLICIT_TLS=True,
        SMTP_PORT=465,
        FRONTEND_URL="http://localhost:5173",
    ).items():
        monkeypatch.setattr(settings, k, v)
    assert mail.send_link("student@example.org", "sample_token", "reset")
    body = server.send_message.call_args.args[0].get_content()
    assert "Enter reset code" in body and "computer running" in body
    server.login.assert_called_once_with("app@example.com", "abcdefghijklmnop")
    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert not mail.send_link("student@example.org", "sample_token", "reset")
    monkeypatch.setattr(settings, "FRONTEND_URL", "https://ev.example.org/")
    assert mail.send_link("student@example.org", "sample_token", "verify")
    assert (
        "https://ev.example.org/verify-email#token=sample_token"
        in server.send_message.call_args.args[0].get_content()
    )
    assert not server.starttls.called


def test_assistant_receives_only_relevant_terms(monkeypatch):
    from app.rag.grounding import select_evidence

    # A high vector score on an unrelated guide must never be enough.
    unrelated = {"source": "other.md", "content": "How to estimate your cost", "similarity": 0.96}
    assert select_evidence("ccs2 connector", ["connector"], [unrelated]) == []
