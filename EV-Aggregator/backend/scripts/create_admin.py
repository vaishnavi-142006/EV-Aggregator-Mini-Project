"""Secure backend CLI command to create an Administrator account."""
import argparse
import getpass
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models.auth import User, UserProfile
from app.models.community import NotificationPreference
from app.services.auth_service import ensure_default_roles
from app.utils.validators import validate_password_strength


def create_admin(email: str, full_name: str, password: str) -> None:
    ok, msg = validate_password_strength(password)
    if not ok:
        raise SystemExit(f"Weak password: {msg}")

    db = SessionLocal()
    try:
        roles = ensure_default_roles(db)
        normalized = email.lower().strip()
        existing = db.query(User).filter(User.email == normalized).first()
        if existing:
            raise SystemExit(f"Account '{normalized}' already exists.")
        user = User(
            public_id=str(uuid.uuid4()),
            email=normalized,
            password_hash=hash_password(password),
            role_id=roles["admin"].id,
            is_active=True,
            is_suspended=False,
            is_email_verified=True,
        )
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id, full_name=full_name, city="Davanagere", state="Karnataka"))
        db.add(NotificationPreference(user_id=user.id))
        db.commit()
        print(f"Administrator account created successfully for {normalized}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create EV Aggregator Administrator account")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--name", default="Platform Administrator", help="Full name")
    args = parser.parse_args()
    pwd = getpass.getpass("Enter strong admin password: ")
    create_admin(args.email, args.name, pwd)
