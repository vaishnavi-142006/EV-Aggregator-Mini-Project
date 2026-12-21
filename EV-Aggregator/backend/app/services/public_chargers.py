"""Read-only public network search. No provider record is a bookable station."""

import asyncio
import time
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import httpx

from app.core.config import settings
from app.core.exceptions import AppException
from app.utils.geo import haversine_km

VDYUT = "https://api.vdyut.in/ocpi/2.2.1"
GEOAPIFY = "https://api.geoapify.com/v2/places"
LIMIT = 40


def text(value, limit=160):
    return value.strip()[:limit] if isinstance(value, str) else ""


def coordinates(lat, lon):
    try:
        a, b = float(lat), float(lon)
        if -90 <= a <= 90 and -180 <= b <= 180:
            return a, b
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def directory_rows(body):
    features = body.get("features") if isinstance(body, dict) else None
    if not isinstance(features, list):
        raise ValueError("Malformed directory")
    rows = []
    for feature in features[:LIMIT]:
        p = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(p, dict):
            continue
        source = p.get("datasource")
        raw = source.get("raw") if isinstance(source, dict) else {}
        raw = raw if isinstance(raw, dict) else {}
        if str(raw.get("access", "")).lower() in {"no", "private"} or p.get("access") == "private":
            continue
        point = coordinates(p.get("lat"), p.get("lon"))
        if point is None:
            geometry = feature.get("geometry") or {}
            xy = geometry.get("coordinates") if isinstance(geometry, dict) else None
            if isinstance(xy, list) and len(xy) == 2:
                point = coordinates(xy[1], xy[0])
        if not point:
            continue
        operator = text(p.get("operator")) or text(raw.get("operator")) or text(raw.get("brand"))
        name = text(p.get("name")) or text(raw.get("name")) or operator or "EV charging station"
        address = text(p.get("formatted"), 300) or text(p.get("address_line2"))
        rows.append(
            dict(
                source="Geoapify",
                id="geo:" + (text(p.get("place_id"), 512) or str(point)),
                name=name,
                operator=operator,
                address=address,
                lat=point[0],
                lon=point[1],
                hours=text(p.get("opening_hours")) or text(raw.get("opening_hours")),
                free=None,
                total=None,
                checked_at=None,
                price=None,
                power=None,
                connector=None,
            )
        )
    return rows


async def directory(client, lat, lon, radius):
    if not settings.GEOAPIFY_API_KEY.strip():
        raise AppException("Geoapify is not configured. Set GEOAPIFY_API_KEY on the server.", 503)
    # Places v2 accepts the key in a header, outside the URL and access logs.
    res = await client.post(
        GEOAPIFY,
        headers={"X-API-Key": settings.GEOAPIFY_API_KEY},
        json={
            "categories": ["service.vehicle.charging_station"],
            "filter": {"type": "circle", "lon": lon, "lat": lat, "radius": radius * 1000},
            "bias": {"type": "proximity", "lon": lon, "lat": lat},
            "limit": LIMIT,
        },
    )
    if res.status_code in (401, 403):
        raise AppException("Geoapify rejected the server key. Check Places API access.", 503)
    if res.status_code == 429:
        raise AppException("Geoapify search quota reached. Try again later.", 429)
    res.raise_for_status()
    return directory_rows(res.json())


def tariffs(items):
    """Only quote a single, unconditional INR energy price, including reported GST."""
    rates = {}
    for t in items:
        try:
            if t["party_id"] != "VDY" or t["currency"] != "INR" or t["country_code"] != "IN":
                continue
            (element,) = t["elements"]
            (component,) = element["price_components"]
            if element.get("restrictions") or component["type"] != "ENERGY":
                continue
            amount = Decimal(str(component["price"]))
            vat = Decimal(str(component["vat"]))
            if not (0 <= amount <= 10000 and 0 <= vat <= 100):
                continue
            total = amount * (1 + vat / 100)
            rates[t["id"]] = float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        except (AttributeError, TypeError, ValueError, KeyError, InvalidOperation):
            continue
    return rates


def operator_rows(items, rates, stamp):
    rows = []
    for item in items:
        if (
            not isinstance(item, dict)
            or item.get("publish") is not True
            or item.get("party_id") != "VDY"
            or item.get("country_code") != "IN"
            or not text(item.get("id"))
        ):
            continue
        pos = item.get("coordinates")
        if not isinstance(pos, dict):
            continue
        point = coordinates(pos.get("latitude"), pos.get("longitude"))
        evses = item.get("evses")
        if not point or not isinstance(evses, list):
            continue
        guns = [e for e in evses if isinstance(e, dict) and e.get("status") != "REMOVED"]
        if not guns:
            continue
        states = [text(g.get("status")) for g in guns]
        free = states.count("AVAILABLE")
        known = {"AVAILABLE", "BLOCKED", "CHARGING", "RESERVED", "INOPERATIVE", "OUTOFORDER"}
        if not free and any(s not in known for s in states):
            free = None
        prices, powers, standards = set(), [], set()
        for gun in guns:
            connectors = gun.get("connectors")
            if not isinstance(connectors, list) or not connectors:
                prices.add(None)
                continue
            for c in connectors:
                if not isinstance(c, dict):
                    prices.add(None)
                    continue
                ids = c.get("tariff_ids")
                if isinstance(ids, list) and len(ids) == 1:
                    prices.add(rates.get(text(ids[0])))
                else:
                    prices.add(None)
                watts = c.get("max_electric_power")
                if isinstance(watts, (int, float)) and 0 < watts <= 5000000:
                    powers.append(watts / 1000)
                standards.add(text(c.get("standard")))
        address, city = text(item.get("address")), text(item.get("city"))
        if city and not address.lower().endswith(city.lower()):
            address = ", ".join(filter(None, [address, city]))
        rows.append(
            dict(
                id="vdy:" + text(item["id"]),
                source="VDYUT",
                operator="VDYUT",
                name=text(item.get("name")) or "VDYUT charger",
                address=address,
                lat=point[0],
                lon=point[1],
                price=next(iter(prices)) if len(prices) == 1 else None,
                power=max(powers, default=None),
                connector="CCS2" if standards == {"IEC_62196_T2_COMBO"} else None,
                hours="24/7"
                if isinstance(item.get("opening_times"), dict)
                and item["opening_times"].get("twentyfourseven") is True
                else "",
                free=free if stamp else None,
                total=len(guns),
                checked_at=stamp,
            )
        )
    return rows


async def ocpi(client, resource):
    rows, times = [], []
    for offset in range(0, 500, 100):
        res = await client.get(f"{VDYUT}/{resource}", params={"offset": offset, "limit": 100})
        res.raise_for_status()
        body = res.json()
        if (
            not isinstance(body, dict)
            or body.get("status_code") != 1000
            or not isinstance(body.get("data"), list)
        ):
            raise ValueError("Invalid OCPI response")
        page = body["data"]
        rows.extend(page)
        times.append(text(body.get("timestamp")))
        if len(page) < 100 or len(rows) >= int(res.headers.get("X-Total-Count", "501")):
            break
    return rows, min(times)


# Share one short-lived public snapshot across users. No search coordinates are cached.
_snapshot = None
_lock = asyncio.Lock()


async def operator(client):
    global _snapshot
    async with _lock:
        if _snapshot and time.monotonic() < _snapshot[0]:
            return _snapshot[1]
        locations, prices = await asyncio.gather(
            ocpi(client, "locations"), ocpi(client, "tariffs"), return_exceptions=True
        )
        if isinstance(locations, BaseException):
            raise locations
        items, stamp = locations
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(stamp)).total_seconds()
            if not -60 <= age <= 180:
                stamp = None
        except (ValueError, TypeError):
            stamp = None
        rates = {} if isinstance(prices, BaseException) else tariffs(prices[0])
        result = (operator_rows(items, rates, stamp), bool(rates))
        _snapshot = (time.monotonic() + 60, result)
        return result


async def public_search(lat, lon, radius):
    # A failure in one network must not hide another network or affect host bookings.
    async with httpx.AsyncClient(timeout=10.0) as client:
        directory_result, feed = await asyncio.gather(
            asyncio.wait_for(directory(client, lat, lon, radius), 12),
            asyncio.wait_for(operator(client), 12),
            return_exceptions=True,
        )
    warnings = []
    directory_failed = isinstance(directory_result, Exception)
    if directory_failed:
        warnings.append(
            directory_result.message
            if isinstance(directory_result, AppException)
            else "Geoapify directory unavailable. Retry the search later."
        )
        directory_result = []
    if isinstance(feed, Exception):
        warnings.append("VDYUT status feed unavailable. Check with the operator.")
        live = []
    else:
        live, has_rates = feed
        if not has_rates:
            warnings.append("VDYUT prices are unavailable.")
    if directory_failed and isinstance(feed, Exception):
        raise AppException(" ".join(warnings), 503)
    results, seen = [], set()
    for row in [*live, *directory_result]:
        dist = haversine_km(lat, lon, row["lat"], row["lon"])
        if dist > radius or row["id"] in seen:
            continue
        # Never transfer a live reading to a nearby charger of a different network.
        if row["source"] == "Geoapify" and "vdyut" in (row["name"] + row["operator"]).lower():
            if any(haversine_km(row["lat"], row["lon"], s["lat"], s["lon"]) <= 0.05 for s in live):
                continue
        seen.add(row["id"])
        results.append({**row, "distance_km": dist})
    results.sort(key=lambda s: s["distance_km"])
    return {"stations": results, "warnings": warnings, "directory_limit": LIMIT}
