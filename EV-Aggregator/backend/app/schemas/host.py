from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field, StrictBool


class HostProfileResponse(BaseModel):
    id: int
    user_id: int
    business_name: Optional[str]
    host_type: str
    contact_phone: str
    city: str
    state: str
    verification_status: str
    is_verified_badge: bool
    average_rating: Decimal
    total_reviews: int
    created_at: datetime


class HostProfileUpdateRequest(BaseModel):
    business_name: Optional[str] = Field(default=None, max_length=150)
    host_type: Optional[str] = Field(default=None, pattern="^(home|shop|commercial|public)$")
    contact_phone: Optional[str] = Field(default=None, min_length=8, max_length=20)
    city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)


class VerificationDocumentResponse(BaseModel):
    id: int
    document_type: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    is_demo_synthetic: bool
    created_at: datetime


class HostVerificationCreateRequest(BaseModel):
    applicant_name: str = Field(min_length=2, max_length=120)
    contact_phone: str = Field(min_length=8, max_length=20)
    property_type: str = Field(min_length=2, max_length=50)
    facility_description: str = Field(min_length=10, max_length=2000)
    parking_details: str = Field(min_length=3, max_length=255)
    ownership_declaration: str = Field(min_length=5, max_length=255)
    safety_dedicated_circuit_ok: StrictBool
    safety_earth_leakage_ok: StrictBool
    safety_weather_cable_ok: StrictBool
    safety_earthing_ok: bool
    safety_mcb_ok: bool
    safety_weatherproof_ok: bool
    safety_fire_extinguisher_ok: bool = False
    consent_accepted: bool
    is_demo_verification: bool = True


class HostVerificationResponse(BaseModel):
    id: int
    host_id: int
    applicant_name: str
    contact_phone: str
    property_type: str
    facility_description: str
    parking_details: str
    ownership_declaration: str
    safety_earthing_ok: bool
    safety_mcb_ok: bool
    safety_weatherproof_ok: bool
    safety_fire_extinguisher_ok: bool
    consent_accepted: bool
    is_demo_verification: bool
    status: str
    admin_remarks: Optional[str]
    reviewed_at: Optional[datetime]
    created_at: datetime
    documents: List[VerificationDocumentResponse] = []
