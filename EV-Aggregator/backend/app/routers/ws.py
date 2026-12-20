from urllib.parse import urlparse
from app.core.config import settings
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_token
from app.database.connection import SessionLocal
from app.models.auth import User
from app.models.booking import Booking, ChargingSession
from app.models.host import Host
from app.websocket.manager import ws_manager

router = APIRouter(tags=["WebSockets"])


def _authenticate_ws(websocket: WebSocket) -> User | None:
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.BACKEND_CORS_ORIGINS and origin != settings.FRONTEND_URL:
        if settings.APP_ENV == "production" or urlparse(origin).netloc != websocket.headers.get("host"):
            return None
    raw = websocket.cookies.get("ev_access_token")
    if not raw:
        return None
    try:
        payload = decode_token(raw)
        if payload.get("type") != "access":
            return None
        uid = int(payload["uid"])
    except Exception:
        return None
    db: Session = SessionLocal()
    try:
        user = (
            db.query(User)
            .options(joinedload(User.role))
            .filter(
                User.id == uid,
                User.is_active.is_(True),
                User.is_suspended.is_(False),
                User.is_deleted.is_(False),
            )
            .first()
        )
        return user
    finally:
        db.close()


@router.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket):
    user = _authenticate_ws(websocket)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await ws_manager.connect_user(user.id, websocket)
    try:
        await websocket.send_json({"type": "connected", "user_id": user.id})
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect_user(user.id, websocket)


@router.websocket("/ws/sessions/{session_id}")
async def session_ws(websocket: WebSocket, session_id: int):
    user = _authenticate_ws(websocket)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    db: Session = SessionLocal()
    try:
        s = db.query(ChargingSession).filter(ChargingSession.id == session_id).first()
        if not s:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        booking = db.query(Booking).filter(Booking.id == s.booking_id).first()
        host = db.query(Host).filter(Host.id == booking.host_id).first() if booking else None
        role_name = user.role.name if user.role else ""
        if role_name != "admin" and s.user_id != user.id and (not host or host.user_id != user.id):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    finally:
        db.close()

    await ws_manager.connect_session(session_id, websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect_session(session_id, websocket)
