"""Pluggable delivery adapter for patient password reset tokens (G07-04).

Modes (controlled by PASSWORD_RESET_DELIVERY_MODE):
  - disabled (default): returns None so /patients/password-reset/request fails closed (503).
  - local_outbox: appends synthetic demo delivery entries to PASSWORD_RESET_OUTBOX_PATH.
    Intended strictly for isolated local demos/tests, never for production.
  - smtp: sends a real password-reset email over TLS using stdlib smtplib.
    Requires SMTP_HOST, SMTP_FROM_EMAIL (and optionally SMTP_PORT, SMTP_USERNAME,
    SMTP_PASSWORD, SMTP_USE_TLS, PASSWORD_RESET_URL_BASE).
"""
from __future__ import annotations

import json
import os
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode


Notifier = Callable[[str, str, int], None]


def _send_smtp_email(
    *,
    host: str,
    port: int,
    sender: str,
    recipient: str,
    username: str,
    password: str,
    use_tls: bool,
    reset_url_base: str,
    raw_token: str,
    expires_in_seconds: int,
    timeout: float = 10.0,
) -> None:
    minutes = max(1, expires_in_seconds // 60)
    message = EmailMessage()
    message["Subject"] = "Clinic Account Password Reset"
    message["From"] = sender
    message["To"] = recipient
    if reset_url_base:
        sep = "&" if "?" in reset_url_base else "?"
        link = f"{reset_url_base}{sep}{urlencode({'token': raw_token})}"
        body = (
            "A password reset was requested for your clinic patient account.\n\n"
            f"Reset link (expires in {minutes} minutes):\n{link}\n\n"
            "If you did not request this, you can safely ignore this message."
        )
    else:
        body = (
            "A password reset was requested for your clinic patient account.\n\n"
            f"One-time recovery token (expires in {minutes} minutes):\n{raw_token}\n\n"
            "If you did not request this, you can safely ignore this message."
        )
    message.set_content(body)

    with smtplib.SMTP(host, port, timeout=timeout) as server:
        if use_tls:
            server.starttls(context=ssl.create_default_context())
        if username and password:
            server.login(username, password)
        server.send_message(message)


def build_recovery_notifier() -> Notifier | None:
    mode = os.getenv("PASSWORD_RESET_DELIVERY_MODE", "disabled").strip().lower()
    if mode == "local_outbox":
        def _deliver_to_outbox(email: str, raw_token: str, expires_in_seconds: int) -> None:
            outbox = Path(
                os.getenv("PASSWORD_RESET_OUTBOX_PATH", "runtime-data-demo/password_reset_outbox.jsonl")
            )
            outbox.parent.mkdir(parents=True, exist_ok=True)
            entry = {
                "delivered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "email": email,
                "token": raw_token,
                "expires_in_seconds": expires_in_seconds,
                "synthetic_local_only": True,
            }
            with outbox.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

        return _deliver_to_outbox

    if mode == "smtp":
        host = os.getenv("SMTP_HOST", "").strip()
        sender = os.getenv("SMTP_FROM_EMAIL", "").strip()
        if not host or not sender:
            return None
        try:
            port = int(os.getenv("SMTP_PORT", "587"))
        except ValueError:
            port = 587
        username = os.getenv("SMTP_USERNAME", "").strip()
        password = os.getenv("SMTP_PASSWORD", "")
        use_tls = os.getenv("SMTP_USE_TLS", "true").strip().lower() != "false"
        reset_url_base = os.getenv("PASSWORD_RESET_URL_BASE", "").strip()

        def _deliver_via_smtp(email: str, raw_token: str, expires_in_seconds: int) -> None:
            _send_smtp_email(
                host=host,
                port=port,
                sender=sender,
                recipient=email,
                username=username,
                password=password,
                use_tls=use_tls,
                reset_url_base=reset_url_base,
                raw_token=raw_token,
                expires_in_seconds=expires_in_seconds,
            )

        return _deliver_via_smtp

    return None
