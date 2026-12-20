from datetime import datetime
from typing import Dict, Optional

from pydantic import BaseModel, Field


class ReviewCreateRequest(BaseModel):
    booking_id: int
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=1500)


class ReviewReportRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=255)


class ReviewResponse(BaseModel):
    id: int
    booking_id: int
    booking_reference: str
    station_id: int
    station_name: str
    reviewer_user_id: int
    reviewer_name: str
    target_user_id: int
    target_name: str
    review_direction: str
    rating: int
    comment: Optional[str]
    is_verified_booking: bool
    is_reported: bool
    report_reason: Optional[str]
    is_hidden: bool
    created_at: datetime


class StationRatingSummary(BaseModel):
    station_id: int
    average_rating: float
    total_reviews: int
    distribution: Dict[str, int]


class NotificationResponse(BaseModel):
    id: int
    event_type: str
    title: str
    message: str
    related_entity_type: Optional[str]
    related_entity_id: Optional[int]
    is_read: bool
    created_at: datetime


class NotificationPreferencesRequest(BaseModel):
    sound_enabled: Optional[bool] = None
    booking_alerts: Optional[bool] = None
    session_alerts: Optional[bool] = None
    payment_alerts: Optional[bool] = None
    pricing_alerts: Optional[bool] = None
    low_battery_alerts: Optional[bool] = None


class NotificationPreferencesResponse(BaseModel):
    sound_enabled: bool
    booking_alerts: bool
    session_alerts: bool
    payment_alerts: bool
    pricing_alerts: bool
    low_battery_alerts: bool


class SupportTicketCreateRequest(BaseModel):
    subject: str = Field(min_length=4, max_length=180)
    category: str = Field(pattern="^(booking|payment|technical|safety|other)$")
    description: str = Field(min_length=10, max_length=3000)


class SupportTicketResponse(BaseModel):
    id: int
    user_id: int
    user_email: Optional[str] = None
    subject: str
    category: str
    description: str
    status: str
    admin_response: Optional[str]
    created_at: datetime
    updated_at: datetime
