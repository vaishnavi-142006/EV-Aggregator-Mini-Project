import os
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Force isolated config before importing any application modules.
os.environ.update(
    APP_ENV="test",
    DIRECT_URL="sqlite:///:memory:",
    ENABLE_DEMO_LOGIN="true",
    EV_LOCAL_ONLY="false",
    RAG_EMBEDDINGS="offline",
    SMTP_HOST="",
    SMTP_IMPLICIT_TLS="false",
    SMTP_PORT="587",
    SMTP_USER="",
    SMTP_PASSWORD="",
    FRONTEND_URL="http://localhost:5173",
    LLM_BASE_URL="",
    SMTP_FROM="",
    LLM_PROVIDER="none",
    LLM_API_KEY="",
    GEOAPIFY_API_KEY="",
    RAZORPAY_TEST_MODE="false",
    RAZORPAY_KEY_SECRET="",
    RAZORPAY_KEY_ID="",
    RAZORPAY_WEBHOOK_SECRET="",
    COOKIE_SECURE="false",
    ANONYMIZED_TELEMETRY="false",
)
from app.core.security import hash_password
from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from app.middleware.security import login_rate_limiter
from app.models.auth import User, UserProfile
from app.models.community import NotificationPreference
from app.services.auth_service import ensure_default_roles


@pytest.fixture()
def db_engine(tmp_path):
    test_url = os.environ.get("TEST_DATABASE_URL")
    if test_url:
        from sqlalchemy.engine import make_url
        from sqlalchemy import text

        url = make_url(test_url)
        if (
            url.host not in {"localhost", "127.0.0.1", "::1"}
            or url.database != "ev_test"
            or not url.drivername.startswith("postgresql")
            or url.query
        ):
            raise RuntimeError("Only a disposable local PostgreSQL ev_test database is allowed.")
        schema = "test_" + uuid.uuid4().hex
        engine = create_engine(url, pool_pre_ping=True)
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine.dispose()
        # Isolate test tables from any public application schema.
        from sqlalchemy import event

        @event.listens_for(engine, "connect")
        def isolate(connection, _):
            cur = connection.cursor()
            cur.execute(f'SET search_path TO "{schema}"')
            connection.commit()
            cur.close()
    else:
        engine = create_engine(
            f"sqlite:///{tmp_path / 'ev_test.db'}", connect_args={"check_same_thread": False}
        )
    try:
        Base.metadata.create_all(bind=engine)
        yield engine
    finally:
        if test_url:
            with engine.begin() as conn:
                conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    db = TestingSessionLocal()
    ensure_default_roles(db)
    db.commit()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_engine, db_session, tmp_path, monkeypatch):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    # Isolate uploads & ML artifacts & rate limiter per test
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr("app.core.config.settings.ML_ARTIFACTS_DIR", str(tmp_path / "ml_artifacts"))
    monkeypatch.setattr("app.routers.ws.SessionLocal", TestingSessionLocal)
    login_rate_limiter._hits.clear()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_creds(db_session):
    roles = ensure_default_roles(db_session)
    email = "admin.test@evaggregator.in"
    pwd = "AdminTest@2026!"
    u = User(
        public_id=str(uuid.uuid4()),
        email=email,
        password_hash=hash_password(pwd),
        role_id=roles["admin"].id,
        is_active=True,
        is_email_verified=True,
    )
    db_session.add(u)
    db_session.flush()
    db_session.add(UserProfile(user_id=u.id, full_name="Test Admin", city="Davanagere"))
    db_session.add(NotificationPreference(user_id=u.id))
    db_session.commit()
    return {"email": email, "password": pwd, "user_id": u.id}


@pytest.fixture()
def attach_evidence(client):
    """Upload a fictional applicant image and a separate test charger image."""
    from io import BytesIO
    from PIL import Image

    def submit(token, ver_id, kind, color):
        buf = BytesIO()
        Image.new("RGB", (30, 30), color).save(buf, format="PNG")
        return client.post(
            f"/api/v1/hosts/verification/{ver_id}/documents",
            headers={"Authorization": f"Bearer {token}"},
            data={"document_type": kind, "is_demo_synthetic": "true"},
            files={"file": ("fictional.png", buf.getvalue(), "image/png")},
        )

    return submit
