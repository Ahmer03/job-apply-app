"""Direct email sending via SMTP (with generated CV PDF attachment).

Reads SMTP credentials from backend/.env:
  SMTP_HOST      (default: smtp.gmail.com)
  SMTP_PORT      (default: 465 for SSL, or 587 for STARTTLS)
  SMTP_USER      (your Gmail / email address)
  SMTP_PASSWORD  (your Gmail 16-character App Password)
  SMTP_FROM_NAME (optional display name)

Stage 2 placeholder: create_gmail_draft() is kept below if you later want
Google OAuth 2.0 Gmail API drafts instead of direct SMTP sending.
"""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent


class DeliveryUncertainError(Exception):
    """The connection broke mid-send, so the email may or may not have gone out."""


def _reload_env() -> None:
    load_dotenv(BACKEND_DIR / ".env", override=True)


def get_email_status() -> dict[str, Any]:
    """Report whether SMTP credentials are configured in backend/.env."""
    _reload_env()
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com"
    port_raw = os.getenv("SMTP_PORT", "465").strip() or "465"
    try:
        port = int(port_raw)
    except ValueError:
        port = 465
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    from_name = os.getenv("SMTP_FROM_NAME", "").strip()

    configured = bool(user and password)
    return {
        "configured": configured,
        "host": host,
        "port": port,
        "user": user if configured else "",
        "from_name": from_name,
    }


def _close_quietly(server: smtplib.SMTP | None) -> None:
    if server is None:
        return
    try:
        server.quit()
    except Exception:
        server.close()


def send_application_email(
    to_email: str,
    subject: str,
    body: str,
    attachment_bytes: bytes | None = None,
    attachment_filename: str = "CV.pdf",
) -> dict[str, Any]:
    """Send an application email directly via SMTP with optional PDF attachment."""
    status = get_email_status()
    if not status["configured"]:
        raise RuntimeError(
            "Direct email sending is not configured yet. Add SMTP_USER and SMTP_PASSWORD "
            "(a Gmail App Password) to backend/.env and try again."
        )

    recipient = (to_email or "").strip()
    if not recipient or "@" not in recipient:
        raise ValueError("A valid recruiter email address is required.")

    password = os.getenv("SMTP_PASSWORD", "").strip().replace(" ", "")
    from_header = (
        formataddr((status["from_name"], status["user"]))
        if status["from_name"]
        else status["user"]
    )

    msg = EmailMessage()
    msg["From"] = from_header
    msg["To"] = recipient
    msg["Subject"] = (subject or "Job Application").strip()
    msg.set_content(body or "")

    if attachment_bytes:
        msg.add_attachment(
            attachment_bytes,
            maintype="application",
            subtype="pdf",
            filename=attachment_filename,
        )

    server: smtplib.SMTP | None = None
    try:
        if status["port"] == 465:
            server = smtplib.SMTP_SSL(status["host"], status["port"], timeout=25)
        else:
            server = smtplib.SMTP(status["host"], status["port"], timeout=25)
            server.ehlo()
            server.starttls()
            server.ehlo()
        server.login(status["user"], password)
    except smtplib.SMTPAuthenticationError as exc:
        _close_quietly(server)
        raise RuntimeError(
            "SMTP login failed. If using Gmail, make sure 2-Step Verification is enabled "
            "and use a 16-character App Password in backend/.env (not your normal password)."
        ) from exc
    except Exception as exc:
        _close_quietly(server)
        raise RuntimeError(f"Failed to send email via SMTP: {exc}") from exc

    try:
        server.send_message(msg)
    except Exception as exc:
        # SMTPException is itself an OSError, so check for a lost connection first
        lost_connection = isinstance(exc, smtplib.SMTPServerDisconnected) or (
            isinstance(exc, OSError) and not isinstance(exc, smtplib.SMTPException)
        )
        if lost_connection:
            raise DeliveryUncertainError(
                "The connection dropped while sending, so the email may already have been "
                "delivered. Check your Sent folder before sending it again."
            ) from exc
        raise RuntimeError(f"Failed to send email via SMTP: {exc}") from exc
    finally:
        # A failure while saying goodbye must not make a sent email look unsent
        _close_quietly(server)

    return {"sent": True, "to": recipient, "from": status["user"], "attachment": attachment_filename}


def create_gmail_draft(
    to_email: str,
    subject: str,
    body: str,
    attachment_path: Path | None = None,
) -> dict[str, Any]:
    """Create a Gmail draft via OAuth 2.0 Gmail API (optional Stage 2 enhancement)."""
    raise NotImplementedError(
        "Gmail OAuth draft creation is not implemented yet. Use send_application_email() via SMTP."
    )
