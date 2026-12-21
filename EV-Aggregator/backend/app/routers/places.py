"""Authenticated geocoding and routing. Coordinates are POST bodies, never log provider URLs."""

import logging
import re

import httpx
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.dependencies import get_current_user, get_optional_user
from app.core.exceptions import AppException, RateLimitError
from app.middleware.security import InMemoryRateLimiter
from app.models.auth import User
from app.services.public_chargers import public_search

router = APIRouter(prefix="/places", tags=["Locality search and directions"])
limiter = InMemoryRateLimiter(60, 60)
# httpx logs complete request URLs (including provider API keys) at INFO.
for name in ("httpx", "httpcore"):
    logging.getLogger(name).setLevel(logging.WARNING)


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Search(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    near: Point


class Trip(BaseModel):
    start: Point
    end: Point


async def provider(user: User, path: str, **params):
    if not user:
        raise AppException(
            "Sign in to use online place search and directions. You can still drop pins.", 403
        )
    if not settings.GEOAPIFY_API_KEY:
        raise AppException("Online maps need a Geoapify key. Choose a pin or a listed station.", 503)
    if not limiter.check_and_record(str(user.id))[0]:
        raise RateLimitError("Too many searches. Please wait a minute.")
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(
                "https://api.geoapify.com/v1/" + path,
                params={**params, "apiKey": settings.GEOAPIFY_API_KEY},
            )
            if response.status_code in (401, 403):
                raise AppException("Map credentials were rejected. Check backend settings.", 503)
            if response.status_code == 429:
                raise RateLimitError("Map service limit reached. Try again later.")
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        raise AppException("Map service unavailable. Retry or choose another point.", 502) from None


def label(row):
    point = Point.model_validate(row)
    return {
        **point.model_dump(),
        "label": row.get("formatted") or row.get("name") or "Selected pin",
        "area": row.get("suburb") or row.get("district") or row.get("neighbourhood"),
        "city": row.get("city") or row.get("town") or row.get("village"),
        "state": row.get("state"),
        "precision": row.get("result_type"),
    }


@router.post("/search")
async def search(data: Search, user=Depends(get_optional_user)):
    q = re.sub(r"\bdavangere\b", "Davanagere", data.query.strip(), flags=re.I)
    args = dict(
        text=q,
        bias=f"proximity:{data.near.lon},{data.near.lat}",
        filter="countrycode:in",
        format="json",
        limit=6,
    )
    results = (await provider(user, "geocode/autocomplete", **args)).get("results", [])
    if not results and len(q) > 3:
        results = (await provider(user, "geocode/search", **args)).get("results", [])
    return [label(r) for r in results if r.get("lat") is not None and r.get("lon") is not None]


@router.post("/reverse")
async def reverse(data: Point, user=Depends(get_optional_user)):
    results = (await provider(user, "geocode/reverse", **data.model_dump(), format="json", limit=1)).get(
        "results", []
    )
    # Never snap a confirmed pin to the centre of a nearby administrative area.
    return {**label(results[0]), **data.model_dump()} if results else None


@router.post("/route")
async def route(data: Trip, user=Depends(get_optional_user)):
    a, b = data.start, data.end
    if a == b:
        raise AppException("Choose two distinct locations.")
    raw = await provider(
        user,
        "routing",
        waypoints=f"{a.lat},{a.lon}|{b.lat},{b.lon}",
        mode="drive",
        details="instruction_details",
        units="metric",
    )
    try:
        feature = raw["features"][0]
        geometry = feature["geometry"]
        lines = geometry["coordinates"]
        if geometry["type"] == "LineString":
            lines = [lines]
        points = [Point(lat=p[1], lon=p[0]) for line in lines for p in line]
        info = feature["properties"]
        steps = [
            s["instruction"]["text"]
            for leg in info.get("legs", [])
            for s in leg.get("steps", [])
            if s.get("instruction", {}).get("text")
        ]
        if len(points) < 2 or info["distance"] <= 0:
            raise ValueError
        return dict(
            path=[[p.lat, p.lon] for p in points],
            metres=info["distance"],
            seconds=info["time"],
            steps=steps,
        )
    except (TypeError, KeyError, IndexError, ValueError):
        raise AppException("No driving route was found. Move the pins closer to a road.", 422) from None


class PublicSearch(Point):
    radius_km: int = Field(default=10, ge=1, le=100, strict=True)


public_limiter = InMemoryRateLimiter(12, 60)


@router.post("/public-chargers")
async def public_chargers(data: PublicSearch, response: Response, user=Depends(get_current_user)):
    if not public_limiter.check_and_record(str(user.id))[0]:
        raise RateLimitError("Too many public searches. Please wait one minute.")
    response.headers["Cache-Control"] = "private, no-store"
    return await public_search(data.lat, data.lon, data.radius_km)
