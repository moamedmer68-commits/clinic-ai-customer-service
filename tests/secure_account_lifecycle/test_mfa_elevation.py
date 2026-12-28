"""US3 tests: mandatory privileged MFA step-up, patient non-substitution, optional patient MFA, factor recovery and removal (T024)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.identity.crypto import hash_password, totp_code
from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def _headers(csrf: str | None = None, *, lang: str = "en-EG") -> dict[str, str]:
    headers = {"Origin": TRUSTED_ORIGIN, "Accept-Language": lang}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    return headers


def test_privileged_password_only_denied_and_patient_mfa_cannot_substitute(identity_client, migrated_identity):
    # Seed a privileged staff operator with password only (no MFA yet).
    with migrated_identity.writer.begin() as db:
        op_id = db.scalar(text(
            "INSERT INTO users (display_name, email, password_hash, locale, status, auth_version, audience) "
            "VALUES ('Clinic Owner Op', 'operator@example.invalid', :pw, 'en-EG', 'active', 1, 'staff') "
            "RETURNING id"
        ), {"pw": hash_password("synthetic-operator-pass-1")})

    # Privileged operator signs in with password only -> denied elevated action (403 mfa_required).
    op_login = identity_client.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={"email": "operator@example.invalid", "password": "synthetic-operator-pass-1", "audience": "staff"},
    )
    assert op_login.status_code == 200
    op_csrf = op_login.json()["csrf_token"]
    pre_elevation_cookie = identity_client.cookies.get(SESSION_COOKIE)

    denied_pw_only = identity_client.post("/api/v1/auth/elevated/verify", headers=_headers(op_csrf))
    assert denied_pw_only.status_code == 403
    assert denied_pw_only.json()["error"]["code"] == "mfa_required"

    # Patient registers AND enrols + verifies optional patient MFA -> STILL cannot substitute for elevated action!
    patient_client = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    reg = patient_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "MFA Patient",
            "email": "mfa-patient@example.invalid",
            "password": "synthetic-patient-mfa-1",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201
    p_csrf = reg.json()["csrf_token"]

    # Patient enrols optional TOTP; unconfirmed factor is not active yet.
    enrol_p = patient_client.post("/api/v1/auth/mfa/enrol", headers=_headers(p_csrf), json={"kind": "totp"})
    assert enrol_p.status_code == 201
    p_secret = enrol_p.json()["secret"]
    p_challenge = enrol_p.json()["challenge_token"]
    p_factor_id = enrol_p.json()["factor_id"]
    assert patient_client.get("/api/v1/me").json()["user"]["mfa_enabled"] is False

    # Cross-audience verification MUST be rejected (patient challenge used as staff -> 403).
    cross_aud = patient_client.post(
        "/api/v1/auth/mfa/verify",
        headers=_headers(p_csrf),
        json={"challenge_token": p_challenge, "code": totp_code(p_secret), "audience": "staff"},
    )
    assert cross_aud.status_code == 403

    # Confirm patient MFA under patient audience.
    verify_p = patient_client.post(
        "/api/v1/auth/mfa/verify",
        headers=_headers(p_csrf),
        json={"challenge_token": p_challenge, "code": totp_code(p_secret), "audience": "patient"},
    )
    assert verify_p.status_code == 200
    p_csrf_2 = verify_p.json()["csrf_token"]
    assert patient_client.get("/api/v1/me").json()["user"]["mfa_enabled"] is True

    # Even with active verified patient MFA, patient session CANNOT perform privileged elevated action!
    patient_elevated = patient_client.post("/api/v1/auth/elevated/verify", headers=_headers(p_csrf_2))
    assert patient_elevated.status_code == 403
    assert patient_elevated.json()["error"]["code"] == "forbidden"

    # Patient can remove their own optional MFA factor and secret is wiped in DB.
    rem = patient_client.delete(f"/api/v1/me/factors/{p_factor_id}", headers=_headers(p_csrf_2))
    assert rem.status_code == 204
    with migrated_identity.writer.connect() as db:
        row = db.execute(
            text("SELECT revoked_at, secret_payload FROM auth_factors WHERE id = :fid"),
            {"fid": p_factor_id},
        ).one()
        assert row.revoked_at is not None and row.secret_payload is None

    # Operator enrols MFA, verifies step-up (rotating session), and old pre-elevation cookie is revoked!
    enrol_op = identity_client.post("/api/v1/auth/mfa/enrol", headers=_headers(op_csrf), json={"kind": "totp"})
    assert enrol_op.status_code == 201
    op_secret = enrol_op.json()["secret"]
    op_challenge = enrol_op.json()["challenge_token"]
    op_recovery_codes = enrol_op.json()["recovery_codes"]

    verify_op = identity_client.post(
        "/api/v1/auth/mfa/verify",
        headers=_headers(op_csrf),
        json={"challenge_token": op_challenge, "code": totp_code(op_secret), "audience": "staff"},
    )
    assert verify_op.status_code == 200
    elevated_csrf = verify_op.json()["csrf_token"]
    elevated_cookie = identity_client.cookies.get(SESSION_COOKIE)
    assert elevated_cookie != pre_elevation_cookie

    # Elevated action now succeeds!
    ok_elevated = identity_client.post("/api/v1/auth/elevated/verify", headers=_headers(elevated_csrf))
    assert ok_elevated.status_code == 200
    assert ok_elevated.json()["status"] == "elevated_authorized"
    assert ok_elevated.json()["audience"] == "staff"

    # Old pre-elevation cookie is revoked and fails immediately.
    stale_op = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    stale_op.cookies.set(SESSION_COOKIE, pre_elevation_cookie)
    assert stale_op.get("/api/v1/me").status_code == 401

    # Stale MFA (>15 min old) fails elevated action until fresh step-up.
    with migrated_identity.writer.begin() as db:
        db.execute(
            text("UPDATE sessions SET mfa_at = :old WHERE user_id = :uid AND revoked_at IS NULL"),
            {"old": datetime.now(timezone.utc) - timedelta(minutes=20), "uid": op_id},
        )
    stale_mfa = identity_client.post("/api/v1/auth/elevated/verify", headers=_headers(elevated_csrf))
    assert stale_mfa.status_code == 403
    assert stale_mfa.json()["error"]["code"] == "mfa_required"

    # Subsequent login for MFA-enrolled operator returns 202 challenge (does not issue active cookie yet).
    fresh_op = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    login_ch = fresh_op.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={"email": "operator@example.invalid", "password": "synthetic-operator-pass-1", "audience": "staff"},
    )
    assert login_ch.status_code == 202
    assert fresh_op.cookies.get(SESSION_COOKIE) is None
    ch_tok = login_ch.json()["challenge_token"]

    # Lost factor recovery uses a single-use recovery code under matching audience and cannot be reused.
    rec_ok = fresh_op.post(
        "/api/v1/auth/mfa/recover",
        headers=_headers(),
        json={"challenge_token": ch_tok, "recovery_code": op_recovery_codes[0], "audience": "staff"},
    )
    assert rec_ok.status_code == 200
    assert rec_ok.json()["remaining_recovery_codes"] == len(op_recovery_codes) - 1
    rec_csrf = rec_ok.json()["csrf_token"]
    assert fresh_op.post("/api/v1/auth/elevated/verify", headers=_headers(rec_csrf)).status_code == 200

    # Replaying the exact same recovery code from a fresh client fails (410 expired).
    reuse_client = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    rec_reuse = reuse_client.post(
        "/api/v1/auth/mfa/recover",
        headers=_headers(),
        json={
            "email": "operator@example.invalid",
            "password": "synthetic-operator-pass-1",
            "recovery_code": op_recovery_codes[0],
            "audience": "staff",
        },
    )
    assert rec_reuse.status_code == 410
    assert rec_reuse.json()["error"]["code"] == "expired"
