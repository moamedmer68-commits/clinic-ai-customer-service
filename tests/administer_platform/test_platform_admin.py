from importlib import import_module
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.run_clinic_shift.conftest import set_session_mfa
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic


HEAD = "018_administer_platform"
PREFIX = "/admin/platform"


def test_default_off(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.delenv("PLATFORM_ADMIN_ENABLED", raising=False)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/admin/platform/overview").status_code == 404


def test_migration_security_and_reversibility(identity_postgres):
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert len(script.get_heads()) == 1
    predecessor = script.get_revision(HEAD).down_revision
    migrate(identity_postgres, "upgrade", HEAD)
    with identity_postgres.runtime.begin() as db:
        for table in import_module(f"migrations.versions.{HEAD}").TABLES:
            assert db.execute(text(
                "SELECT relrowsecurity, relforcerowsecurity, has_table_privilege(oid, 'SELECT') "
                "FROM pg_class WHERE oid = to_regclass(:table)"
            ), {"table": table}).one() == (True, True, False)
    migrate(identity_postgres, "downgrade", predecessor)
    migrate(identity_postgres, "upgrade", HEAD)
    with identity_postgres.runtime.begin() as db:
        db.execute(text("SELECT platform_admin_denial('read', 'unauthorized', 'test-020')"))
    with pytest.raises(DBAPIError), identity_postgres.writer.begin() as db:
        db.execute(text("UPDATE platform_admin_audit SET reason_code = 'unavailable'"))
    with pytest.raises(RuntimeError, match="Preserve Feature 020"):
        migrate(identity_postgres, "downgrade", predecessor)


@pytest.fixture
def admin(monkeypatch, request):
    monkeypatch.setenv("PLATFORM_ADMIN_ENABLED", "true")
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "head")
    clinic, _ = _setup_approved_clinic(env, "founder", "decision-fixture", "عيادة", "Decision clinic", "main")
    return env, clinic


def test_independent_review_mfa_replay_and_rollback(admin):
    env, clinic = admin
    mutation = f"{PREFIX}/clinics/{clinic}/decisions"
    owner = env.call("GET", PREFIX + "/clinics", "founder")
    assert owner.status_code in (401, 403) and clinic not in owner.text
    clinics = env.call("GET", PREFIX + "/clinics", "super_admin")
    assert clinics.status_code == 200, clinics.text
    revision = clinics.json()["items"][0]["policy_version"]

    proposal = env.call("POST", mutation, "super_admin", key="suspend-020", headers={"If-Match": f'"{revision}"'},
                        data={"action": "suspend", "reason_code": "policy"})
    assert proposal.status_code == 200, proposal.text
    proposal = proposal.json()
    decision = f"{PREFIX}/decisions/{proposal['id']}"
    made = env.call("POST", decision, "super_admin", data={"decision": "apply"}, headers={"If-Match": '"1"'})
    assert made.status_code == 403 and made.json()["error"]["code"] == "self_approval_forbidden"
    set_session_mfa(env, "affiliated_admin", fresh=False)
    stale_mfa = env.call("POST", decision, "affiliated_admin", data={"decision": "apply"}, headers={"If-Match": '"1"'})
    assert stale_mfa.status_code == 403 and stale_mfa.json()["error"]["code"] == "mfa_required"
    set_session_mfa(env, "affiliated_admin", fresh=True)
    for _ in range(2):
        checked = env.call("POST", decision, "affiliated_admin", key="review-020",
                           data={"decision": "apply"}, headers={"If-Match": '"1"'})
        assert checked.status_code == 200, checked.text
        assert checked.json()["state"] == "applied"
        assert checked.json()["after_status"] == "suspended"
        assert checked.json()["maker_id"] != checked.json()["checker_id"]

    rollback = env.call("POST", mutation, "affiliated_admin", data={"action": "rollback",
                        "reason_code": "rollback", "rollback_of": proposal["id"]},
                        headers={"If-Match": f'"{checked.json()["after_revision"]}"'})
    assert rollback.status_code == 200, rollback.text
    restored = env.call("POST", f"{PREFIX}/decisions/{rollback.json()['id']}", "super_admin",
                        data={"decision": "apply"}, headers={"If-Match": '"1"'})
    assert restored.status_code == 200, restored.text
    assert restored.json()["after_status"] == "active"
    assert restored.json()["after_revision"] > checked.json()["after_revision"]


def test_platform_stop_wins_and_branding_accepts_only_presets(admin):
    env, clinic = admin

    def proposed(path, action, revision):
        response = env.call("POST", path, "super_admin", headers={"If-Match": f'"{revision}"'},
                            data={"action": action, "reason_code": "policy"})
        assert response.status_code == 200, response.text
        return response.json()["id"]

    def apply(proposal):
        return env.call("POST", f"{PREFIX}/decisions/{proposal}", "affiliated_admin",
                        data={"decision": "apply"}, headers={"If-Match": '"1"'})

    clinic_scope = f"{PREFIX}/clinics/{clinic}/decisions"
    local = apply(proposed(clinic_scope, "disable_publication", 1))
    assert local.status_code == 200, local.text
    global_stop = apply(proposed(f"{PREFIX}/settings/decisions", "disable_publication", 1))
    assert global_stop.status_code == 200, global_stop.text
    override = apply(proposed(clinic_scope, "enable_publication", local.json()["after_revision"]))
    assert override.status_code == 409, override.text

    with env.db.writer.connect() as db:
        version = db.scalar(text("SELECT version FROM clinics WHERE id = :clinic"), {"clinic": clinic})
    set_session_mfa(env, "founder", fresh=True)
    path = f"/clinics/{clinic}/branding"
    headers = {"If-Match": f'"{version}"'}
    rejected = env.call("PATCH", path, "founder", data={"theme": "#eee"}, headers=headers)
    assert rejected.status_code == 422
    accepted = env.call("PATCH", path, "founder", data={"theme": "navy"}, headers=headers)
    assert accepted.status_code == 200, accepted.text
    with env.db.writer.connect() as db:
        visible = db.scalar(text("SELECT directory_is_clinic_published(:clinic, now())"), {"clinic": clinic})
        assert visible is False


def test_audit_export_is_session_bound_single_use_and_rechecks_authority(admin):
    env, _ = admin
    health = env.call("GET", f"{PREFIX}/health", "super_admin")
    assert health.status_code == 200 and health.json()["items"], health.text
    audited = env.call("GET", f"{PREFIX}/audit", "super_admin")
    assert audited.status_code == 200, audited.text
    path = f"{PREFIX}/audit/exports"
    ready = env.call("POST", path, "super_admin", data={"purpose": "compliance_review"}, key="test-audit-export")
    assert ready.status_code == 200 and ready.json()["status"] == "ready", ready.text
    export = path + "/" + ready.json()["id"] + "/download"
    assert env.call("POST", export, "affiliated_admin").status_code == 404
    set_session_mfa(env, "super_admin", fresh=False)
    assert env.call("POST", export, "super_admin").status_code == 403
    set_session_mfa(env, "super_admin", fresh=True)
    downloaded = env.call("POST", export, "super_admin")
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.json()["items"]
    for row in downloaded.json()["items"]:
        assert set(row) == {"id", "actor_id", "decision_id", "action", "result", "created_at"}
    assert env.call("POST", export, "super_admin").status_code == 410

    another = env.call("POST", path, "super_admin", data={"purpose": "decision_review"})
    assert another.status_code == 200, another.text
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET revoked_at = now() WHERE user_id = :user AND clinic_id IS NULL"),
                   {"user": env.actors["super_admin"].id})
    assert env.call("POST", path + "/" + another.json()["id"] + "/download", "super_admin").status_code == 403
