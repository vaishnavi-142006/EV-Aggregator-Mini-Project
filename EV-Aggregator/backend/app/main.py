from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import configure_logging
from app.database.connection import check_database_connectivity, get_db
from app.middleware.security import SecurityAndLoggingMiddleware
from app.rag.vector_store import get_vector_store
from app.services.mail import frontend_is_local
from app.routers import (
    admin,
    assistant,
    auth,
    bookings,
    calculator,
    dashboards,
    earnings,
    energy,
    favorites,
    hosts,
    ml_predictions,
    notifications,
    payments,
    places,
    pricing,
    recommendations,
    reviews,
    sessions,
    stations,
    support,
    vehicles,
    ws,
)

configure_logging(settings.DEBUG)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        get_vector_store().ingest_directory()
    except Exception:
        pass
    import asyncio, contextlib
    from app.services.maintenance import run

    worker = asyncio.create_task(run()) if settings.APP_ENV != "test" else None
    try:
        yield
    finally:
        if worker:
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="EV Aggregator – AI-Powered Peer-to-Peer EV Charging & Smart Energy Management Platform",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(SecurityAndLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)

register_exception_handlers(app)

API_PREFIX = settings.API_V1_PREFIX
for router_module in [
    auth,
    vehicles,
    hosts,
    stations,
    bookings,
    calculator,
    sessions,
    payments,
    places,
    earnings,
    reviews,
    favorites,
    notifications,
    recommendations,
    pricing,
    ml_predictions,
    energy,
    assistant,
    admin,
    dashboards,
    support,
]:
    app.include_router(router_module.router, prefix=API_PREFIX)

app.include_router(ws.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "api_prefix": API_PREFIX,
    }


@app.get("/health", tags=["Health"])
def health(db: Session = Depends(get_db)):
    db_ok, db_msg = check_database_connectivity(db)
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": {"connected": db_ok, "detail": db_msg, "driver": db.get_bind().dialect.name},
        "environment": settings.APP_ENV,
    }


@app.get(f"{API_PREFIX}/status", tags=["Health"])
def api_status(db: Session = Depends(get_db)):
    db_ok, db_msg = check_database_connectivity(db)
    return {
        "success": True,
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_connected": db_ok,
        "database_driver": db.get_bind().dialect.name,
        "demo_mode": settings.demo_mode,
        "browser_test": settings.demo_mode and settings.EV_BROWSER_TEST,
        "simulation_payments": settings.APP_ENV != "production" and not settings.RAZORPAY_TEST_MODE,
        "map_configured": bool(settings.GEOAPIFY_API_KEY),
        "mail_configured": bool(settings.SMTP_HOST and settings.SMTP_FROM),
        "account_links_local_only": frontend_is_local(),
        "database_status": db_msg,
        "llm_configured": settings.LLM_PROVIDER.lower() not in {"", "none"}
        and bool(settings.LLM_API_KEY),
        "razorpay_test_mode": settings.RAZORPAY_TEST_MODE
        and settings.RAZORPAY_KEY_ID.startswith("rzp_test_")
        and bool(settings.RAZORPAY_KEY_SECRET and settings.RAZORPAY_WEBHOOK_SECRET),
    }
