from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_roles
from app.core.exceptions import AppException, NotFoundError
from app.database.connection import get_db
from app.models.auth import Role, User, UserProfile
from app.models.booking import Booking, ChargingSession
from app.models.community import Review, SupportTicket
from app.models.finance import Payment
from app.models.host import Host, HostVerification
from app.models.station import ChargingStation
from app.models.system import AuditLog, PlatformSetting
from app.schemas.common import ApiResponse
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification
from app.services.verification_service import on_disk, required_evidence, safety_records, safety_confirmed
from app.services.payment_service import process_refund, serialize_payment

router = APIRouter(prefix="/admin", tags=["Administrator"])


class VerificationDecisionRequest(BaseModel):
    identity_document_id: Optional[int] = Field(default=None, gt=0)
    charger_photo_id: Optional[int] = Field(default=None, gt=0)
    decision: str = Field(pattern="^(approved|rejected|suspended)$")
    remarks: Optional[str] = Field(default=None, max_length=1000)


class UserSuspendRequest(BaseModel):
    suspended: bool
    reason: Optional[str] = Field(default=None, max_length=255)


class RefundRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class ReviewModerationRequest(BaseModel):
    is_hidden: bool
    moderation_note: Optional[str] = Field(default=None, max_length=255)


class TicketUpdateRequest(BaseModel):
    status: str = Field(pattern="^(open|in_review|resolved|closed)$")
    admin_response: Optional[str] = Field(default=None, max_length=2000)


class PlatformSettingRequest(BaseModel):
    setting_key: str = Field(min_length=2, max_length=80)
    setting_value: str = Field(min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=255)


@router.get("/dashboard", response_model=ApiResponse[dict])
def admin_dashboard(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    total_ev_users = (
        db.query(func.count(User.id))
        .join(Role, User.role_id == Role.id)
        .filter(Role.name == "ev_user", User.is_deleted.is_(False))
        .scalar()
        or 0
    )
    # One admin-only row per host, including accounts with no station yet.
    host_rows = (
        db.query(Host.id, Host.business_name, Host.verification_status, UserProfile.full_name,
                 User.is_active, User.is_suspended)
        .join(User, User.id == Host.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(User.is_deleted.is_(False))
        .order_by(Host.id.desc())
        .all()
    )
    total_hosts = len(host_rows)
    verified_hosts = sum(h.verification_status == "approved" for h in host_rows)
    listings = {
        h.id: {
            "host_id": h.id,
            "name": h.business_name or h.full_name or f"Host #{h.id}",
            "verification_status": h.verification_status,
            "account_active": h.is_active and not h.is_suspended,
            "stations": [],
        }
        for h in host_rows
    }
    pending_verifications = (
        db.query(func.count(HostVerification.id)).filter(HostVerification.status == "pending").scalar() or 0
    )
    station_rows = (
        db.query(ChargingStation.id, ChargingStation.host_id, ChargingStation.name,
                 ChargingStation.is_active, ChargingStation.availability_status)
        .filter(ChargingStation.is_deleted.is_(False))
        .order_by(ChargingStation.id.desc())
        .all()
    )
    total_stations = len(station_rows)
    active_stations = sum(bool(s.is_active) for s in station_rows)
    for station in station_rows:
        if station.host_id in listings:
            listings[station.host_id]["stations"].append({
                "id": station.id, "name": station.name, "is_active": station.is_active,
                "status": station.availability_status,
            })

    booking_rows = db.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all()
    total_bookings = sum(int(c) for _, c in booking_rows)
    completed_bookings = sum(int(c) for st, c in booking_rows if st in {"completed", "paid"})

    total_energy = (
        db.query(func.coalesce(func.sum(ChargingSession.billable_energy_kwh), 0))
        .filter(ChargingSession.status == "completed")
        .scalar()
        or 0
    )
    payments = db.query(Payment).filter(Payment.status == "completed").all()
    tx_val = sum(float(p.gross_amount_inr) for p in payments)
    commission_val = sum(float(p.platform_commission_inr) for p in payments)

    monthly = {}
    for p in payments:
        k = (p.paid_at or p.created_at).strftime("%Y-%m")
        monthly.setdefault(
            k, {"month": k, "transaction_value_inr": 0.0, "commission_inr": 0.0, "sessions": 0}
        )
        monthly[k]["transaction_value_inr"] += float(p.gross_amount_inr)
        monthly[k]["commission_inr"] += float(p.platform_commission_inr)
        monthly[k]["sessions"] += 1

    return ApiResponse(
        data={
            "stats": {
                "total_ev_users": int(total_ev_users),
                "total_hosts": total_hosts,
                "verified_hosts": verified_hosts,
                "pending_verifications": int(pending_verifications),
                "total_stations": total_stations,
                "active_stations": active_stations,
                "total_bookings": total_bookings,
                "completed_bookings": completed_bookings,
                "total_energy_kwh": round(float(total_energy), 2),
                "total_transaction_value_inr": round(tx_val, 2),
                "platform_commission_inr": round(commission_val, 2),
            },
            "host_listings": list(listings.values()),
            "monthly_growth": [monthly[k] for k in sorted(monthly.keys())],
        }
    )


@router.get("/users", response_model=ApiResponse[list])
def list_users(
    role: Optional[str] = Query(default=None),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.is_deleted.is_(False))
    )
    if role:
        q = q.filter(Role.name == role)
    users = q.order_by(User.created_at.desc()).all()
    return ApiResponse(
        data=[
            {
                "id": u.id,
                "public_id": u.public_id,
                "email": u.email,
                "full_name": u.profile.full_name if u.profile else u.email,
                "city": u.profile.city if u.profile else None,
                "role": u.role.name if u.role else "",
                "is_active": u.is_active,
                "is_suspended": u.is_suspended,
                "host_id": u.host.id if u.host else None,
                "host_status": u.host.verification_status if u.host else None,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ]
    )


@router.post("/users/{user_id}/suspend", response_model=ApiResponse[dict])
def toggle_user_suspension(
    user_id: int,
    payload: UserSuspendRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError("User not found")
    if user.id == admin_user.id:
        raise AppException("Administrator cannot suspend their own account")
    user.is_suspended = payload.suspended
    if user.host and payload.suspended:
        user.host.verification_status = "suspended"
        user.host.is_verified_badge = False
    elif user.host and user.host.verification_status == "suspended":
        user.host.verification_status = "not_submitted"
        user.host.is_verified_badge = False
    record_audit_log(
        db,
        action="USER_SUSPENDED" if payload.suspended else "USER_REACTIVATED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=admin_user.id,
        details={"reason": payload.reason},
    )
    db.commit()
    return ApiResponse(
        message="Account status updated", data={"user_id": user.id, "is_suspended": user.is_suspended}
    )


@router.get("/verifications", response_model=ApiResponse[list])
def list_verifications(
    status_filter: Optional[str] = Query(default=None),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(HostVerification).options(
        joinedload(HostVerification.documents), joinedload(HostVerification.host)
    )
    if status_filter:
        q = q.filter(HostVerification.status == status_filter)
    items = q.order_by(HostVerification.created_at.desc()).all()
    checks = safety_records(db, items)
    return ApiResponse(
        data=[
            {
                "id": v.id,
                "host_id": v.host_id,
                "applicant_name": v.applicant_name,
                "contact_phone": v.contact_phone,
                "property_type": v.property_type,
                "facility_description": v.facility_description,
                "parking_details": v.parking_details,
                "ownership_declaration": v.ownership_declaration,
                "safety_confirmed": safety_confirmed(v, checks),
                "evidence": required_evidence(v),
                "safety_earthing_ok": v.safety_earthing_ok,
                "safety_mcb_ok": v.safety_mcb_ok,
                "safety_weatherproof_ok": v.safety_weatherproof_ok,
                "safety_fire_extinguisher_ok": v.safety_fire_extinguisher_ok,
                "is_demo_verification": v.is_demo_verification,
                "status": v.status,
                "admin_remarks": v.admin_remarks,
                "created_at": v.created_at.isoformat(),
                "documents": [
                    {
                        "id": d.id,
                        "document_type": d.document_type,
                        "original_filename": d.original_filename,
                        "is_demo_synthetic": d.is_demo_synthetic,
                    }
                    for d in v.documents
                    if on_disk(v, d)
                ],
            }
            for v in items
        ]
    )


@router.post("/verifications/{verification_id}/decision", response_model=ApiResponse[dict])
def decide_verification(
    verification_id: int,
    payload: VerificationDecisionRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ver = db.query(HostVerification).filter(HostVerification.id == verification_id).with_for_update().first()
    if not ver:
        raise NotFoundError("Verification application not found")
    host = db.query(Host).filter(Host.id == ver.host_id).with_for_update().first()
    if not host:
        raise NotFoundError("Host not found")

    if ver.id != db.query(func.max(HostVerification.id)).filter_by(host_id=host.id).scalar():
        raise AppException("Only the most recent application may be reviewed.")
    evidence = {}
    if payload.decision != "suspended" and (ver.status != "pending" or host.verification_status != "pending"):
        raise AppException("Only a pending application can be reviewed.", status_code=409)
    if payload.decision == "approved":
        if not safety_confirmed(ver, safety_records(db, [ver])):
            raise AppException("Missing safety declarations. Return the application for resubmission.")
        evidence = required_evidence(ver)
        if not evidence.get("identity_demo_doc") or not evidence.get("charger_photo"):
            raise AppException("A sample identity document and a charger photo are required.")
        if (
            payload.identity_document_id != evidence["identity_demo_doc"]
            or payload.charger_photo_id != evidence["charger_photo"]
        ):
            raise AppException("Review and confirm both current documents before approving.")
    ver.status = payload.decision
    ver.admin_remarks = payload.remarks
    ver.reviewed_by_user_id = admin_user.id
    ver.reviewed_at = datetime.now(timezone.utc)

    host.verification_status = payload.decision
    host.is_verified_badge = payload.decision == "approved"

    create_notification(
        db,
        user_id=host.user_id,
        event_type=f"verification_{payload.decision}",
        title=f"Host Verification {payload.decision.title()}",
        message=f"Your host verification was {payload.decision}."
        + (f" Remarks: {payload.remarks}" if payload.remarks else ""),
        related_entity_type="host_verification",
        related_entity_id=ver.id,
    )
    record_audit_log(
        db,
        action=f"HOST_VERIFICATION_{payload.decision.upper()}",
        entity_type="host_verification",
        entity_id=str(ver.id),
        actor_user_id=admin_user.id,
        details={"host_id": host.id, "remarks": payload.remarks, "reviewed_documents": evidence},
    )
    db.commit()
    return ApiResponse(message=f"Verification marked {payload.decision}", data={"status": ver.status})


@router.get("/stations", response_model=ApiResponse[list])
def admin_list_stations(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    stations = (
        db.query(ChargingStation)
        .options(joinedload(ChargingStation.host))
        .filter(ChargingStation.is_deleted.is_(False))
        .order_by(ChargingStation.created_at.desc())
        .all()
    )
    return ApiResponse(
        data=[
            {
                "id": s.id,
                "name": s.name,
                "city": s.city,
                "host_id": s.host_id,
                "host_verified": bool(s.host and s.host.is_verified_badge and not s.is_demo_sample),
                "is_demo_sample": s.is_demo_sample,
                "current_type": s.current_type,
                "power_rating_kw": float(s.power_rating_kw),
                "price_per_kwh": float(s.price_per_kwh),
                "availability_status": s.availability_status,
                "is_active": s.is_active,
                "has_solar": s.has_solar,
            }
            for s in stations
        ]
    )


@router.post("/stations/{station_id}/toggle-active", response_model=ApiResponse[dict])
def admin_toggle_station(
    station_id: int,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    st = (
        db.query(ChargingStation)
        .filter(ChargingStation.id == station_id, ChargingStation.is_deleted.is_(False))
        .first()
    )
    if not st:
        raise NotFoundError("Station not found")
    st.is_active = not st.is_active
    record_audit_log(
        db,
        action="ADMIN_TOGGLED_STATION",
        entity_type="charging_station",
        entity_id=str(st.id),
        actor_user_id=admin_user.id,
        details={"is_active": st.is_active},
    )
    db.commit()
    return ApiResponse(message="Station status updated", data={"is_active": st.is_active})


@router.get("/bookings", response_model=ApiResponse[list])
def admin_bookings(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Booking)
        .options(joinedload(Booking.session))
        .order_by(Booking.created_at.desc())
        .limit(100)
        .all()
    )
    return ApiResponse(
        data=[
            {
                "id": b.id,
                "booking_reference": b.booking_reference,
                "session": (
                    {
                        "status": b.session.status,
                        "kwh": float(b.session.billable_energy_kwh),
                        "cost": float(b.session.total_cost_inr),
                        "simulated": b.session.is_simulated,
                    }
                    if b.session
                    else None
                ),
                "user_id": b.user_id,
                "station_id": b.station_id,
                "status": b.status,
                "estimated_cost_inr": float(b.estimated_cost_inr),
                "start_time": b.start_time.isoformat(),
                "end_time": b.end_time.isoformat(),
            }
            for b in items
        ]
    )


@router.get("/payments", response_model=ApiResponse[list])
def admin_payments(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = db.query(Payment).order_by(Payment.created_at.desc()).limit(100).all()
    return ApiResponse(data=[serialize_payment(db, p).model_dump(mode="json") for p in items])


@router.post("/payments/{payment_id}/refund", response_model=ApiResponse[dict])
def admin_refund(
    payment_id: int,
    payload: RefundRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    refund = process_refund(db, admin_user, payment_id, payload.reason)
    return ApiResponse(
        message="Refund " + refund.status,
        data={"refund_reference": refund.refund_reference, "amount_inr": float(refund.amount_inr)},
    )


@router.get("/reviews", response_model=ApiResponse[list])
def admin_reviews(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = db.query(Review).order_by(Review.is_reported.desc(), Review.created_at.desc()).limit(100).all()
    return ApiResponse(
        data=[
            {
                "id": r.id,
                "booking_id": r.booking_id,
                "station_id": r.station_id,
                "rating": r.rating,
                "comment": r.comment,
                "review_direction": r.review_direction,
                "is_reported": r.is_reported,
                "report_reason": r.report_reason,
                "is_hidden": r.is_hidden,
                "created_at": r.created_at.isoformat(),
            }
            for r in items
        ]
    )


@router.post("/reviews/{review_id}/moderate", response_model=ApiResponse[dict])
def moderate_review(
    review_id: int,
    payload: ReviewModerationRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise NotFoundError("Review not found")
    review.is_hidden = payload.is_hidden
    review.moderation_note = payload.moderation_note
    record_audit_log(
        db,
        action="REVIEW_MODERATED",
        entity_type="review",
        entity_id=str(review.id),
        actor_user_id=admin_user.id,
        details={"is_hidden": payload.is_hidden},
    )
    db.commit()
    return ApiResponse(message="Review moderation updated", data={"is_hidden": review.is_hidden})


@router.get("/tickets", response_model=ApiResponse[list])
def admin_tickets(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = db.query(SupportTicket).order_by(SupportTicket.created_at.desc()).all()
    return ApiResponse(
        data=[
            {
                "id": t.id,
                "user_id": t.user_id,
                "subject": t.subject,
                "category": t.category,
                "description": t.description,
                "status": t.status,
                "admin_response": t.admin_response,
                "created_at": t.created_at.isoformat(),
            }
            for t in items
        ]
    )


@router.patch("/tickets/{ticket_id}", response_model=ApiResponse[dict])
def update_ticket(
    ticket_id: int,
    payload: TicketUpdateRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    t = db.query(SupportTicket).filter(SupportTicket.id == ticket_id).first()
    if not t:
        raise NotFoundError("Ticket not found")
    t.status = payload.status
    t.admin_response = payload.admin_response
    db.commit()
    return ApiResponse(message="Support ticket updated", data={"id": t.id, "status": t.status})


@router.get("/audit-logs", response_model=ApiResponse[list])
def admin_audit_logs(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(150).all()
    return ApiResponse(
        data=[
            {
                "id": l.id,
                "actor_user_id": l.actor_user_id,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "ip_address": l.ip_address,
                "details": l.details,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ]
    )


@router.get("/settings", response_model=ApiResponse[list])
def get_platform_settings(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = db.query(PlatformSetting).all()
    return ApiResponse(
        data=[{"key": s.setting_key, "value": s.setting_value, "description": s.description} for s in items]
    )


@router.put("/settings", response_model=ApiResponse[dict])
def upsert_platform_setting(
    payload: PlatformSettingRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.setting_key == "platform_commission_pct":
        try:
            value = Decimal(payload.setting_value)
            if not value.is_finite() or not 0 <= value <= 100:
                raise ValueError
            payload.setting_value = str(value)
        except Exception:
            raise AppException("Commission must be a percentage from zero to 100.")
    elif payload.setting_key != "demo_mode_banner":
        raise AppException("Unsupported platform setting.")
    record_audit_log(
        db,
        action="PLATFORM_SETTING_UPDATED",
        entity_type="platform_setting",
        entity_id=payload.setting_key,
        actor_user_id=admin_user.id,
    )
    s = db.query(PlatformSetting).filter(PlatformSetting.setting_key == payload.setting_key).first()
    if not s:
        s = PlatformSetting(
            setting_key=payload.setting_key,
            setting_value=payload.setting_value,
            description=payload.description,
        )
        db.add(s)
    else:
        s.setting_value = payload.setting_value
        if payload.description is not None:
            s.description = payload.description
    db.commit()
    return ApiResponse(
        message="Platform setting saved", data={"key": s.setting_key, "value": s.setting_value}
    )
