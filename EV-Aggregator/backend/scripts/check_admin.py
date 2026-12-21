"""Local owner check. Read-only unless --email-reset is selected. Never expose over HTTP."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models.auth import Role, User
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError


def check_access(db, email, *, email_reset=False):
    # Only inspect the requested address. Do not read password hashes or any session data.
    account = db.execute(
        select(Role.name, User.is_active, User.is_suspended, User.is_deleted)
        .join_from(User, Role, Role.id == User.role_id)
        .where(User.email == email.lower().strip())
    ).first()
    if not account:
        return (
            "No account found here. Check the email and project first. "
            "The project owner can create a separate administrator with create_admin.py."
        )
    if account.is_deleted or not account.is_active or account.is_suspended:
        return "Account inactive or suspended. Ask another authorized administrator to review it."
    if account.name != "admin":
        return (
            "This is a "
            + ("host" if account.name == "charging_host" else "driver")
            + " account. Use your administrator email. Resetting the password will not change roles."
        )
    if email.lower().strip() == "admin.demo@evaggregator.in":
        return (
            "This is the sample admin. One-click demo access is disabled on Render. "
            "Use a separate owner-controlled administrator account."
        )
    if email_reset:
        # Use the same one-time email flow as the web app. Never print the token.
        from app.services.auth_service import create_password_reset
        from app.services.mail import send_link

        if (
            not settings.FRONTEND_URL.startswith("https://")
            or not settings.SMTP_HOST
            or not settings.SMTP_FROM
        ):
            return "Set the correct HTTPS FRONTEND_URL, SMTP_HOST and SMTP_FROM in your local .env first."
        token = create_password_reset(db, email)
        if token and send_link(email.strip().lower(), token, "reset"):
            return "Reset message sent to the existing admin mailbox. Use the link within 30 minutes."
        return "Email could not be sent. Check local SMTP configuration. Your password is unchanged."
    return (
        "Active administrator. Use the normal Sign In page. If needed, use Forgot password "
        "with this email. Wait for the retry timer if the app limits attempts."
    )


def main():
    parser = argparse.ArgumentParser(description="Inspect one account role without making changes")
    parser.add_argument("--email")
    parser.add_argument(
        "--email-reset", action="store_true", help="Send a reset email locally to this existing admin"
    )
    args = parser.parse_args()
    if settings.DIRECT_URL.startswith("sqlite") or "CHANGE_ME" in settings.DIRECT_URL:
        raise SystemExit("Set DIRECT_URL in the project .env to the same PostgreSQL database as Render.")
    email = args.email or input("Your admin email: ")
    try:
        address = TypeAdapter(EmailStr).validate_python(email.strip())
    except ValidationError:
        raise SystemExit("Enter a valid email address.") from None
    try:
        with SessionLocal() as db:
            if args.email_reset:
                print("This uses your local email configuration. Check the website before continuing.")
                if (
                    input(f"Send a reset for {settings.FRONTEND_URL} to {address}? Type SEND to confirm: ")
                    != "SEND"
                ):
                    return
            else:
                print("Checking the PostgreSQL project configured on this computer. No changes will be made.")
            print(check_access(db, address, email_reset=args.email_reset))
    except (SQLAlchemyError, OSError, RuntimeError):
        raise SystemExit(
            "Could not read the account. Check DIRECT_URL, the database certificate and connection."
        ) from None


if __name__ == "__main__":
    main()
