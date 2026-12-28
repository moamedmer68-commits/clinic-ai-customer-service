"""US2 tests: single-use concurrent password recovery, neutral responses, password change, and device revocation (T018)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.identity.recovery import confirm_password_reset
from clinic_platform.identity.sessions import SESSION_COOKIE, resolve_session
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def _headers(csrf: str | None = None, *, lang: str = "en-EG") -> dict[str, str]:
    headers = {"Origin": TRUSTED_ORIGIN, "Accept-Language": lang}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    return headers


def test_neutral_recovery_and_missing_delivery_provider_fails_closed(identity_client, delivery_sink):
    reg = identity_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Karim Mansour",
            "email": "karim@example.invalid",
            "password": "synthetic-pass-initial-1",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201

    anon = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    known = anon.post("/api/v1/auth/reset/request", headers=_headers(), json={"email": "karim@example.invalid"})
    unknown = anon.post("/api/v1/auth/reset/request", headers=_headers(), json={"email": "nobody@example.invalid"})
    assert known.status_code == 202
    assert unknown.status_code == 202
    assert known.json()["status"] == unknown.json()["status"] == "accepted"
    assert known.json()["message"] == unknown.json()["message"]
    assert delivery_sink.last_token("karim@example.invalid") is not None
    assert delivery_sink.last_token("nobody@example.invalid") is None

    # Missing delivery provider fails closed (503) without issuing any bypass token.
    identity_client.app.state.account_lifecycle.set_reset_notifier(None)
    unconfigured = anon.post("/api/v1/auth/reset/request", headers=_headers(), json={"email": "karim@example.invalid"})
    assert unconfigured.status_code == 503
    assert unconfigured.json()["error"]["code"] == "unavailable"
    assert "token" not in unconfigured.text.lower()
    identity_client.app.state.account_lifecycle.set_reset_notifier(delivery_sink.send_reset)


def test_reset_revokes_two_devices_across_replica_and_replay_fails(identity_client, migrated_identity, delivery_sink):
    # Device 1 registers
    reg = identity_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Mona Adel",
            "email": "mona@example.invalid",
            "password": "synthetic-initial-pass-1",
            "accept_terms": True,
            "device_label": "Phone Device 1",
        },
    )
    assert reg.status_code == 201
    token_device_1 = identity_client.cookies.get(SESSION_COOKIE)
    assert token_device_1

    # Device 2 signs in
    device2 = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    login2 = device2.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={
            "email": "mona@example.invalid",
            "password": "synthetic-initial-pass-1",
            "device_label": "Laptop Device 2",
        },
    )
    assert login2.status_code == 200
    token_device_2 = device2.cookies.get(SESSION_COOKIE)
    assert token_device_2 and token_device_2 != token_device_1

    # Both devices see masked sessions without raw tokens or digests.
    sessions_resp = device2.get("/api/v1/me/sessions")
    assert sessions_resp.status_code == 200
    items = sessions_resp.json()["items"]
    assert len(items) == 2
    assert token_device_1 not in sessions_resp.text
    assert token_device_2 not in sessions_resp.text
    assert "token_digest" not in sessions_resp.text

    # Request reset and confirm once
    anon = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    req = anon.post("/api/v1/auth/reset/request", headers=_headers(), json={"email": "mona@example.invalid"})
    assert req.status_code == 202
    reset_token = delivery_sink.last_token("mona@example.invalid")
    assert reset_token

    first_confirm = anon.post(
        "/api/v1/auth/reset/confirm",
        headers=_headers(),
        json={"token": reset_token, "new_password": "synthetic-reset-pass-2"},
    )
    assert first_confirm.status_code == 200

    # Replaying the exact same recovery link MUST fail with 410 expired.
    replay = anon.post(
        "/api/v1/auth/reset/confirm",
        headers=_headers(),
        json={"token": reset_token, "new_password": "synthetic-reset-pass-3"},
    )
    assert replay.status_code == 410
    assert replay.json()["error"]["code"] == "expired"

    # Both old device sessions fail immediately via HTTP AND via the separate second replica connection!
    assert identity_client.get("/api/v1/me").status_code == 401
    assert device2.get("/api/v1/me").status_code == 401
    with migrated_identity.replica.begin() as replica_db:
        assert resolve_session(replica_db, token_device_1, touch=False) is None
        assert resolve_session(replica_db, token_device_2, touch=False) is None


def test_twenty_paired_concurrent_recovery_trials_sc002(identity_client, migrated_identity, delivery_sink):
    """SC-002: All 20 paired concurrent recovery trials produce at most 1 use, neutral reply, and 0 post-revocation reads."""
    for idx in range(20):
        email = f"trial{idx:02d}@example.invalid"
        unknown_email = f"missing{idx:02d}@example.invalid"
        initial_pw = f"synthetic-trial-pw-{idx:02d}"
        reset_pw_a = f"synthetic-reset-A-{idx:02d}"
        reset_pw_b = f"synthetic-reset-B-{idx:02d}"

        dev_a = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
        dev_b = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
        anon = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
        r = dev_a.post(
            "/api/v1/auth/register",
            headers=_headers(),
            json={"display_name": f"Trial User {idx}", "email": email, "password": initial_pw, "accept_terms": True},
        )
        assert r.status_code == 201
        tok_a = dev_a.cookies.get(SESSION_COOKIE)

        l = dev_b.post("/api/v1/auth/login", headers=_headers(), json={"email": email, "password": initial_pw})
        assert l.status_code == 200
        tok_b = dev_b.cookies.get(SESSION_COOKIE)

        # Neutral comparison between known and unknown account
        k_resp = anon.post("/api/v1/auth/reset/request", headers=_headers(), json={"email": email})
        u_resp = anon.post("/api/v1/auth/reset/request", headers=_headers(), json={"email": unknown_email})
        assert k_resp.status_code == u_resp.status_code == 202
        assert k_resp.json()["message"] == u_resp.json()["message"]

        reset_token = delivery_sink.last_token(email)
        assert reset_token

        # Race two concurrent confirm calls against PostgreSQL row lock
        def attempt(pw: str, suffix: str) -> str:
            try:
                confirm_password_reset(
                    migrated_identity.runtime,
                    raw_token=reset_token,
                    new_password=pw,
                    request_id=f"sc002-{idx:02d}-{suffix}",
                    origin_key=f"trial-origin-{idx}",
                )
                return "ok"
            except Exception as exc:
                return getattr(exc, "code", type(exc).__name__)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(attempt, reset_pw_a, "a")
            f2 = pool.submit(attempt, reset_pw_b, "b")
            outcomes = sorted([f1.result(), f2.result()])

        assert outcomes == ["expired", "ok"], f"Trial {idx} produced unexpected outcomes: {outcomes}"

        # Zero successful reads on either revoked device (HTTP + second replica)
        assert dev_a.get("/api/v1/me").status_code == 401
        assert dev_b.get("/api/v1/me").status_code == 401
        with migrated_identity.replica.begin() as replica_db:
            assert resolve_session(replica_db, tok_a, touch=False) is None
            assert resolve_session(replica_db, tok_b, touch=False) is None


def test_password_change_and_self_only_device_revocation(identity_client, migrated_identity):
    # Account A with 2 devices; Account B with 1 device
    reg_a = identity_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Salma Device Owner",
            "email": "salma@example.invalid",
            "password": "synthetic-salma-pass-1",
            "accept_terms": True,
            "device_label": "Salma Phone",
        },
    )
    assert reg_a.status_code == 201
    csrf_a1 = reg_a.json()["csrf_token"]
    sess_a1_id = reg_a.json()["session"]["id"]

    client_a2 = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    client_b = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    login_a2 = client_a2.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={"email": "salma@example.invalid", "password": "synthetic-salma-pass-1", "device_label": "Salma Tablet"},
    )
    assert login_a2.status_code == 200
    sess_a2_id = login_a2.json()["session"]["id"]
    tok_a2 = client_a2.cookies.get(SESSION_COOKIE)

    reg_b = client_b.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "Other Patient",
            "email": "other@example.invalid",
            "password": "synthetic-other-pass-1",
            "accept_terms": True,
        },
    )
    assert reg_b.status_code == 201
    sess_b_id = reg_b.json()["session"]["id"]

    # Deleting foreign session returns indistinguishable 404 (same as nonexistent UUID).
    foreign_del = identity_client.delete(f"/api/v1/me/sessions/{sess_b_id}", headers=_headers(csrf_a1))
    missing_del = identity_client.delete(
        "/api/v1/me/sessions/00000000-0000-4000-8000-000000000099", headers=_headers(csrf_a1)
    )
    assert foreign_del.status_code == missing_del.status_code == 404
    assert foreign_del.json()["error"] == missing_del.json()["error"]
    assert client_b.get("/api/v1/me").status_code == 200

    # Deleting own second device succeeds (204) and invalidates device 2 immediately on replica.
    own_del = identity_client.delete(f"/api/v1/me/sessions/{sess_a2_id}", headers=_headers(csrf_a1))
    assert own_del.status_code == 204
    assert client_a2.get("/api/v1/me").status_code == 401
    with migrated_identity.replica.begin() as replica_db:
        assert resolve_session(replica_db, tok_a2, touch=False) is None

    # Password change rotates current session and revokes other devices.
    relogin_a2 = client_a2.post(
        "/api/v1/auth/login",
        headers=_headers(),
        json={"email": "salma@example.invalid", "password": "synthetic-salma-pass-1"},
    )
    assert relogin_a2.status_code == 200
    old_tok_a1 = identity_client.cookies.get(SESSION_COOKIE)

    pw_change = identity_client.post(
        "/api/v1/me/password",
        headers=_headers(csrf_a1),
        json={"current_password": "synthetic-salma-pass-1", "new_password": "synthetic-salma-pass-2"},
    )
    assert pw_change.status_code == 200
    assert pw_change.json()["session"]["id"] != sess_a1_id
    assert identity_client.cookies.get(SESSION_COOKIE) != old_tok_a1
    assert identity_client.get("/api/v1/me").status_code == 200
    assert client_a2.get("/api/v1/me").status_code == 401
