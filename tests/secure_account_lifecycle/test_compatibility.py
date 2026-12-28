"""Compatibility and OpenAPI contract verification tests for Feature 003 (T030)."""

from __future__ import annotations

from pathlib import Path
import re

from fastapi.testclient import TestClient


EXPECTED_003_PATHS = {
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/auth/logout",
    "/api/v1/auth/reset/request",
    "/api/v1/auth/reset/confirm",
    "/api/v1/auth/mfa/enrol",
    "/api/v1/auth/mfa/verify",
    "/api/v1/auth/mfa/recover",
    "/api/v1/auth/elevated/verify",
    "/api/v1/me",
    "/api/v1/me/password",
    "/api/v1/me/sessions",
    "/api/v1/me/sessions/{session_id}",
    "/api/v1/me/factors/{factor_id}",
}


def test_flag_off_hides_all_feature_003_routes_and_preserves_legacy(identity_client, monkeypatch):
    from main import create_app

    enabled_schema = identity_client.app.openapi()
    monkeypatch.delenv("ACCOUNT_LIFECYCLE_ENABLED")
    with TestClient(create_app()) as off_client:
        disabled_schema = off_client.app.openapi()
        for path in ("/api/v1/me", "/api/v1/me/sessions"):
            assert off_client.get(path).status_code == 404
        assert off_client.post("/api/v1/auth/register", json={}).status_code == 404

    additions = enabled_schema["paths"].keys() - disabled_schema["paths"].keys()
    assert additions == EXPECTED_003_PATHS
    assert all(enabled_schema["paths"][p] == op for p, op in disabled_schema["paths"].items())

    # Legacy routes stay intact while Feature 003 flag is on.
    legacy_reg = identity_client.post(
        "/patients/register",
        json={
            "full_name": "Legacy Compat Patient",
            "email": "legacy-compat@example.invalid",
            "password": "legacy-compat-password-1",
        },
    )
    assert legacy_reg.status_code == 201


def test_openapi_contract_document_matches_mounted_paths(identity_client):
    spec_path = (
        Path(__file__).resolve().parents[2]
        / "specs"
        / "003-secure-account-lifecycle"
        / "contracts"
        / "account-lifecycle.openapi.yml"
    )
    spec_text = spec_path.read_text(encoding="utf-8")
    documented_paths = set(re.findall(r"^  (/api/v1/[^\s:]+):$", spec_text, re.M))
    assert documented_paths == EXPECTED_003_PATHS
    mounted_paths = set(identity_client.app.openapi()["paths"].keys())
    assert EXPECTED_003_PATHS.issubset(mounted_paths)
