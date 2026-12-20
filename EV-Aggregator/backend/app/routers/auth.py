from datetime import datetime, timezone

from app.services.mail import send_link
from fastapi import BackgroundTasks, APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.exceptions import UnauthorizedError
from app.core.security import create_csrf_token, hash_password, verify_password
from app.database.connection import get_db
from app.models.auth import RefreshToken, User
from app.schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    DemoLoginRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterHostRequest,
    RegisterUserRequest,
    ResetPasswordRequest,
    UserProfileUpdateRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.schemas.common import ApiResponse
from app.services.audit_service import record_audit_log
from app.services.auth_service import (
    authenticate_demo_user,
    authenticate_user,
    create_password_reset,
    register_charging_host,
    register_ev_user,
    reset_password_with_token,
    revoke_refresh_token,
    rotate_refresh_token,
    serialize_user,
    update_user_profile,
    verify_email_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str, csrf_token: str) -> None:
    response.set_cookie(
        key="ev_access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="ev_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key="ev_csrf_token",
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("ev_access_token", path="/")
    response.delete_cookie("ev_refresh_token", path="/api/v1/auth")
    response.delete_cookie("ev_csrf_token", path="/")


@router.post(
    "/register", response_model=ApiResponse[AuthSessionResponse], status_code=status.HTTP_201_CREATED
)
def register_user(
    payload: RegisterUserRequest,
    request: Request,
    response: Response,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    user, verify_tok = register_ev_user(db, payload, ip)
    tasks.add_task(send_link, user.email, verify_tok, "verify")
    user, access_tok, refresh_tok = authenticate_user(
        db, user.email, payload.password, ip, request.headers.get("user-agent")
    )
    csrf_tok = create_csrf_token()
    _set_auth_cookies(response, access_tok, refresh_tok, csrf_tok)
    return ApiResponse(
        message="EV User registered successfully",
        data=AuthSessionResponse(
            user=serialize_user(user),
            access_token=access_tok,
            csrf_token=csrf_tok,
            email_verification_token_demo=verify_tok if settings.demo_mode else None,
        ),
    )


@router.post(
    "/register-host", response_model=ApiResponse[AuthSessionResponse], status_code=status.HTTP_201_CREATED
)
def register_host(
    payload: RegisterHostRequest,
    request: Request,
    response: Response,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    user, verify_tok = register_charging_host(db, payload, ip)
    tasks.add_task(send_link, user.email, verify_tok, "verify")
    user, access_tok, refresh_tok = authenticate_user(
        db, user.email, payload.password, ip, request.headers.get("user-agent")
    )
    csrf_tok = create_csrf_token()
    _set_auth_cookies(response, access_tok, refresh_tok, csrf_tok)
    return ApiResponse(
        message="Charging Host registered successfully. Complete host verification to accept bookings.",
        data=AuthSessionResponse(
            user=serialize_user(user),
            access_token=access_tok,
            csrf_token=csrf_tok,
            email_verification_token_demo=verify_tok if settings.demo_mode else None,
        ),
    )


@router.post("/login", response_model=ApiResponse[AuthSessionResponse])
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    user, access_tok, refresh_tok = authenticate_user(
        db, payload.email, payload.password, ip, request.headers.get("user-agent")
    )
    csrf_tok = create_csrf_token()
    _set_auth_cookies(response, access_tok, refresh_tok, csrf_tok)
    return ApiResponse(
        message="Signed in successfully",
        data=AuthSessionResponse(
            user=serialize_user(user),
            access_token=access_tok,
            csrf_token=csrf_tok,
        ),
    )


@router.post("/demo-login", response_model=ApiResponse[AuthSessionResponse])
def demo_login(
    payload: DemoLoginRequest, request: Request, response: Response, db: Session = Depends(get_db)
):
    ip = request.client.host if request.client else None
    user, access_tok, refresh_tok = authenticate_demo_user(
        db, payload.role, ip, request.headers.get("user-agent")
    )
    csrf_tok = create_csrf_token()
    _set_auth_cookies(response, access_tok, refresh_tok, csrf_tok)
    return ApiResponse(
        message=f"Signed in as Demo {payload.role.replace('_', ' ').title()}",
        data=AuthSessionResponse(
            user=serialize_user(user),
            access_token=access_tok,
            csrf_token=csrf_tok,
        ),
    )


@router.post("/refresh", response_model=ApiResponse[AuthSessionResponse])
def refresh_session(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_refresh = request.cookies.get("ev_refresh_token")
    if not raw_refresh:
        raise UnauthorizedError("Refresh token cookie missing")
    ip = request.client.host if request.client else None
    user, access_tok, new_refresh_tok = rotate_refresh_token(
        db, raw_refresh, ip, request.headers.get("user-agent")
    )
    csrf_tok = create_csrf_token()
    _set_auth_cookies(response, access_tok, new_refresh_tok, csrf_tok)
    return ApiResponse(
        message="Session refreshed",
        data=AuthSessionResponse(
            user=serialize_user(user),
            access_token=access_tok,
            csrf_token=csrf_tok,
        ),
    )


@router.post("/logout", response_model=ApiResponse[dict])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_refresh = request.cookies.get("ev_refresh_token")
    revoke_refresh_token(db, raw_refresh)
    _clear_auth_cookies(response)
    return ApiResponse(message="Logged out successfully", data={"logged_out": True})


@router.get("/me", response_model=ApiResponse[UserResponse])
def get_me(current_user: User = Depends(get_current_user)):
    return ApiResponse(data=serialize_user(current_user))


@router.patch("/me", response_model=ApiResponse[UserResponse])
def patch_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = update_user_profile(db, current_user, payload)
    return ApiResponse(message="Profile updated", data=serialize_user(updated))


@router.post("/change-password", response_model=ApiResponse[dict])
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise UnauthorizedError("Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id, RefreshToken.is_revoked.is_(False)
    ).update({"is_revoked": True, "revoked_at": datetime.now(timezone.utc)})
    record_audit_log(
        db,
        action="PASSWORD_CHANGED",
        entity_type="user",
        entity_id=str(current_user.id),
        actor_user_id=current_user.id,
    )
    db.commit()
    return ApiResponse(message="Password updated successfully", data={"changed": True})


@router.post("/verify-email", response_model=ApiResponse[dict])
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    verify_email_token(db, payload.token)
    return ApiResponse(message="Email verified successfully", data={"verified": True})


@router.post("/forgot-password", response_model=ApiResponse[dict])
def forgot_password(
    payload: ForgotPasswordRequest, tasks: BackgroundTasks, db: Session = Depends(get_db)
):
    demo_token = create_password_reset(db, payload.email)
    if demo_token:
        tasks.add_task(send_link, str(payload.email), demo_token, "reset")
    return ApiResponse(
        message="If an account with that email exists, password reset instructions have been generated.",
        data={
            "requested": True,
            "reset_token_demo": demo_token if settings.demo_mode else None,
        },
    )


@router.post("/reset-password", response_model=ApiResponse[dict])
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    reset_password_with_token(db, payload.token, payload.new_password)
    return ApiResponse(message="Password reset successfully. Please sign in.", data={"reset": True})


@router.post("/deactivate", response_model=ApiResponse[dict])
def deactivate_account(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.is_active = False
    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id, RefreshToken.is_revoked.is_(False)
    ).update({"is_revoked": True, "revoked_at": datetime.now(timezone.utc)})
    record_audit_log(
        db,
        action="ACCOUNT_DEACTIVATED",
        entity_type="user",
        entity_id=str(current_user.id),
        actor_user_id=current_user.id,
    )
    db.commit()
    _clear_auth_cookies(response)
    return ApiResponse(message="Account deactivated", data={"deactivated": True})
