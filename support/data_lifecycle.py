"""Patient data export, deletion, and retention lifecycle controls (G06-02)."""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from patient_accounts import PasswordResetToken, PatientAccount, PatientChatSession, PatientSession, _hash_password
from security_controls import SecurityAuditEvent
from support.chat_history import purge_chats
from support.handoff import purge_closed_handoffs
from support.pending_actions import purge_terminal_pending_actions
from utils.db import ensure_utc


def _bounded_days(env_name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(env_name, str(default)))
    except ValueError:
        value = default
    return max(minimum, min(value, maximum))


def retention_policy() -> dict[str, int]:
    return {
        "pending_action_days": _bounded_days("RETENTION_PENDING_ACTION_DAYS", 30, 1, 3650),
        "handoff_days": _bounded_days("RETENTION_HANDOFF_DAYS", 90, 7, 3650),
        "audit_days": _bounded_days("RETENTION_AUDIT_DAYS", 365, 30, 3650),
    }


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return ensure_utc(dt).isoformat(timespec="seconds")


def export_patient_data(db: Session, account: PatientAccount) -> dict[str, Any]:
    """Return a privacy-minimized export of the authenticated patient's own record.

    Never exposes password hashes, password salts, or session/reset token hashes.
    """
    now = datetime.now(timezone.utc)
    active_sessions = db.scalar(
        select(func.count(PatientSession.id)).where(
            PatientSession.account_id == account.id,
            PatientSession.revoked_at.is_(None),
            PatientSession.expires_at > now,
        )
    ) or 0
    return {
        "exported_at": now.isoformat(timespec="seconds"),
        "account": {
            "patient_id": account.patient_id,
            "full_name": account.full_name,
            "email": account.email,
            "phone": account.phone,
            "status": account.status,
            "created_at": _iso(account.created_at),
            "approved_at": _iso(account.approved_at),
        },
        "active_session_count": int(active_sessions),
        "chat_session_count": db.scalar(select(func.count(PatientChatSession.id)).where(
            PatientChatSession.account_id == account.id)) or 0,
    }


def delete_patient_data(db: Session, account_id: int) -> PatientAccount | None:
    """Anonymize PII, disable credentials, revoke sessions, and invalidate reset tokens."""
    account = db.get(PatientAccount, account_id)
    if account is None:
        return None
    now = datetime.now(timezone.utc)
    purge_chats(db, account)
    salt, unusable_hash = _hash_password(secrets.token_urlsafe(32))
    account.full_name = "Deleted Patient"
    account.email = f"deleted-{account.id}@deleted.invalid"
    account.phone = None
    account.password_salt = salt
    account.password_hash = unusable_hash
    account.status = "deleted"

    sessions = db.scalars(
        select(PatientSession).where(
            PatientSession.account_id == account.id,
            PatientSession.revoked_at.is_(None),
        )
    ).all()
    for row in sessions:
        row.revoked_at = now

    reset_tokens = db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.account_id == account.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
    ).all()
    for row in reset_tokens:
        row.invalidated_at = now

    db.commit()
    return account


def run_retention_purge(
    *,
    security_db: Session | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Delete expired terminal records according to configured retention policy.

    Active pending actions and open handoff cases (pending/acknowledged) are never purged.
    """
    current = now or datetime.now(timezone.utc)
    policy = retention_policy()

    pending_cutoff = int((current - timedelta(days=policy["pending_action_days"])).timestamp())
    handoff_cutoff = (current - timedelta(days=policy["handoff_days"])).isoformat(timespec="seconds")
    audit_cutoff = current - timedelta(days=policy["audit_days"])

    deleted_pending = purge_terminal_pending_actions(pending_cutoff)
    deleted_handoffs = purge_closed_handoffs(handoff_cutoff)
    deleted_audit = 0
    if security_db is not None:
        result = security_db.execute(
            delete(SecurityAuditEvent).where(SecurityAuditEvent.created_at < audit_cutoff)
        )
        security_db.commit()
        deleted_audit = int(result.rowcount or 0)

    return {
        "pending_actions_deleted": deleted_pending,
        "handoffs_deleted": deleted_handoffs,
        "audit_events_deleted": deleted_audit,
    }
