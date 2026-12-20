from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.booking import Booking
from app.models.community import Review
from app.models.host import Host
from app.models.station import ChargingStation
from app.schemas.common import ApiResponse
from app.schemas.community import (
    ReviewCreateRequest,
    ReviewReportRequest,
    ReviewResponse,
    StationRatingSummary,
)
from app.services.notification_service import create_notification

router = APIRouter(prefix="/reviews", tags=["Ratings & Reviews"])


def _serialize_review(db: Session, r: Review) -> ReviewResponse:
    booking = db.query(Booking).filter(Booking.id == r.booking_id).first()
    station = db.query(ChargingStation).filter(ChargingStation.id == r.station_id).first()
    reviewer = db.query(User).options(joinedload(User.profile)).filter(User.id == r.reviewer_user_id).first()
    target = db.query(User).options(joinedload(User.profile)).filter(User.id == r.target_user_id).first()
    return ReviewResponse(
        id=r.id,
        booking_id=r.booking_id,
        booking_reference=booking.booking_reference if booking else "",
        station_id=r.station_id,
        station_name=station.name if station else "Station",
        reviewer_user_id=r.reviewer_user_id,
        reviewer_name=reviewer.profile.full_name if reviewer and reviewer.profile else "Member",
        target_user_id=r.target_user_id,
        target_name=target.profile.full_name if target and target.profile else "Member",
        review_direction=r.review_direction,
        rating=r.rating,
        comment=r.comment,
        is_verified_booking=r.is_verified_booking,
        is_reported=r.is_reported,
        report_reason=r.report_reason,
        is_hidden=r.is_hidden,
        created_at=r.created_at,
    )


def _recalculate_ratings(db: Session, station_id: int, host_id: int) -> None:
    st_avg, st_cnt = (
        db.query(func.coalesce(func.avg(Review.rating), 0), func.count(Review.id))
        .filter(
            Review.station_id == station_id,
            Review.review_direction == "user_to_host",
            Review.is_hidden.is_(False),
        )
        .first()
    )
    station = db.query(ChargingStation).filter(ChargingStation.id == station_id).first()
    if station:
        station.average_rating = Decimal(str(round(float(st_avg or 0), 2)))
        station.review_count = int(st_cnt or 0)

    host = db.query(Host).filter(Host.id == host_id).first()
    if host:
        h_avg, h_cnt = (
            db.query(func.coalesce(func.avg(Review.rating), 0), func.count(Review.id))
            .filter(
                Review.target_user_id == host.user_id,
                Review.review_direction == "user_to_host",
                Review.is_hidden.is_(False),
            )
            .first()
        )
        host.average_rating = Decimal(str(round(float(h_avg or 0), 2)))
        host.total_reviews = int(h_cnt or 0)


@router.get("/station/{station_id}", response_model=ApiResponse[List[ReviewResponse]])
def get_station_reviews(station_id: int, db: Session = Depends(get_db)):
    items = (
        db.query(Review)
        .filter(
            Review.station_id == station_id,
            Review.review_direction == "user_to_host",
            Review.is_hidden.is_(False),
        )
        .order_by(Review.created_at.desc())
        .all()
    )
    return ApiResponse(data=[_serialize_review(db, r) for r in items])


@router.get("/station/{station_id}/summary", response_model=ApiResponse[StationRatingSummary])
def get_station_rating_summary(station_id: int, db: Session = Depends(get_db)):
    items = (
        db.query(Review)
        .filter(
            Review.station_id == station_id,
            Review.review_direction == "user_to_host",
            Review.is_hidden.is_(False),
        )
        .all()
    )
    dist = {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
    for r in items:
        dist[str(r.rating)] = dist.get(str(r.rating), 0) + 1
    avg = round(sum(r.rating for r in items) / len(items), 2) if items else 0.0
    return ApiResponse(
        data=StationRatingSummary(
            station_id=station_id,
            average_rating=avg,
            total_reviews=len(items),
            distribution=dist,
        )
    )


@router.get("/mine", response_model=ApiResponse[dict])
def get_my_reviews_and_pending(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    authored = (
        db.query(Review)
        .filter(Review.reviewer_user_id == current_user.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    received = (
        db.query(Review)
        .filter(Review.target_user_id == current_user.id, Review.is_hidden.is_(False))
        .order_by(Review.created_at.desc())
        .all()
    )

    reviewed_booking_ids = {r.booking_id for r in authored}
    role_name = current_user.role.name if current_user.role else ""
    pending_bookings = []
    if role_name == "ev_user":
        paid_bookings = (
            db.query(Booking)
            .filter(Booking.user_id == current_user.id, Booking.status == "paid")
            .all()
        )
        for b in paid_bookings:
            if b.id not in reviewed_booking_ids:
                st = db.query(ChargingStation).filter(ChargingStation.id == b.station_id).first()
                pending_bookings.append(
                    {
                        "booking_id": b.id,
                        "booking_reference": b.booking_reference,
                        "station_id": b.station_id,
                        "station_name": st.name if st else "Station",
                        "direction": "user_to_host",
                    }
                )
    elif role_name == "charging_host" and current_user.host:
        paid_bookings = (
            db.query(Booking)
            .filter(Booking.host_id == current_user.host.id, Booking.status == "paid")
            .all()
        )
        for b in paid_bookings:
            if b.id not in reviewed_booking_ids:
                u = db.query(User).options(joinedload(User.profile)).filter(User.id == b.user_id).first()
                pending_bookings.append(
                    {
                        "booking_id": b.id,
                        "booking_reference": b.booking_reference,
                        "station_id": b.station_id,
                        "customer_name": u.profile.full_name if u and u.profile else "EV Driver",
                        "direction": "host_to_user",
                    }
                )

    return ApiResponse(
        data={
            "authored": [_serialize_review(db, r).model_dump(mode="json") for r in authored],
            "received": [_serialize_review(db, r).model_dump(mode="json") for r in received],
            "pending_reviews": pending_bookings,
        }
    )


@router.post("", response_model=ApiResponse[ReviewResponse], status_code=status.HTTP_201_CREATED)
def submit_review(
    payload: ReviewCreateRequest,
    current_user: User = Depends(require_roles("ev_user", "charging_host")),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).filter(Booking.id == payload.booking_id).first()
    if not booking:
        raise NotFoundError("Booking not found")
    if booking.status != "paid":
        raise AppException("Reviews can only be submitted after a completed and paid booking.")

    host = db.query(Host).filter(Host.id == booking.host_id).first()
    if not host:
        raise NotFoundError("Host not found")

    if booking.user_id == current_user.id:
        direction = "user_to_host"
        target_user_id = host.user_id
    elif host.user_id == current_user.id:
        direction = "host_to_user"
        target_user_id = booking.user_id
    else:
        raise ForbiddenError("You are not a participant in this booking")

    dup = (
        db.query(Review)
        .filter(Review.booking_id == booking.id, Review.reviewer_user_id == current_user.id)
        .first()
    )
    if dup:
        raise ConflictError("You have already submitted a review for this booking.")

    review = Review(
        booking_id=booking.id,
        station_id=booking.station_id,
        reviewer_user_id=current_user.id,
        target_user_id=target_user_id,
        review_direction=direction,
        rating=payload.rating,
        comment=payload.comment,
        is_verified_booking=True,
    )
    db.add(review)
    db.flush()

    _recalculate_ratings(db, booking.station_id, booking.host_id)
    create_notification(
        db,
        user_id=target_user_id,
        event_type="new_review",
        title="New Rating & Review",
        message=f"You received a {payload.rating}-star verified review for booking {booking.booking_reference}.",
        related_entity_type="review",
        related_entity_id=review.id,
    )
    db.commit()
    db.refresh(review)
    return ApiResponse(message="Review submitted", data=_serialize_review(db, review))


@router.post("/{review_id}/report", response_model=ApiResponse[dict])
def report_review(
    review_id: int,
    payload: ReviewReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise NotFoundError("Review not found")
    review.is_reported = True
    review.report_reason = payload.reason
    db.commit()
    return ApiResponse(message="Review reported for administrator moderation", data={"reported": True})
