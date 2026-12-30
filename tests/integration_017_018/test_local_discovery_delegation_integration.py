"""Combined 017 (local discovery) + 018 (delegate patient access & favorites) integration tests."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from main import create_app
from tests.delegate_patient_access.conftest import (
    delegated_book_payload,
    delegation_env,  # noqa: F401
    patient_id_for,
    seed_evidence_file,
)
from tests.reserve_and_move_visits.conftest import fetch_slots
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate  # noqa: F401


def test_combined_linear_migration_roundtrip_016_015_014(identity_postgres):
    pg = identity_postgres
    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert len(script.get_heads()) == 1
    assert "016_delegate_patient_access" in {rev.revision for rev in script.walk_revisions()}
    assert script.get_revision("016_delegate_patient_access").down_revision == "015_extend_local_discovery"
    assert script.get_revision("015_extend_local_discovery").down_revision == "014_reconcile_clinic_payments"

    migrate(pg, "upgrade", "016_delegate_patient_access")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "016_delegate_patient_access"
    migrate(pg, "downgrade", "015_extend_local_discovery")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "015_extend_local_discovery"
        assert db.scalar(text("SELECT to_regclass('patient_delegations')")) is None
        assert db.scalar(text("SELECT to_regclass('favorites')")) is None
        assert db.scalar(text("SELECT to_regclass('branch_insurance') IS NOT NULL"))
        assert db.scalar(text("SELECT to_regclass('insurance_providers') IS NOT NULL"))
    migrate(pg, "downgrade", "014_reconcile_clinic_payments")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "014_reconcile_clinic_payments"
        assert db.scalar(text("SELECT to_regclass('branch_insurance')")) is None
        assert db.scalar(text("SELECT to_regclass('insurance_providers')")) is None
    migrate(pg, "upgrade", "016_delegate_patient_access")


def test_combined_local_discovery_favorite_and_delegated_booking_with_revocation(monkeypatch, request):
    monkeypatch.setenv("LOCAL_DISCOVERY_ENABLED", "true")
    env, branches, day1, _day2 = request.getfixturevalue("delegation_env")
    assert env.app.state.local_discovery is not None
    assert env.app.state.delegated_access is not None

    alpha = branches[0]
    today_cairo = datetime.now(ZoneInfo("Africa/Cairo")).date()

    # 1. Feature 017: seed approved insurer, attach approved coordinates and active branch insurance on alpha.
    with env.db.writer.begin() as db:
        db.execute(text("""
            INSERT INTO insurance_providers (code, name_ar, name_en, active)
            VALUES ('axa-eg', 'أكسا مصر', 'AXA Egypt', true)
            ON CONFLICT (code) DO NOTHING
        """))
        branch_ver = db.scalar(text("SELECT version FROM branches WHERE id = :bid"), {"bid": alpha["branch"]})
    coords = env.call(
        "POST", f"/clinics/{alpha['clinic']}/branches/{alpha['branch']}/coordinates", "founder",
        data={"lat": 30.0561, "lon": 31.3301},
        headers={"If-Match": f'"{branch_ver}"'},
    )
    assert coords.status_code == 200, coords.text
    ins = env.call(
        "POST", f"/clinics/{alpha['clinic']}/branches/{alpha['branch']}/insurance", "founder",
        data={
            "provider_code": "axa-eg",
            "valid_from": (today_cairo - timedelta(days=5)).isoformat(),
            "valid_until": (today_cairo + timedelta(days=30)).isoformat(),
            "terms": "Outpatient consultation accepted at branch desk.",
        },
    )
    assert ins.status_code in (200, 201), ins.text

    # 2. Anonymous visitor uses Feature 017 nearby search (ephemeral coordinates) and insurance filter.
    nearby = env.call(
        "POST", "/directory/nearby", None,
        data={"location_consent": True, "lat": 30.0565, "lon": 31.3305, "radius_km": 10, "insurance_code": "axa-eg"},
    )
    assert nearby.status_code == 200, nearby.text
    nearby_body = nearby.json()
    assert nearby_body["location_retained"] is False
    assert nearby_body["ratings_available"] is False
    discovered_ids = {item["doctor_id"] for item in nearby_body["items"]}
    assert alpha["doctor_id"] in discovered_ids

    # 3. Beneficiary saves the discovered doctor as a Feature 018 favorite (invisible to delegate).
    fav = env.call("PUT", f"/me/favorites/{alpha['doctor_id']}", "beneficiary")
    assert fav.status_code in (200, 201), fav.text
    assert [d["doctor_id"] for d in env.call("GET", "/me/favorites", "beneficiary").json()["items"]] == [alpha["doctor_id"]]
    assert env.call("GET", "/me/favorites", "delegate").json()["items"] == []

    # 4. Beneficiary requests delegation, independent reviewer approves, delegate books the discovered doctor.
    now = datetime.now(timezone.utc)
    ev_id = seed_evidence_file(env, "beneficiary")
    req = env.call("POST", "/me/delegations", "beneficiary", data={
        "delegate_user_id": str(env.actors["delegate"].id),
        "authority": "caregiver",
        "rights": ["view", "book"],
        "evidence_file_id": ev_id,
        "valid_from": (now - timedelta(minutes=5)).isoformat(),
        "expires_at": (now + timedelta(days=7)).isoformat(),
    })
    assert req.status_code == 201, req.text
    del_id = req.json()["delegation"]["id"]
    approved = env.call(
        "POST", f"/admin/delegations/{del_id}/decision", "super_admin",
        data={"decision": "approve", "reason_code": "verified_evidence"},
        headers={"If-Match": '"1"'},
    )
    assert approved.status_code == 200, approved.text

    slot = fetch_slots(env, alpha, day1)[0]
    ben_pid = patient_id_for(env, "beneficiary")
    booked = env.call(
        "POST", alpha["path"] + "/delegated-appointments", "delegate",
        data=delegated_book_payload(alpha, slot, delegation_id=del_id, beneficiary_patient_id=ben_pid),
        headers={"Idempotency-Key": "combo-017-018-book"},
    )
    assert booked.status_code == 201, booked.text
    appt_id = booked.json()["receipt"]["id"]

    # 5. Beneficiary revokes delegation -> delegate immediately denied (404), beneficiary keeps visit & favorite,
    #    and Feature 017 local discovery continues working undisturbed.
    revoked = env.call("DELETE", f"/me/delegations/{del_id}", "beneficiary")
    assert revoked.status_code in (200, 204), revoked.text
    assert env.call("GET", f"/me/delegations/{del_id}/appointments/{appt_id}", "delegate").status_code == 404
    assert any(a["id"] == appt_id for a in env.call("GET", "/me/appointments?bucket=upcoming", "beneficiary").json()["items"])
    assert [d["doctor_id"] for d in env.call("GET", "/me/favorites", "beneficiary").json()["items"]] == [alpha["doctor_id"]]

    still_ok = env.call("GET", "/directory/insurers", None)
    assert still_ok.status_code == 200 and any(p["code"] == "axa-eg" for p in still_ok.json()["items"])

    # 6. Guarded downgrade refuses removal while committed 018 evidence exists.
    with pytest.raises(RuntimeError, match="Preserve Feature 018"):
        migrate(env.db, "downgrade", "015_extend_local_discovery")


def test_default_off_isolates_017_and_018_routes(monkeypatch):
    monkeypatch.delenv("LOCAL_DISCOVERY_ENABLED", raising=False)
    monkeypatch.delenv("DELEGATED_ACCESS_ENABLED", raising=False)
    monkeypatch.delenv("PATIENT_FAVORITES_ENABLED", raising=False)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/directory/insurers").status_code == 404
        assert client.get("/api/v1/me/delegations").status_code == 404
        assert client.get("/api/v1/me/favorites").status_code == 404
