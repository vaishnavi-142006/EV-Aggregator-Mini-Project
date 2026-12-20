import ssl
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _build_pg_ssl_context() -> ssl.SSLContext:
    from pathlib import Path
    from app.core.config import BASE_DIR

    if settings.DB_SSL_CA_FILE:
        ca = Path(settings.DB_SSL_CA_FILE)
        if not ca.is_absolute():
            ca = BASE_DIR.parent / ca
        if not ca.exists():
            raise RuntimeError(
                "Set DB_SSL_CA_FILE to the downloaded Supabase CA file in your project root."
            )
        return ssl.create_default_context(cafile=str(ca))
    return ssl.create_default_context()


def build_engine(database_url: str | None = None):
    """Create SQLAlchemy engine configured for Supabase PostgreSQL pooling (or isolated test DB)."""
    url = database_url or settings.effective_database_url
    kwargs: dict = {"pool_pre_ping": True, "hide_parameters": True, "future": True}
    if url.startswith("postgresql"):
        kwargs.update(
            {
                "pool_size": settings.DB_POOL_SIZE,
                "max_overflow": settings.DB_MAX_OVERFLOW,
                "pool_recycle": settings.DB_POOL_RECYCLE,
            }
        )
        if (settings.database_requires_ssl or settings.APP_ENV == "production") and database_url is None:
            kwargs["connect_args"] = {"ssl_context": _build_pg_ssl_context(), "timeout": 15}
    elif url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


if settings.APP_ENV == "production":
    if (
        settings.DEBUG
        or not settings.COOKIE_SECURE
        or settings.DIRECT_URL.startswith("sqlite")
        or settings.ENABLE_DEMO_LOGIN
    ):
        raise RuntimeError("Production requires secure cookies, PostgreSQL, no debug or demo access.")
    if min(len(settings.effective_jwt_secret), len(settings.effective_csrf_secret)) < 32:
        raise RuntimeError("Production requires strong application secrets.")
engine = build_engine()
SessionLocal = sessionmaker(
    autocommit=False, autoflush=False, expire_on_commit=False, bind=engine, class_=Session
)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connectivity(db: Session | None = None) -> tuple[bool, str]:
    """Verify active database connectivity with SELECT 1."""
    owns_session = db is None
    session = db or SessionLocal()
    try:
        session.execute(text("SELECT 1"))
        return True, "connected"
    except Exception as exc:
        return False, type(exc).__name__
    finally:
        if owns_session:
            session.close()
