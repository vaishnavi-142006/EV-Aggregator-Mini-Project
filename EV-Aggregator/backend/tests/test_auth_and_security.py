def test_health_and_status(client):
    r1 = client.get("/")
    assert r1.status_code == 200
    r2 = client.get("/health")
    assert r2.status_code == 200
    assert r2.json()["database"]["connected"] is True
    r3 = client.get("/api/v1/status")
    assert r3.status_code == 200
    assert r3.json()["database_connected"] is True


def test_user_registration_login_refresh_logout_and_rbac(client, admin_creds):
    # Register EV User
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Kavya Sharma",
            "email": "kavya@example.com",
            "phone": "+919845001111",
            "city": "Davanagere",
            "state": "Karnataka",
            "password": "UserPass@2026!",
            "confirm_password": "UserPass@2026!",
        },
    )
    assert reg.status_code == 201
    data = reg.json()["data"]
    assert data["user"]["role"] == "ev_user"
    user_token = data["access_token"]
    csrf_tok = data["csrf_token"]

    # EV User cannot access Admin or Host endpoints
    assert (
        client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {user_token}"}).status_code
        == 403
    )
    assert (
        client.get("/api/v1/hosts/me", headers={"Authorization": f"Bearer {user_token}"}).status_code == 403
    )

    # Refresh token rotation
    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200
    assert ref.json()["data"]["access_token"]
    csrf_tok = ref.json()["data"]["csrf_token"]

    # Logout revokes refresh token
    out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_tok})
    assert out.status_code == 200
    ref_after = client.post("/api/v1/auth/refresh")
    assert ref_after.status_code == 401

    # Admin login works
    adm_login = client.post(
        "/api/v1/auth/login",
        json={"email": admin_creds["email"], "password": admin_creds["password"]},
    )
    assert adm_login.status_code == 200
    assert adm_login.json()["data"]["user"]["role"] == "admin"


def test_login_rate_limiting_and_password_reset(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Rate Limit User",
            "email": "ratelimit@example.com",
            "password": "UserPass@2026!",
            "confirm_password": "UserPass@2026!",
        },
    )
    client.post("/api/v1/auth/logout")

    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login", json={"email": "ratelimit@example.com", "password": "WrongPassword!"}
        )
        assert r.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login", json={"email": "ratelimit@example.com", "password": "UserPass@2026!"}
    )
    assert blocked.status_code == 429

    # Forgot & reset password
    fp = client.post("/api/v1/auth/forgot-password", json={"email": "ratelimit@example.com"})
    assert fp.status_code == 200
    demo_tok = fp.json()["data"]["reset_token_demo"]
    assert demo_tok
    rp = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": demo_tok,
            "new_password": "NewStrong@2026!",
            "confirm_password": "NewStrong@2026!",
        },
    )
    assert rp.status_code == 200
    reused = client.post(
        "/api/v1/auth/reset-password",
        json={"token": demo_tok, "new_password": "OtherPass@2026!", "confirm_password": "OtherPass@2026!"},
    )
    assert reused.status_code == 400


def test_demo_login_works_in_dev_and_blocked_in_production(client, db_session, monkeypatch):
    import uuid
    from app.core.security import hash_password
    from app.models.auth import User, UserProfile
    from app.services.auth_service import ensure_default_roles

    roles = ensure_default_roles(db_session)
    u = User(
        public_id=str(uuid.uuid4()),
        email="user.demo@evaggregator.in",
        password_hash=hash_password("DemoTest@2026!"),
        role_id=roles["ev_user"].id,
        is_active=True,
        is_email_verified=True,
    )
    db_session.add(u)
    db_session.flush()
    db_session.add(UserProfile(user_id=u.id, full_name="Demo EV User"))
    db_session.commit()

    ok = client.post("/api/v1/auth/demo-login", json={"role": "ev_user"})
    assert ok.status_code == 200
    assert ok.json()["data"]["user"]["email"] == "user.demo@evaggregator.in"

    monkeypatch.setattr("app.core.config.settings.APP_ENV", "production")
    blocked = client.post("/api/v1/auth/demo-login", json={"role": "ev_user"})
    assert blocked.status_code == 403
