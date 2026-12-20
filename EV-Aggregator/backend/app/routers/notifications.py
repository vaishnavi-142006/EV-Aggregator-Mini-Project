from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.community import Notification, NotificationPreference
from app.schemas.common import ApiResponse
from app.schemas.community import (
    NotificationPreferencesRequest,
    NotificationPreferencesResponse,
    NotificationResponse,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=ApiResponse[dict])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    unread = sum(1 for n in items if not n.is_read)
    return ApiResponse(
        data={
            "unread_count": unread,
            "items": [NotificationResponse.model_validate(n, from_attributes=True).model_dump(mode="json") for n in items],
        }
    )


@router.post("/{notification_id}/read", response_model=ApiResponse[dict])
def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise NotFoundError("Notification not found")
    notif.is_read = True
    db.commit()
    return ApiResponse(message="Marked as read", data={"id": notif.id, "is_read": True})


@router.post("/read-all", response_model=ApiResponse[dict])
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return ApiResponse(message="All notifications marked as read", data={"updated": True})


@router.delete("/clear", response_model=ApiResponse[dict])
def clear_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id).delete()
    db.commit()
    return ApiResponse(message="Notifications cleared", data={"cleared": True})


@router.get("/preferences", response_model=ApiResponse[NotificationPreferencesResponse])
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=current_user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return ApiResponse(data=NotificationPreferencesResponse.model_validate(pref, from_attributes=True))


@router.patch("/preferences", response_model=ApiResponse[NotificationPreferencesResponse])
def update_preferences(
    payload: NotificationPreferencesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=current_user.id)
        db.add(pref)
        db.flush()
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(pref, k, v)
    db.commit()
    db.refresh(pref)
    return ApiResponse(
        message="Notification preferences updated",
        data=NotificationPreferencesResponse.model_validate(pref, from_attributes=True),
    )
