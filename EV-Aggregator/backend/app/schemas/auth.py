from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.utils.validators import validate_password_strength


class RegisterUserRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=20)
    city: Optional[str] = Field(default="Davanagere", max_length=100)
    state: Optional[str] = Field(default="Karnataka", max_length=100)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def validate_passwords(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        ok, msg = validate_password_strength(self.password)
        if not ok:
            raise ValueError(msg)
        return self


class RegisterHostRequest(RegisterUserRequest):
    business_name: Optional[str] = Field(default=None, max_length=150)
    host_type: str = Field(default="home", pattern="^(home|shop|commercial|public)$")
    phone: str = Field(min_length=8, max_length=20)
    city: str = Field(min_length=2, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class DemoLoginRequest(BaseModel):
    role: str = Field(pattern="^(ev_user|charging_host|admin)$")


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def validate_passwords(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        ok, msg = validate_password_strength(self.new_password)
        if not ok:
            raise ValueError(msg)
        return self


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def validate_passwords(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        ok, msg = validate_password_strength(self.new_password)
        if not ok:
            raise ValueError(msg)
        return self


class UserProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    address: Optional[str] = Field(default=None, max_length=500)
    preferred_language: Optional[str] = Field(default=None, pattern="^(en|kn|hi)$")
    prefer_solar: Optional[bool] = None
    theme_preference: Optional[str] = Field(default=None, pattern="^(dark|light)$")


class UserResponse(BaseModel):
    id: int
    public_id: str
    email: str
    role: str
    is_active: bool
    is_suspended: bool
    is_email_verified: bool
    full_name: str
    phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[str] = None
    preferred_language: str = "en"
    prefer_solar: bool = False
    theme_preference: str = "dark"
    host_id: Optional[int] = None
    host_verification_status: Optional[str] = None
    created_at: datetime


class AuthSessionResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str = "bearer"
    csrf_token: str
    email_verification_token_demo: Optional[str] = None
