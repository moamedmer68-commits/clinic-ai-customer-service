"""Fail-first tests for Feature 003 cryptographic, throttle, CSRF, and audit primitives (T006)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time

from psycopg import sql
import pytest
from sqlalchemy import text

from clinic_platform.identity.audit import AuditUnavailableError, record_identity_allow, record_identity_deny
from clinic_platform.identity.crypto import (
    generate_recovery_codes,
    generate_totp_secret,
    hash_password,
    normalize_email,
    normalize_e164_phone,
    redact_sensitive_text,
    token_digest,
    totp_code,
    verify_legacy_pbkdf2,
    verify_password,
    verify_totp,
)
from clinic_platform.identity.throttles import ThrottleLockedError, check_throttle, clear_throttle, record_failure
from patient_accounts import _hash_password as legacy_hash_password


def test_email_phone_password_and_totp_primitives():
    assert normalize_email("  Patient.One@Example.Invalid ") == "patient.one@example.invalid"
    with pytest.raises(ValueError):
        normalize_email("not-an-email")

    assert normalize_e164_phone("+201012345678") == "+201012345678"
    with pytest.raises(ValueError):
        normalize_e164_phone("01012345678")

    encoded = hash_password("synthetic-strong-pass-1")
    assert encoded.startswith("pbkdf2_sha256$")
    assert verify_password("synthetic-strong-pass-1", encoded) is True
    assert verify_password("wrong-password-123", encoded) is False

    salt, digest = legacy_hash_password("legacy-synthetic-pass-1")
    assert verify_legacy_pbkdf2("legacy-synthetic-pass-1", salt, digest) is True
    assert verify_legacy_pbkdf2("other-password-12345", salt, digest) is False

    secret = generate_totp_secret()
    now = int(time.time())
    code = totp_code(secret, timestamp=now)
    assert len(code) == 6 and code.isdigit()
    assert verify_totp(secret, code, timestamp=now) is True
    assert verify_totp(secret, "000000" if code != "000000" else "999999", timestamp=now) is False

    codes = generate_recovery_codes(6)
    assert len(codes) == 6 and len(set(codes)) == 6
    assert len(token_digest(codes[0])) == 64

    scrubbed = redact_sensitive_text("token=secret123 email=user@example.invalid")
    assert "secret123" not in scrubbed and "user@example.invalid" not in scrubbed


def test_shared_postgres_throttle_locks_and_clears(migrated_identity):
    runtime = migrated_identity.runtime
    bucket = token_digest("login:patient@example.invalid")
    now = datetime.now(timezone.utc)
    for _ in range(4):
        check_throttle(runtime, bucket, now=now)
        record_failure(runtime, bucket, max_attempts=5, window_minutes=15, lock_minutes=15, now=now)
    check_throttle(runtime, bucket, now=now)
    record_failure(runtime, bucket, max_attempts=5, window_minutes=15, lock_minutes=15, now=now)

    with pytest.raises(ThrottleLockedError) as exc_info:
        check_throttle(runtime, bucket, now=now + timedelta(seconds=10))
    assert exc_info.value.retry_after_seconds > 0

    # Unlocked after lock duration expires
    check_throttle(runtime, bucket, now=now + timedelta(minutes=16))
    clear_throttle(runtime, bucket)


def test_audit_denial_persists_independently_and_outage_fails_closed(migrated_identity):
    target = migrated_identity
    record_identity_deny(target.runtime, request_id="req-deny-001", action="login", resource_type="session", reason="unauthorized")
    with target.writer.connect() as db:
        row = db.execute(text(
            "SELECT action, resource_type, result, reason_code FROM audit_logs WHERE request_id = 'req-deny-001'"
        )).one()
        assert tuple(row) == ("login", "session", "deny", "unauthorized")

    # Revoke audit insert privilege to simulate audit outage -> must fail closed.
    with target.writer.begin() as db:
        db.connection.driver_connection.execute(sql.SQL("REVOKE INSERT ON {}.audit_logs FROM {}").format(
            sql.Identifier(target.schema), sql.Identifier(target.runtime_role),
        ))
    with pytest.raises(AuditUnavailableError):
        record_identity_deny(target.runtime, request_id="req-deny-002", action="login", resource_type="session", reason="unauthorized")
    with pytest.raises(AuditUnavailableError), target.runtime.begin() as db:
        record_identity_allow(db, request_id="req-allow-002", actor_id=None, action="login", resource_type="session")
