from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.auth import User
from app.models.community import SupportTicket
from app.schemas.common import ApiResponse
from app.schemas.community import SupportTicketCreateRequest, SupportTicketResponse

router = APIRouter(prefix="/support", tags=["Help & Support"])


@router.get("/tickets", response_model=ApiResponse[List[SupportTicketResponse]])
def my_tickets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(SupportTicket)
        .filter(SupportTicket.user_id == current_user.id)
        .order_by(SupportTicket.created_at.desc())
        .all()
    )
    return ApiResponse(
        data=[
            SupportTicketResponse(
                id=t.id,
                user_id=t.user_id,
                user_email=current_user.email,
                subject=t.subject,
                category=t.category,
                description=t.description,
                status=t.status,
                admin_response=t.admin_response,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in items
        ]
    )


@router.post("/tickets", response_model=ApiResponse[SupportTicketResponse], status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: SupportTicketCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = SupportTicket(
        user_id=current_user.id,
        subject=payload.subject,
        category=payload.category,
        description=payload.description,
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ApiResponse(
        message="Support ticket submitted",
        data=SupportTicketResponse(
            id=ticket.id,
            user_id=ticket.user_id,
            user_email=current_user.email,
            subject=ticket.subject,
            category=ticket.category,
            description=ticket.description,
            status=ticket.status,
            admin_response=ticket.admin_response,
            created_at=ticket.created_at,
            updated_at=ticket.updated_at,
        ),
    )
