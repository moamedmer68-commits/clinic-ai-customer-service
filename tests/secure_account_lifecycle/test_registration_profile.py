"""US1 tests: direct patient self-registration, shared family phone isolation, profile updates, legacy pending preservation (T013)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.identity.crypto import hash_password
from patient_accounts import _hash_password as legacy_hash_password
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def _headers(csrf: str | None = None, *, if_match: str | None = None, lang: str = "en-EG") -> dict[str, str]:
    headers = {"Origin": TRUSTED_ORIGIN, "Accept-Language": lang}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    if if_match:
        headers["If-Match"] = if_match
    return headers


def test_shared_family_phone_registers_independently_without_staff_review(identity_client, migrated_identity):
    shared_phone = "+201012345678"

    # Relative A registers directly and enters immediately without staff review.
    reg_a = identity_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Nadia Hassan",
            "email": "Nadia.Hassan@Example.Invalid",
            "password": "synthetic-family-pass-A1",
            "phone": shared_phone,
            "locale": "ar-EG",
            "birth_date": "1992-05-14",
            "accept_terms": True,
            "device_label": "Android Phone A",
        },
    )
    assert reg_a.status_code == 201
    assert reg_a.headers["cache-control"] == "no-store"
    assert "httponly" in reg_a.headers["set-cookie"].lower()
    assert "secure" in reg_a.headers["set-cookie"].lower()
    assert "samesite=lax" in reg_a.headers["set-cookie"].lower()
    body_a = reg_a.json()
    assert body_a["user"]["status"] == "active"
    assert body_a["user"]["email"] == "nadia.hassan@example.invalid"
    assert body_a["user"]["phone"] == shared_phone
    assert body_a["patient"]["status"] == "active"

    me_a = identity_client.get("/api/v1/me")
    assert me_a.status_code == 200
    assert me_a.json()["user"]["id"] == body_a["user"]["id"]
    assert me_a.json()["patient"]["id"] == body_a["patient"]["id"]
    etag_a = me_a.headers["etag"]

    # Relative B registers in a separate cookie jar using the EXACT same family phone.
    client_b = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    reg_b = client_b.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Youssef Hassan",
            "email": "youssef.hassan@example.invalid",
            "password": "synthetic-family-pass-B2",
            "phone": shared_phone,
            "locale": "en-EG",
            "accept_terms": True,
            "device_label": "Web Browser B",
        },
    )
    assert reg_b.status_code == 201
    body_b = reg_b.json()
    assert body_b["user"]["id"] != body_a["user"]["id"]
    assert body_b["patient"]["id"] != body_a["patient"]["id"]

    me_b = client_b.get("/api/v1/me")
    assert me_b.status_code == 200
    assert me_b.json()["user"]["display_name"] == "Youssef Hassan"
    assert "Nadia" not in me_b.text

    # Normalized duplicate email is rejected with 409 conflict.
    dup = client_b.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Duplicate Attempt",
            "email": "  NADIA.HASSAN@example.invalid ",
            "password": "synthetic-family-pass-C3",
            "accept_terms": True,
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"

    # Relative A still sees only own profile and consent record was persisted.
    me_a_again = identity_client.get("/api/v1/me")
    assert me_a_again.status_code == 200
    assert me_a_again.json()["user"]["display_name"] == "Nadia Hassan"
    assert "Youssef" not in me_a_again.text

    with migrated_identity.writer.connect() as db:
        consents = db.scalar(text("SELECT count(*) FROM consents WHERE purpose = 'terms' AND decision = 'granted'"))
        assert consents == 2

    # PATCH /api/v1/me enforces If-Match optimistic locking and forbids role/audience escalation.
    role_inject = identity_client.patch(
        "/api/v1/me",
        headers=_headers(body_a["csrf_token"], if_match=etag_a),
        json={"display_name": "Nadia Updated", "role": "platform_super_admin"},
    )
    assert role_inject.status_code == 422

    stale_patch = identity_client.patch(
        "/api/v1/me",
        headers=_headers(body_a["csrf_token"], if_match='"99"'),
        json={"display_name": "Nadia Stale"},
    )
    assert stale_patch.status_code == 412
    assert stale_patch.json()["error"]["code"] == "stale_revision"

    valid_patch = identity_client.patch(
        "/api/v1/me",
        headers=_headers(body_a["csrf_token"], if_match=etag_a),
        json={"display_name": "Nadia H.", "locale": "en-EG"},
    )
    assert valid_patch.status_code == 200
    assert valid_patch.json()["user"]["display_name"] == "Nadia H."
    assert valid_patch.json()["patient"]["display_name"] == "Nadia H."
    assert valid_patch.headers["etag"] != etag_a


def test_unresolved_legacy_pending_review_preserved_and_approved_legacy_rehashes(identity_client, migrated_identity):
    legacy_salt, legacy_digest = legacy_hash_password("legacy-approved-pass-1")
    with migrated_identity.writer.begin() as db:
        db.execute(text(
            "INSERT INTO users (display_name, email, password_hash, locale, status, auth_version, audience, legacy_review_status) "
            "VALUES ('Legacy Pending', 'pending@example.invalid', :pw, 'ar-EG', 'active', 1, 'patient', 'pending_review')"
        ), {"pw": hash_password("legacy-pending-pass-1")})
        approved_uid = db.scalar(text(
            "INSERT INTO users (display_name, email, password_hash, locale, status, auth_version, audience, legacy_review_status) "
            "VALUES ('Legacy Approved', 'approved@example.invalid', :pw, 'en-EG', 'active', 1, 'patient', 'approved') "
            "RETURNING id"
        ), {"pw": f"legacy_pbkdf2${legacy_salt}${legacy_digest}"})
        db.execute(text(
            "INSERT INTO patients (user_id, display_name, status) VALUES (:uid, 'Legacy Approved', 'active')"
        ), {"uid": approved_uid})

    # Unresolved legacy pending account cannot log in and returns localized 403 pending_review.
    pending_resp = identity_client.post(
        "/api/v1/auth/login",
        headers=_headers(lang="ar-EG"),
        json={"email": "pending@example.invalid", "password": "legacy-pending-pass-1"},
    )
    assert pending_resp.status_code == 403
    assert pending_resp.json()["error"]["code"] == "pending_review"
    assert "مراجعة" in pending_resp.json()["error"]["message"]

    # Wrong password on pending account does not disclose pending status (returns 401).
    wrong_pw = identity_client.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={"email": "pending@example.invalid", "password": "wrong-password-attempt"},
    )
    assert wrong_pw.status_code == 401

    # Approved legacy account logs in and transparently rehashes PBKDF2 format.
    ok_resp = identity_client.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={"email": "approved@example.invalid", "password": "legacy-approved-pass-1"},
    )
    assert ok_resp.status_code == 200
    with migrated_identity.writer.connect() as db:
        rehashed = db.scalar(text("SELECT password_hash FROM users WHERE id = :uid"), {"uid": approved_uid})
        assert rehashed.startswith("pbkdf2_sha256$")
