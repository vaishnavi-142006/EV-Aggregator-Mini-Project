"""Send one-time account links by authenticated, certificate-verified SMTP."""

from email.message import EmailMessage
from urllib.parse import quote, urlsplit
import logging
import smtplib
import ssl

from app.core.config import settings


def frontend_is_local() -> bool:
    try:
        return urlsplit(settings.FRONTEND_URL).hostname in {"localhost", "127.0.0.1", "::1"}
    except ValueError:
        return False


def send_link(email: str, token: str, kind: str) -> bool:
    import os

    if os.getenv("EV_LOCAL_ONLY") == "true":
        return False
    if not settings.SMTP_HOST or not settings.SMTP_FROM:
        return False
    try:
        base = urlsplit(settings.FRONTEND_URL)
        _ = base.port
    except ValueError:
        return False
    if (
        not base.hostname
        or base.username
        or base.password
        or base.query
        or base.fragment
        or base.path not in ("", "/")
        or base.scheme not in ("https", "http")
    ):
        return False
    if (base.scheme != "https" and not frontend_is_local()) or (
        settings.APP_ENV == "production" and frontend_is_local()
    ):
        return False
    verify = kind == "verify"
    page = "/verify-email" if verify else "/forgot-password"
    link = settings.FRONTEND_URL.rstrip("/") + page + "#token=" + quote(token, safe="")
    content = EmailMessage()
    content["Subject"] = "EV Aggregator · " + ("Verify email" if verify else "Reset password")
    content["From"] = settings.SMTP_FROM
    content["To"] = email
    note = ""
    if frontend_is_local():
        note = (
            "This development link opens only on the computer running EV Aggregator. "
            "Open this email on that computer."
        )
    if not verify:
        note += (
            "\nThis link expires in 30 minutes. If the link cannot open, use Forgot Password on "
            "the computer running the app and choose Enter reset code. Copy the private code below. "
            "Never share the link or code.\n\n" + token
        )
    content.set_content(
        "Open this one-time link in your browser to "
        + ("verify your email" if verify else "choose a new password")
        + ".\n\n"
        + link
        + "\n\n"
        + note
        + "\n\nIf you did not request this, ignore this email."
    )
    tls = ssl.create_default_context()
    try:
        if settings.SMTP_IMPLICIT_TLS:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10, context=tls)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        with server:
            if not settings.SMTP_IMPLICIT_TLS:
                server.starttls(context=tls)
            if settings.SMTP_USER:
                password = settings.SMTP_PASSWORD
                if settings.SMTP_HOST.lower() == "smtp.gmail.com":
                    password = password.replace(" ", "")
                server.login(settings.SMTP_USER, password)
            server.send_message(content)
        return True
    except (OSError, smtplib.SMTPException, ValueError):
        logging.getLogger(__name__).warning("Account mail delivery failed. Check SMTP configuration.")
        return False
