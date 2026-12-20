import hashlib
import httpx
import re
import json
import hmac
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.models.auth import User
from app.models.booking import Booking, ChargingSession
from app.models.finance import HostEarning, Payment, Refund
from app.models.host import Host
from app.models.station import ChargingStation
from app.schemas.payment import PaymentCreateRequest, PaymentResponse
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def serialize_payments_batch(
    db: Session,
    payments: list[Payment],
    *,
    preloaded_bookings: dict[int, Booking] | None = None,
    preloaded_stations: dict[int, ChargingStation] | None = None,
    preloaded_users: dict[int, User] | None = None,
) -> list[PaymentResponse]:
    if not payments:
        return []
    booking_ids = {p.booking_id for p in payments}
    user_ids = {p.user_id for p in payments}

    bookings = dict(preloaded_bookings) if preloaded_bookings else {}
    missing_booking_ids = booking_ids - bookings.keys()
    if missing_booking_ids:
        for b in db.query(Booking).filter(Booking.id.in_(missing_booking_ids)).all():
            bookings[b.id] = b

    station_ids = {b.station_id for b in bookings.values() if b.id in booking_ids}
    stations = dict(preloaded_stations) if preloaded_stations else {}
    missing_station_ids = station_ids - stations.keys()
    if missing_station_ids:
        for s in db.query(ChargingStation).filter(ChargingStation.id.in_(missing_station_ids)).all():
            stations[s.id] = s

    users = dict(preloaded_users) if preloaded_users else {}
    missing_user_ids = user_ids - users.keys()
    if missing_user_ids:
        for u in (
            db.query(User).options(joinedload(User.profile)).filter(User.id.in_(missing_user_ids)).all()
        ):
            users[u.id] = u

    out: list[PaymentResponse] = []
    for p in payments:
        booking = bookings.get(p.booking_id)
        station = stations.get(booking.station_id) if booking else None
        user = users.get(p.user_id)
        out.append(
            PaymentResponse(
                id=p.id,
                transaction_id=p.transaction_id,
                invoice_number=p.invoice_number,
                booking_id=p.booking_id,
                booking_reference=booking.booking_reference if booking else "",
                session_id=p.session_id,
                user_id=p.user_id,
                host_id=p.host_id,
                station_name=station.name if station else "Station",
                station_city=station.city if station else "",
                customer_name=user.profile.full_name
                if user and user.profile
                else (user.email if user else "Customer"),
                payment_method=p.payment_method,
                gateway_mode=p.gateway_mode,
                checkout_key=settings.RAZORPAY_KEY_ID
                if p.gateway_mode == "razorpay_test"
                and p.status == "pending"
                and settings.RAZORPAY_KEY_ID.startswith("rzp_test_")
                else None,
                gateway_order_id=p.gateway_order_id,
                energy_kwh=p.energy_kwh,
                rate_per_kwh=p.rate_per_kwh,
                gross_amount_inr=p.gross_amount_inr,
                platform_commission_inr=p.platform_commission_inr,
                host_net_amount_inr=p.host_net_amount_inr,
                currency=p.currency,
                status=p.status,
                failure_reason=p.failure_reason,
                paid_at=p.paid_at,
                created_at=p.created_at,
            )
        )
    return out


def serialize_payment(db: Session, p: Payment) -> PaymentResponse:
    return serialize_payments_batch(db, [p])[0]


def _record_host_earning_and_notify(
    db: Session, payment: Payment, booking: Booking, station: ChargingStation
) -> None:
    existing = db.query(HostEarning).filter(HostEarning.payment_id == payment.id).first()
    if existing:
        return
    elec_cost = (payment.energy_kwh * station.electricity_cost_per_kwh).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    net_profit = (payment.gross_amount_inr - payment.platform_commission_inr - elec_cost).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    db.add(
        HostEarning(
            host_id=payment.host_id,
            station_id=station.id,
            payment_id=payment.id,
            gross_revenue_inr=payment.gross_amount_inr,
            electricity_expense_inr=elec_cost,
            platform_commission_inr=payment.platform_commission_inr,
            net_profit_inr=net_profit,
            energy_supplied_kwh=payment.energy_kwh,
            is_reversed=False,
            earned_at=payment.paid_at or datetime.now(timezone.utc),
        )
    )
    create_notification(
        db,
        user_id=payment.user_id,
        event_type="payment_received",
        title="Payment Confirmed",
        message=f"Payment {payment.transaction_id} of INR {payment.gross_amount_inr} succeeded. Invoice {payment.invoice_number} is ready.",
        related_entity_type="payment",
        related_entity_id=payment.id,
    )
    host = db.query(Host).filter(Host.id == payment.host_id).first()
    if host:
        create_notification(
            db,
            user_id=host.user_id,
            event_type="payment_received",
            title="Host Earnings Credited",
            message=f"Received INR {payment.host_net_amount_inr} net payout for booking {booking.booking_reference}.",
            related_entity_type="payment",
            related_entity_id=payment.id,
        )


def process_payment(db: Session, user: User, payload: PaymentCreateRequest) -> Payment:
    booking = db.query(Booking).filter(Booking.id == payload.booking_id).with_for_update().first()
    if not booking:
        raise NotFoundError("Booking not found")
    if booking.user_id != user.id:
        raise ForbiddenError("You can only pay for your own bookings")
    key = None
    if payload.idempotency_key:
        key = hashlib.sha256(f"{user.id}:{booking.id}:{payload.idempotency_key}".encode()).hexdigest()
        previous = (
            db.query(Payment)
            .filter_by(user_id=user.id, booking_id=booking.id, idempotency_key=key)
            .first()
        )
        if previous:
            if previous.payment_method != payload.payment_method:
                raise ConflictError("Payment retry must use the original method.")
            return previous
    if booking.status != "completed":
        raise ConflictError("A payment requires a completed, unpaid booking.")
    gateway_mode = "razorpay_test" if payload.payment_method == "razorpay_test" else "simulated"
    if gateway_mode == "razorpay_test":
        require_test_keys()
        if payload.simulate_failure:
            raise AppException("Simulated failure is only available for simulated payments.")
    elif settings.APP_ENV == "production" or settings.RAZORPAY_TEST_MODE:
        raise ForbiddenError("Simulated checkout is disabled for this environment.")
    station = db.get(ChargingStation, booking.station_id)
    session_obj = booking.session
    if not session_obj or session_obj.status != "completed":
        raise ConflictError("The session has not been finalized.")
    energy_kwh = session_obj.billable_energy_kwh
    gross_amount = Decimal(session_obj.total_cost_inr).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if gross_amount < 0:
        raise AppException("Invalid session amount.")
    if gateway_mode == "razorpay_test" and gross_amount < 1:
        raise AppException("This session is below the test gateway minimum. No charge was attempted.")
    from app.models.system import PlatformSetting

    commission_rate = Decimal(str(settings.PLATFORM_COMMISSION_RATE))
    policy = db.query(PlatformSetting).filter_by(setting_key="platform_commission_pct").first()
    if policy:
        commission_rate = Decimal(policy.setting_value) / 100
    if not commission_rate.is_finite() or not 0 <= commission_rate <= 1:
        raise AppException("Administrator must check the commission percentage.")
    commission = (gross_amount * commission_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    host_net = (gross_amount - commission).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    existing_payment = booking.payment
    if existing_payment and existing_payment.status == "completed":
        raise ConflictError("Duplicate payment prevented: transaction already completed.")

    if existing_payment and existing_payment.status == "pending":
        if existing_payment.gateway_mode == gateway_mode and existing_payment.gateway_order_id:
            return existing_payment
        raise ConflictError("A payment is already pending.")
    if existing_payment and existing_payment.status == "failed":
        payment = existing_payment
        payment.idempotency_key = key
        payment.payment_method = payload.payment_method
        payment.gateway_mode = gateway_mode
        payment.energy_kwh = energy_kwh
        payment.rate_per_kwh = booking.agreed_price_per_kwh
        payment.gross_amount_inr = gross_amount
        payment.platform_commission_inr = commission
        payment.host_net_amount_inr = host_net
    else:
        payment = Payment(
            transaction_id=f"TXN-{uuid.uuid4().hex[:10].upper()}",
            idempotency_key=key,
            invoice_number=f"INV-{datetime.now(timezone.utc).strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}",
            booking_id=booking.id,
            session_id=session_obj.id if session_obj else None,
            user_id=user.id,
            host_id=booking.host_id,
            payment_method=payload.payment_method,
            gateway_mode=gateway_mode,
            energy_kwh=energy_kwh,
            rate_per_kwh=booking.agreed_price_per_kwh,
            gross_amount_inr=gross_amount,
            platform_commission_inr=commission,
            host_net_amount_inr=host_net,
            currency="INR",
            status="pending",
        )
        db.add(payment)
        db.flush()

    if payload.simulate_failure:
        payment.status = "failed"
        payment.failure_reason = "Simulated payment gateway decline (Demo mode)"
        create_notification(
            db,
            user_id=user.id,
            event_type="payment_failed",
            title="Payment Failed",
            message=f"Payment {payment.transaction_id} failed. You can retry with another method.",
            related_entity_type="payment",
            related_entity_id=payment.id,
        )
        db.commit()
        db.refresh(payment)
        return payment

    if gateway_mode == "razorpay_test":
        order = remote(
            "POST",
            "orders",
            {"amount": paise(payment), "currency": "INR", "receipt": payment.transaction_id},
        )
        if not order.get("id") or order.get("amount") != paise(payment) or order.get("currency") != "INR":
            raise AppException("Invalid gateway order.", 502)
        payment.gateway_order_id = order["id"]
        payment.failure_reason = None
        payment.status = "pending"
        db.commit()
        db.refresh(payment)
        return payment

    payment.status = "completed"
    payment.failure_reason = None
    payment.paid_at = datetime.now(timezone.utc)
    booking.status = "paid"
    _record_host_earning_and_notify(db, payment, booking, station)
    record_audit_log(
        db,
        action="PAYMENT_COMPLETED",
        entity_type="payment",
        entity_id=str(payment.id),
        actor_user_id=user.id,
        details={"amount_inr": str(payment.gross_amount_inr), "method": payment.payment_method},
    )
    db.commit()
    db.refresh(payment)
    return payment


def require_test_keys():
    if not (
        settings.RAZORPAY_TEST_MODE
        and settings.RAZORPAY_KEY_ID.startswith("rzp_test_")
        and settings.RAZORPAY_KEY_SECRET
        and settings.RAZORPAY_WEBHOOK_SECRET
    ):
        raise AppException("Razorpay test keys and webhook secret are required.", 503)


def remote(method, path, body=None):
    require_test_keys()
    try:
        response = httpx.request(
            method,
            "https://api.razorpay.com/v1/" + path,
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            json=body,
            timeout=12,
        )
        response.raise_for_status()
        return response.json()
    except (ValueError, httpx.HTTPError):
        raise AppException("Test gateway unavailable. Check order status before retrying.", 502) from None


def paise(payment):
    return int(Decimal(payment.gross_amount_inr) * 100)


def signed(body, secret, signature):
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), signature.encode())


def capture(db, payment, entity):
    if (
        payment.gateway_mode != "razorpay_test"
        or not payment.gateway_order_id
        or entity.get("order_id") != payment.gateway_order_id
        or entity.get("amount") != paise(payment)
        or entity.get("currency") != "INR"
        or not entity.get("id")
        or entity.get("status") != "captured"
    ):
        raise ConflictError("A matching captured payment has not been confirmed.")
    if payment.status in {"completed", "refunded"}:
        if payment.gateway_payment_id != entity["id"]:
            raise ConflictError("Payment already settled.")
        return payment
    if payment.status != "pending":
        raise ConflictError("Payment is not awaiting capture.")
    payment.gateway_payment_id = entity["id"]
    payment.status = "completed"
    payment.paid_at = datetime.now(timezone.utc)
    booking = db.get(Booking, payment.booking_id)
    booking.status = "paid"
    _record_host_earning_and_notify(db, payment, booking, db.get(ChargingStation, booking.station_id))
    record_audit_log(
        db,
        action="PAYMENT_COMPLETED",
        entity_type="payment",
        entity_id=str(payment.id),
        actor_user_id=payment.user_id,
    )
    db.commit()
    return payment


def verify_razorpay_signature(db, user, payment_id, order_id, rp_payment_id, signature):
    require_test_keys()
    payment = db.query(Payment).filter_by(id=payment_id, user_id=user.id).with_for_update().first()
    if not payment or not payment.gateway_order_id or order_id != payment.gateway_order_id:
        raise NotFoundError("No matching checkout.")
    if not re.fullmatch(r"pay_[A-Za-z0-9]+", rp_payment_id) or not signed(
        (payment.gateway_order_id + "|" + rp_payment_id).encode(), settings.RAZORPAY_KEY_SECRET, signature
    ):
        raise AppException("Payment signature verification failed.")
    remote_payment = remote("GET", "payments/" + rp_payment_id)
    if remote_payment.get("id") != rp_payment_id:
        raise ConflictError("Payment reference mismatch.")
    return capture(db, payment, remote_payment)


def webhook(db, body, signature):
    require_test_keys()
    if not signed(body, settings.RAZORPAY_WEBHOOK_SECRET, signature):
        raise ForbiddenError("Invalid webhook signature.")
    try:
        event = json.loads(body)
        if event["event"] in {"payment.captured", "order.paid"}:
            item = event["payload"]["payment"]["entity"]
            payment = (
                db.query(Payment).filter_by(gateway_order_id=item["order_id"]).with_for_update().first()
            )
            if payment:
                capture(db, payment, item)
        if event["event"] in {"refund.processed", "refund.failed"}:
            item = event["payload"]["refund"]["entity"]
            refund = db.query(Refund).filter_by(refund_reference=item["id"]).with_for_update().first()
            if refund and refund.status == "pending":
                payment = db.query(Payment).filter_by(id=refund.payment_id).with_for_update().one()
                if item["payment_id"] != payment.gateway_payment_id or item["amount"] != paise(payment):
                    raise ConflictError("Refund details do not match.")
                if event["event"] == "refund.processed":
                    finish_refund(db, payment, refund)
                else:
                    refund.status = "rejected"
                    db.commit()
    except (ValueError, KeyError, TypeError):
        raise AppException("Invalid webhook body.") from None


def process_refund(db: Session, admin_user: User, payment_id: int, reason: str) -> Refund:
    payment = db.query(Payment).filter_by(id=payment_id).with_for_update().first()
    if not payment or payment.status != "completed":
        raise ConflictError("Only a completed payment can be refunded.")
    prior = db.query(Refund).filter_by(payment_id=payment.id, status="pending").first()
    if prior:
        return prior
    ref = f"RFD-{uuid.uuid4().hex[:12]}"
    pending = False
    if payment.gateway_mode == "razorpay_test":
        data = remote("POST", f"payments/{payment.gateway_payment_id}/refund", {"amount": paise(payment)})
        if (
            data.get("payment_id") != payment.gateway_payment_id
            or data.get("amount") != paise(payment)
            or not data.get("id")
            or data.get("status") not in {"processed", "pending"}
        ):
            raise ConflictError("Gateway did not confirm the refund request.")
        ref = data["id"]
        pending = data["status"] == "pending"
    refund = Refund(
        refund_reference=ref,
        payment_id=payment.id,
        processed_by_user_id=admin_user.id,
        amount_inr=payment.gross_amount_inr,
        reason=reason,
        status="pending",
    )
    db.add(refund)
    if pending:
        db.commit()
        return refund
    return finish_refund(db, payment, refund)


def finish_refund(db, payment, refund):
    refund.status = "completed"
    refund.processed_at = datetime.now(timezone.utc)
    payment.status = "refunded"
    booking = db.query(Booking).filter(Booking.id == payment.booking_id).first()
    if booking:
        booking.status = "refunded"
    earning = db.query(HostEarning).filter(HostEarning.payment_id == payment.id).first()
    if earning:
        earning.is_reversed = True

    db.add(refund)
    create_notification(
        db,
        user_id=payment.user_id,
        event_type="refund_completed",
        title="Refund Processed",
        message=f"Refund {refund.refund_reference} of INR {refund.amount_inr} has been processed.",
        related_entity_type="payment",
        related_entity_id=payment.id,
    )
    record_audit_log(
        db,
        action="PAYMENT_REFUNDED",
        entity_type="payment",
        entity_id=str(payment.id),
        actor_user_id=refund.processed_by_user_id,
        details={"refund_ref": refund.refund_reference, "reason": refund.reason},
    )
    db.commit()
    db.refresh(refund)
    return refund
