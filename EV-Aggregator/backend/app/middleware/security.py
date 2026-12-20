import time
import uuid
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.security import verify_csrf_token


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter for auth endpoints."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check_and_record(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_attempts:
                retry_after = int(max(1, self.window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


login_rate_limiter = InMemoryRateLimiter(
    max_attempts=settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
    window_seconds=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
)


class SecurityAndLoggingMiddleware(BaseHTTPMiddleware):
    """Adds request ID, security headers, and CSRF check for cookie-authenticated mutations."""

    CSRF_EXEMPT_PATHS = {
        "/api/v1/auth/login",
        "/api/v1/auth/demo-login",
        "/api/v1/auth/register",
        "/api/v1/auth/register-host",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/auth/verify-email",
        "/api/v1/auth/refresh",
        "/api/v1/payments/razorpay/webhook",
    }

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        if (
            request.url.path.endswith(
                (
                    "/forgot-password",
                    "/reset-password",
                    "/register-host",
                    "/register",
                    "/verify-email",
                    "/demo-login",
                )
            )
            and request.method == "POST"
        ):
            key = request.url.path + ":" + (request.client.host if request.client else "unknown")
            if not login_rate_limiter.check_and_record(key)[0]:
                return JSONResponse(
                    {"error": {"message": "Please wait before trying again."}}, status_code=429
                )
        # Enforce double-submit CSRF protection ONLY when cookie auth is used without Bearer token
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            has_cookie_auth = bool(request.cookies.get("ev_access_token"))
            has_bearer = bool(request.headers.get("Authorization", "").lower().startswith("bearer "))
            if has_cookie_auth and not has_bearer and request.url.path not in self.CSRF_EXEMPT_PATHS:
                cookie_csrf = request.cookies.get("ev_csrf_token", "")
                header_csrf = request.headers.get("X-CSRF-Token", "")
                if (
                    not cookie_csrf
                    or not header_csrf
                    or cookie_csrf != header_csrf
                    or not verify_csrf_token(header_csrf)
                ):
                    return JSONResponse(
                        status_code=403,
                        content={
                            "success": False,
                            "error": {
                                "code": "CSRF_VALIDATION_FAILED",
                                "message": "CSRF token missing or invalid.",
                                "details": {},
                            },
                        },
                    )

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
