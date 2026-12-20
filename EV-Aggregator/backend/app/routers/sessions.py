from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_host, get_current_user
from app.database.connection import get_db
from app.models.auth import User
from app.models.booking import Booking, ChargingSession
from app.models.host import Host
from app.schemas.common import ApiResponse
from app.schemas.session import (
    ChargingSessionResponse,
    SessionFastForwardRequest,
    SessionStartRequest,
)
from app.services.session_service import (
    fast_forward_demo_session,
    get_authorized_session,
    serialize_session,
    start_charging_session,
    stop_charging_session,
)
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/sessions", tags=["Charging Sessions"])


@router.get("/mine", response_model=ApiResponse[List[ChargingSessionResponse]])
def list_my_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ChargingSession)
        .filter(ChargingSession.user_id == current_user.id)
        .order_by(ChargingSession.started_at.desc())
        .all()
    )
    out = []
    for s in sessions:
        refreshed = get_authorized_session(db, current_user, s.id)
        out.append(serialize_session(db, refreshed))
    return ApiResponse(data=out)


@router.get("/host", response_model=ApiResponse[List[ChargingSessionResponse]])
def list_host_sessions(
    host: Host = Depends(get_current_host),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ChargingSession)
        .join(Booking, ChargingSession.booking_id == Booking.id)
        .filter(Booking.host_id == host.id)
        .order_by(ChargingSession.started_at.desc())
        .all()
    )
    out = []
    for s in sessions:
        refreshed = get_authorized_session(db, current_user, s.id)
        out.append(serialize_session(db, refreshed))
    return ApiResponse(data=out)


@router.post("/start", response_model=ApiResponse[ChargingSessionResponse], status_code=status.HTTP_201_CREATED)
def start_session(
    payload: SessionStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = start_charging_session(db, current_user, payload.booking_id)
    return ApiResponse(message="Charging session started (Demo Simulation Mode)", data=serialize_session(db, s))


@router.get("/{session_id}", response_model=ApiResponse[ChargingSessionResponse])
async def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_authorized_session(db, current_user, session_id)
    dto = serialize_session(db, s)
    await ws_manager.broadcast_session(session_id, {"type": "session_update", "data": dto.model_dump(mode="json")})
    return ApiResponse(data=dto)


@router.post("/{session_id}/fast-forward", response_model=ApiResponse[ChargingSessionResponse])
async def fast_forward_session(
    session_id: int,
    payload: SessionFastForwardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = fast_forward_demo_session(db, current_user, session_id, payload.minutes)
    dto = serialize_session(db, s)
    await ws_manager.broadcast_session(session_id, {"type": "session_update", "data": dto.model_dump(mode="json")})
    return ApiResponse(message=f"Simulated +{payload.minutes} minutes", data=dto)


@router.post("/{session_id}/stop", response_model=ApiResponse[ChargingSessionResponse])
async def stop_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = stop_charging_session(db, current_user, session_id)
    dto = serialize_session(db, s)
    await ws_manager.broadcast_session(session_id, {"type": "session_update", "data": dto.model_dump(mode="json")})
    return ApiResponse(message="Charging session completed", data=dto)
