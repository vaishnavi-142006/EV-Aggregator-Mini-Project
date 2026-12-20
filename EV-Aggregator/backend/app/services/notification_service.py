import anyio
from sqlalchemy.orm import Session

from app.models.community import Notification, NotificationPreference
from app.websocket.manager import ws_manager


def _pref_allows(pref: NotificationPreference | None, event_type: str) -> bool:
    if not pref:
        return True
    if "booking" in event_type:
        return pref.booking_alerts
    if "session" in event_type or "charging" in event_type:
        return pref.session_alerts
    if "payment" in event_type or "refund" in event_type:
        return pref.payment_alerts
    if "pricing" in event_type:
        return pref.pricing_alerts
    if "battery" in event_type:
        return pref.low_battery_alerts
    return True


def emit_notification_ws(notif: Notification) -> None:
    """Emit a persisted notification over WebSocket only when the target user is connected."""
    if notif.user_id not in ws_manager.user_connections:
        return
    payload = {
        "type": "notification",
        "data": {
            "id": notif.id,
            "event_type": notif.event_type,
            "title": notif.title,
            "message": notif.message,
            "related_entity_type": notif.related_entity_type,
            "related_entity_id": notif.related_entity_id,
            "is_read": notif.is_read,
            "created_at": notif.created_at.isoformat() if notif.created_at else None,
        },
    }
    try:
        anyio.from_thread.run(ws_manager.send_to_user, notif.user_id, payload)
    except RuntimeError:
        # Already inside event loop or no loop active during sync test
        pass


def create_notification(
    db: Session,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: int | None = None,
    *,
    flush: bool = True,
    emit_ws: bool = True,
) -> Notification | None:
    """Persist a notification in PostgreSQL (Supabase) and emit over WebSocket if connected."""
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()
    if not _pref_allows(pref, event_type):
        return None

    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title,
        message=message,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        is_read=False,
    )
    db.add(notif)
    if flush:
        db.flush()
    if emit_ws:
        emit_notification_ws(notif)
    return notif


async def push_notification_async(
    db: Session,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: int | None = None,
) -> Notification | None:
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()
    if not _pref_allows(pref, event_type):
        return None
    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title,
        message=message,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        is_read=False,
    )
    db.add(notif)
    db.flush()
    await ws_manager.send_to_user(
        user_id,
        {
            "type": "notification",
            "data": {
                "id": notif.id,
                "event_type": notif.event_type,
                "title": notif.title,
                "message": notif.message,
                "related_entity_type": notif.related_entity_type,
                "related_entity_id": notif.related_entity_id,
                "is_read": notif.is_read,
                "created_at": notif.created_at.isoformat() if notif.created_at else None,
            },
        },
    )
    return notif
