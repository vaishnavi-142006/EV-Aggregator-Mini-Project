import json
import secrets
from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
_EPHEMERAL_JWT_SECRET = secrets.token_hex(32)
_EPHEMERAL_CSRF_SECRET = secrets.token_hex(32)


def _normalize_supabase_pg8000_url(raw_url: str) -> tuple[str, bool]:
    """Convert standard Supabase postgres/postgresql URLs into SQLAlchemy pg8000 URL + SSL flag."""
    parsed = urlparse(raw_url.strip())
    scheme = parsed.scheme.lower()
    if scheme in {"postgres", "postgresql", "postgresql+psycopg", "postgresql+psycopg2"}:
        scheme = "postgresql+pg8000"

    qs = parse_qs(parsed.query)
    needs_ssl = (
        "supabase.co" in (parsed.hostname or "")
        or "supabase.com" in (parsed.hostname or "")
        or qs.get("sslmode", [""])[0] in {"require", "verify-ca", "verify-full"}
    )
    # Remove libpq-specific query params unsupported by pg8000 DBAPI
    for unsupported in (
        "sslmode",
        "sslaccept",
        "sslcert",
        "schema",
        "pgbouncer",
        "connection_limit",
        "pool_timeout",
    ):
        qs.pop(unsupported, None)
    clean_query = urlencode(qs, doseq=True)
    normalized = urlunparse(
        (scheme, parsed.netloc, parsed.path, parsed.params, clean_query, parsed.fragment)
    )
    return normalized, needs_ssl


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=[str(BASE_DIR / ".env"), str(BASE_DIR.parent / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
        case_sensitive=False,
    )

    APP_NAME: str = "EV Aggregator"
    APP_VERSION: str = "2.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Supabase PostgreSQL + Prisma (Direct Connection URI)
    DIRECT_URL: str = "postgresql://postgres:CHANGE_ME@db.YOUR_PROJECT_REF.supabase.co:5432/postgres"
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 1800
    DB_SSL_VERIFY: bool = True
    DB_SSL_CA_FILE: Optional[str] = None

    # Security & Cookies
    EV_BROWSER_TEST: bool = False
    ENABLE_DEMO_LOGIN: bool = False
    PENDING_MINUTES: int = 30
    GEOAPIFY_API_KEY: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_IMPLICIT_TLS: bool = False

    @property
    def demo_mode(self) -> bool:
        return (
            self.ENABLE_DEMO_LOGIN
            and self.APP_ENV in {"development", "test"}
            and (self.DIRECT_URL.startswith("sqlite:") or self.APP_ENV == "test")
        )

    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    CSRF_SECRET_KEY: str = ""
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # Login rate limiting
    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 5
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300

    # Economics & Carbon Assumptions
    PLATFORM_COMMISSION_RATE: float = 0.10
    DEFAULT_CHARGING_EFFICIENCY: float = 0.90
    GRID_CO2_KG_PER_KWH: float = 0.72
    PETROL_CO2_KG_PER_KM: float = 0.14
    SOLAR_CO2_KG_PER_KWH: float = 0.05

    # Optional LLM Configuration
    LLM_PROVIDER: str = "none"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: str = ""

    # RAG & Vector Storage
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "chroma_data")
    KNOWLEDGE_BASE_DIR: str = str(BASE_DIR / "knowledge_base")
    RAG_EMBEDDINGS: str = "offline"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # Optional Razorpay Test Mode
    RAZORPAY_TEST_MODE: bool = False
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""

    # Uploads & ML Artifacts
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    MAX_UPLOAD_MB: int = 5
    ML_ARTIFACTS_DIR: str = str(BASE_DIR / "ml_artifacts")

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                return json.loads(v)
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @property
    def effective_database_url(self) -> str:
        """Return SQLAlchemy-compatible Supabase PostgreSQL URL (pg8000) or test DB URL."""
        raw = self.DIRECT_URL
        if raw.startswith("sqlite"):
            return raw
        normalized, _ = _normalize_supabase_pg8000_url(raw)
        return normalized

    @property
    def database_requires_ssl(self) -> bool:
        raw = self.DIRECT_URL
        if raw.startswith("sqlite"):
            return False
        _, needs_ssl = _normalize_supabase_pg8000_url(raw)
        return needs_ssl

    @property
    def effective_jwt_secret(self) -> str:
        if self.JWT_SECRET_KEY and not self.JWT_SECRET_KEY.startswith("CHANGE_ME"):
            return self.JWT_SECRET_KEY
        if self.APP_ENV == "production":
            raise RuntimeError("JWT_SECRET_KEY must be set in production")
        return _EPHEMERAL_JWT_SECRET

    @property
    def effective_csrf_secret(self) -> str:
        if self.CSRF_SECRET_KEY and not self.CSRF_SECRET_KEY.startswith("CHANGE_ME"):
            return self.CSRF_SECRET_KEY
        if self.APP_ENV == "production":
            raise RuntimeError("CSRF_SECRET_KEY must be set in production")
        return _EPHEMERAL_CSRF_SECRET


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
