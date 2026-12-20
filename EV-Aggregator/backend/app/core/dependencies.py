from typing import Callable, Optional

import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token
from app.database.connection import get_db
from app.models.auth import User
from app.models.host import Host


def _extract_access_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    cookie_token = request.cookies.get("ev_access_token")
    if cookie_token:
        return cookie_token
    return None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = _extract_access_token(request)
    if not token:
        raise UnauthorizedError("Authentication token missing")

    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Session expired. Please refresh or sign in again.")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid authentication token")

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type")

    user_id = payload.get("uid")
    if not user_id:
        raise UnauthorizedError("Malformed authentication token")

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.profile), joinedload(User.host))
        .filter(User.id == int(user_id), User.is_deleted.is_(False))
        .first()
    )
    if not user:
        raise UnauthorizedError("User account not found")
    if not user.is_active:
        raise ForbiddenError("Account has been deactivated")
    if user.is_suspended:
        raise ForbiddenError("Account is currently suspended by administrator")
    return user


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[User]:
    token = _extract_access_token(request)
    if not token:
        return None
    try:
        return get_current_user(request, db)
    except Exception:
        return None


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency factory enforcing backend Role-Based Access Control."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed_roles:
            raise ForbiddenError(f"Role '{role_name}' is not authorized for this resource")
        return current_user

    return _checker


def get_current_host(
    current_user: User = Depends(require_roles("charging_host")),
    db: Session = Depends(get_db),
) -> Host:
    host = db.query(Host).filter(Host.user_id == current_user.id).first()
    if not host:
        raise ForbiddenError("Charging host profile not found for this account")
    return host
