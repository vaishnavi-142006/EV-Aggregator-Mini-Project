from typing import List

from fastapi import Request, Header, APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_host, get_current_user, require_roles
from app.core.exceptions import ForbiddenError, NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.finance import Payment
from app.models.host import Host
from app.schemas.common import ApiResponse
from app.schemas.payment import (
    PaymentCreateRequest,
    PaymentResponse,
    RazorpayVerifyRequest,
)
from app.services.payment_service import (
    process_payment,
    webhook,
    serialize_payment,
    verify_razorpay_signature,
)
from app.utils.pdf_generator import generate_payment_receipt_pdf

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", response_model=ApiResponse[PaymentResponse], status_code=status.HTTP_201_CREATED)
def create_or_retry_payment(
    payload: PaymentCreateRequest,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    payment = process_payment(db, current_user, payload)
    msg = "Payment status: " + payment.status
    return ApiResponse(message=msg, data=serialize_payment(db, payment))


@router.post("/razorpay/verify", response_model=ApiResponse[PaymentResponse])
def verify_razorpay_payment(
    payload: RazorpayVerifyRequest,
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    p = verify_razorpay_signature(
        db,
        current_user,
        payload.payment_id,
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
    )
    return ApiResponse(message="Razorpay test payment verified", data=serialize_payment(db, p))


@router.get("/mine", response_model=ApiResponse[List[PaymentResponse]])
def my_payments(
    current_user: User = Depends(require_roles("ev_user")),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Payment)
        .filter(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .all()
    )
    return ApiResponse(data=[serialize_payment(db, p) for p in items])


@router.get("/host", response_model=ApiResponse[List[PaymentResponse]])
def host_payments(
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    items = db.query(Payment).filter(Payment.host_id == host.id).order_by(Payment.created_at.desc()).all()
    return ApiResponse(data=[serialize_payment(db, p) for p in items])


@router.get("/{payment_id}/receipt.pdf")
def download_receipt_pdf(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise NotFoundError("Payment not found")
    role_name = current_user.role.name if current_user.role else ""
    host = db.query(Host).filter(Host.id == payment.host_id).first()
    if (
        role_name != "admin"
        and payment.user_id != current_user.id
        and (not host or host.user_id != current_user.id)
    ):
        raise ForbiddenError("Not authorized to download this receipt")

    if payment.status not in {"completed", "refunded"}:
        raise ForbiddenError("A receipt requires a confirmed payment.")
    dto = serialize_payment(db, payment)
    pdf_bytes = generate_payment_receipt_pdf(dto.model_dump(mode="json"))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{dto.invoice_number}.pdf"'},
    )


@router.post("/razorpay/webhook")
async def razorpay_webhook(
    request: Request, x_razorpay_signature: str = Header(default=""), db: Session = Depends(get_db)
):
    from starlette.concurrency import run_in_threadpool

    await run_in_threadpool(webhook, db, await request.body(), x_razorpay_signature)
    return {"received": True}
