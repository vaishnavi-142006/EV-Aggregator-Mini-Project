import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import (
    AppException,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.middleware.security import login_rate_limiter
from app.models.auth import PasswordResetToken, RefreshToken, Role, User, UserProfile
from app.models.community import NotificationPreference
from app.models.host import Host
from app.schemas.auth import (
    RegisterHostRequest,
    RegisterUserRequest,
    UserProfileUpdateRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log


def ensure_default_roles(db: Session) -> dict[str, Role]:
    """Ensure the three canonical roles exist in the roles table."""
    definitions = {
        "ev_user": "Electric Vehicle Owner / Driver",
        "charging_host": "Peer-to-Peer or Commercial Charging Host",
        "admin": "Platform Administrator",
    }
    roles: dict[str, Role] = {}
    for name, desc in definitions.items():
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(name=name, description=desc)
            db.add(role)
            db.flush()
        roles[name] = role
    return roles


def serialize_user(user: User) -> UserResponse:
    profile = user.profile
    host = user.host
    return UserResponse(
        id=user.id,
        public_id=user.public_id,
        email=user.email,
        role=user.role.name if user.role else "ev_user",
        is_active=user.is_active,
        is_suspended=user.is_suspended,
        is_email_verified=user.is_email_verified,
        full_name=profile.full_name if profile else user.email.split("@")[0],
        phone=profile.phone if profile else None,
        city=profile.city if profile else None,
        state=profile.state if profile else None,
        address=profile.address if profile else None,
        preferred_language=profile.preferred_language if profile else "en",
        prefer_solar=profile.prefer_solar if profile else False,
        theme_preference=profile.theme_preference if profile else "dark",
        host_id=host.id if host else None,
        host_verification_status=host.verification_status if host else None,
        created_at=user.created_at,
    )


def register_ev_user(
    db: Session,
    payload: RegisterUserRequest,
    ip_address: Optional[str] = None,
) -> tuple[User, str]:
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise ConflictError("An account with this email already exists")

    roles = ensure_default_roles(db)
    raw_verify_token = generate_secure_token(24)

    user = User(
        public_id=str(uuid.uuid4()),
        email=email,
        password_hash=hash_password(payload.password),
        role_id=roles["ev_user"].id,
        is_active=True,
        is_suspended=False,
        is_email_verified=False,
        email_verification_token=hash_token(raw_verify_token),
    )
    db.add(user)
    db.flush()

    db.add(
        UserProfile(
            user_id=user.id,
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            city=payload.city,
            state=payload.state,
        )
    )
    db.add(NotificationPreference(user_id=user.id))
    record_audit_log(
        db,
        action="USER_REGISTERED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        ip_address=ip_address,
        details={"role": "ev_user"},
    )
    db.commit()
    db.refresh(user)
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.id == user.id)
        .first()
    )
    return user, raw_verify_token


def register_charging_host(
    db: Session,
    payload: RegisterHostRequest,
    ip_address: Optional[str] = None,
) -> tuple[User, str]:
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise ConflictError("An account with this email already exists")

    roles = ensure_default_roles(db)
    raw_verify_token = generate_secure_token(24)

    user = User(
        public_id=str(uuid.uuid4()),
        email=email,
        password_hash=hash_password(payload.password),
        role_id=roles["charging_host"].id,
        is_active=True,
        is_suspended=False,
        is_email_verified=False,
        email_verification_token=hash_token(raw_verify_token),
    )
    db.add(user)
    db.flush()

    db.add(
        UserProfile(
            user_id=user.id,
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            city=payload.city,
            state=payload.state,
        )
    )
    db.add(
        Host(
            user_id=user.id,
            business_name=payload.business_name,
            host_type=payload.host_type,
            contact_phone=payload.phone,
            city=payload.city,
            state=payload.state or "Karnataka",
            verification_status="not_submitted",
            is_verified_badge=False,
        )
    )
    db.add(NotificationPreference(user_id=user.id))
    record_audit_log(
        db,
        action="HOST_REGISTERED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        ip_address=ip_address,
        details={"role": "charging_host", "host_type": payload.host_type},
    )
    db.commit()
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.id == user.id)
        .first()
    )
    return user, raw_verify_token


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> tuple[User, str, str]:
    normalized_email = email.lower().strip()
    rate_key = f"{ip_address or 'local'}:{normalized_email}"
    allowed, retry_after = login_rate_limiter.check_and_record(rate_key)
    if not allowed:
        raise RateLimitError(
            f"Too many failed login attempts. Try again in {retry_after} seconds.",
            details={"retry_after_seconds": retry_after},
        )

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.email == normalized_email, User.is_deleted.is_(False))
        .first()
    )
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")

    if not user.is_active:
        raise ForbiddenError("Account has been deactivated")
    if user.is_suspended:
        raise ForbiddenError("Account is currently suspended by administrator")

    login_rate_limiter.reset(rate_key)
    user.last_login_at = datetime.now(timezone.utc)

    role_name = user.role.name if user.role else "ev_user"
    access_token = create_access_token(user.public_id, role_name, user.id)
    refresh_token, jti, fam, expires_at = create_refresh_token(user.public_id, role_name, user.id)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_jti=jti,
            token_hash=hash_token(refresh_token),
            family_id=fam,
            expires_at=expires_at,
            user_agent=(user_agent or "")[:250],
            ip_address=ip_address,
        )
    )
    record_audit_log(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return user, access_token, refresh_token


DEMO_EMAIL_BY_ROLE = {
    "ev_user": "user.demo@evaggregator.in",
    "charging_host": "host.demo@evaggregator.in",
    "admin": "admin.demo@evaggregator.in",
}


def authenticate_demo_user(
    db: Session,
    role: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> tuple[User, str, str]:
    """Authenticate a seeded demonstration account when demo login is enabled in non-production."""
    if not settings.demo_mode:
        raise ForbiddenError("Demo login is disabled in this environment")

    email = DEMO_EMAIL_BY_ROLE.get(role)
    if not email:
        raise AppException("Unsupported demo role")

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.email == email, User.is_deleted.is_(False))
        .first()
    )
    if not user:
        raise NotFoundError(f"Demo account '{email}' not found. Run seed_demo_data.py first.")
    if not user.is_active:
        raise ForbiddenError("Demo account is deactivated")
    if user.is_suspended:
        raise ForbiddenError("Demo account is suspended")

    user.last_login_at = datetime.now(timezone.utc)
    role_name = user.role.name if user.role else role
    access_token = create_access_token(user.public_id, role_name, user.id)
    refresh_token, jti, fam, expires_at = create_refresh_token(user.public_id, role_name, user.id)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_jti=jti,
            token_hash=hash_token(refresh_token),
            family_id=fam,
            expires_at=expires_at,
            user_agent=(user_agent or "")[:250],
            ip_address=ip_address,
        )
    )
    record_audit_log(
        db,
        action="USER_DEMO_LOGIN",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        ip_address=ip_address,
        details={"role": role_name},
    )
    db.commit()
    return user, access_token, refresh_token


def rotate_refresh_token(
    db: Session,
    raw_refresh_token: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> tuple[User, str, str]:
    try:
        payload = decode_token(raw_refresh_token)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Refresh token expired. Please sign in again.")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid refresh token")

    if payload.get("type") != "refresh":
        raise UnauthorizedError("Invalid token type")

    jti = payload.get("jti")
    fam = payload.get("fam")
    stored = db.query(RefreshToken).filter(RefreshToken.token_jti == jti).with_for_update().first()
    if not stored:
        raise UnauthorizedError("Session not found")

    # Token reuse detection: revoke entire token family if already revoked
    if stored.is_revoked:
        db.query(RefreshToken).filter(RefreshToken.family_id == fam).update(
            {"is_revoked": True, "revoked_at": datetime.now(timezone.utc)}
        )
        db.commit()
        raise UnauthorizedError("Refresh token reuse detected. All sessions revoked.")

    exp = stored.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        stored.is_revoked = True
        stored.revoked_at = datetime.now(timezone.utc)
        db.commit()
        raise UnauthorizedError("Refresh token expired")

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.id == stored.user_id, User.is_deleted.is_(False))
        .first()
    )
    if not user or not user.is_active or user.is_suspended:
        raise ForbiddenError("Account unavailable")

    role_name = user.role.name if user.role else "ev_user"
    new_access = create_access_token(user.public_id, role_name, user.id)
    new_refresh, new_jti, _, new_exp = create_refresh_token(
        user.public_id, role_name, user.id, family_id=stored.family_id
    )

    stored.is_revoked = True
    stored.revoked_at = datetime.now(timezone.utc)
    stored.replaced_by_jti = new_jti

    db.add(
        RefreshToken(
            user_id=user.id,
            token_jti=new_jti,
            token_hash=hash_token(new_refresh),
            family_id=stored.family_id,
            expires_at=new_exp,
            user_agent=(user_agent or "")[:250],
            ip_address=ip_address,
        )
    )
    db.commit()
    return user, new_access, new_refresh


def revoke_refresh_token(db: Session, raw_refresh_token: Optional[str]) -> None:
    if not raw_refresh_token:
        return
    try:
        payload = decode_token(raw_refresh_token)
        jti = payload.get("jti")
        if jti:
            stored = (
                db.query(RefreshToken).filter(RefreshToken.token_jti == jti).with_for_update().first()
            )
            if stored and not stored.is_revoked:
                stored.is_revoked = True
                stored.revoked_at = datetime.now(timezone.utc)
                db.commit()
    except Exception:
        pass


def verify_email_token(db: Session, raw_token: str) -> User:
    token_digest = hash_token(raw_token)
    user = db.query(User).filter(User.email_verification_token == token_digest).first()
    if not user:
        raise AppException("Invalid or expired email verification token", status_code=400)
    user.is_email_verified = True
    user.email_verification_token = None
    record_audit_log(
        db, action="EMAIL_VERIFIED", entity_type="user", entity_id=str(user.id), actor_user_id=user.id
    )
    db.commit()
    return user


def create_password_reset(db: Session, email: str) -> Optional[str]:
    user = db.query(User).filter(User.email == email.lower().strip(), User.is_deleted.is_(False)).first()
    if not user:
        return None
    raw_token = generate_secure_token(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
    )
    record_audit_log(
        db,
        action="PASSWORD_RESET_REQUESTED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    db.commit()
    return raw_token


def reset_password_with_token(db: Session, raw_token: str, new_password: str) -> None:
    digest = hash_token(raw_token)
    rec = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == digest)
        .with_for_update()
        .first()
    )
    if not rec or rec.used_at is not None:
        raise AppException("Invalid or already used password reset token", status_code=400)
    exp = rec.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise AppException("Password reset token has expired", status_code=400)

    user = db.query(User).filter(User.id == rec.user_id).first()
    if not user:
        raise NotFoundError("User not found")

    user.password_hash = hash_password(new_password)
    db.query(PasswordResetToken).filter_by(user_id=user.id, used_at=None).update(
        {"used_at": datetime.now(timezone.utc)}
    )
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.is_revoked.is_(False)
    ).update({"is_revoked": True, "revoked_at": datetime.now(timezone.utc)})
    record_audit_log(
        db,
        action="PASSWORD_RESET_COMPLETED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    db.commit()


def update_user_profile(db: Session, user: User, payload: UserProfileUpdateRequest) -> User:
    profile = user.profile
    if not profile:
        profile = UserProfile(user_id=user.id, full_name=payload.full_name or user.email.split("@")[0])
        db.add(profile)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, val)
    db.commit()
    db.refresh(user)
    return (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.id == user.id)
        .first()
    )
