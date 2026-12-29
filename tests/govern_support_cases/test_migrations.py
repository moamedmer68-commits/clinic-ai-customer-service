"""Migration 011_govern_support_cases, forced RLS, default-off omission, log redaction and guarded downgrade."""

from __future__ import annotations

import logging
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.support_governance.routes import SupportGovernanceAccessFilter
from main import create_app
from tests.govern_support_cases.conftest import migrate


TABLES = (
    "support_grants",
    "notifications",
    "support_routing_configs",
)


def test_single_alembic_head_and_coordinated_013_014_contract():
    cfg = Config()
    cfg.set_main_option("script_location", "migrations")
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    assert "011_govern_support_cases" in {rev.revision for rev in script.walk_revisions()}
    assert script.get_revision("011_govern_support_cases").down_revision == "010_run_clinic_shift"

    up_sql = Path("migrations/versions/011_govern_support_cases.sql").read_text(encoding="utf-8")
    down_sql = Path("migrations/versions/011_govern_support_cases_downgrade.sql").read_text(encoding="utf-8")
    for op in (
        "'support_case_create'",
        "'support_case_update'",
        "'support_case_reply'",
        "'support_case_escalate'",
        "'support_grant_create'",
        "'support_grant_revoke'",
        "'support_alert_ack'",
        "'support_flag_update'",
    ):
        assert op in up_sql
    for action in (
        "'support_case_create'",
        "'support_case_read'",
        "'support_case_update'",
        "'support_case_reply'",
        "'support_case_escalate'",
        "'support_grant_create'",
        "'support_grant_read'",
        "'support_grant_revoke'",
        "'support_activity_read'",
        "'support_inbox_read'",
        "'support_inbox_ack'",
        "'support_overview_read'",
        "'support_flag_update'",
        "'support_health_read'",
    ):
        assert action in up_sql
    for res in ("'support_grant'", "'notification'", "'feature_flag'", "'operational_alert'"):
        assert res in up_sql
    assert "'shift_close_approve'" in down_sql
    assert "'privacy_tombstone_replay'" in down_sql


def test_forced_rls_runtime_denial_and_guarded_downgrade(identity_postgres):
    migrate(identity_postgres, "upgrade", "011_govern_support_cases")

    with identity_postgres.writer.begin() as db:
        for table in TABLES:
            row = db.execute(
                text(
                    "SELECT relrowsecurity, relforcerowsecurity "
                    "FROM pg_class WHERE oid = to_regclass(:t)"
                ),
                {"t": table},
            ).one()
            assert row.relrowsecurity is True, table
            assert row.relforcerowsecurity is True, table

    # Non-owner runtime role must have ZERO direct SELECT privileges on any 013 table.
    for table in TABLES:
        with pytest.raises(DBAPIError):
            with identity_postgres.runtime.begin() as db:
                db.execute(text(f"SELECT count(*) FROM {table}"))

    # Clean empty round-trip: 011 -> 010 -> 011
    migrate(identity_postgres, "downgrade", "010_run_clinic_shift")
    with identity_postgres.writer.begin() as db:
        for table in TABLES:
            assert db.scalar(text("SELECT to_regclass(:t)"), {"t": table}) is None
        # Existing 008 support_tickets remains intact
        assert db.scalar(text("SELECT to_regclass('support_tickets')")) is not None
    migrate(identity_postgres, "upgrade", "011_govern_support_cases")

    # Guarded downgrade refuses when 013 audit evidence exists.
    with identity_postgres.writer.begin() as db:
        db.execute(
            text(
                "INSERT INTO audit_logs (request_id, action, resource_type, result, reason_code) "
                "VALUES ('req-013-guard', 'support_case_read', 'support_grant', 'deny', 'unauthorized')"
            )
        )
    with pytest.raises(RuntimeError, match="support governance audit logs"):
        migrate(identity_postgres, "downgrade", "010_run_clinic_shift")


def test_default_off_omits_support_governance_routes(monkeypatch):
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.delenv("SUPPORT_GOVERNANCE_ENABLED", raising=False)

    app = create_app()
    paths = {route.path for route in app.routes}
    assert "/api/v1/support/cases" not in paths
    assert "/api/v1/support/cases/{case_id}" not in paths
    assert "/api/v1/support/grants/{grant_id}/revoke" not in paths
    assert "/api/v1/admin/overview" not in paths
    assert "/api/v1/admin/health" not in paths
    assert "/api/v1/admin/settings/flags" not in paths
    assert "/api/v1/admin/audit" not in paths
    assert "/api/v1/admin/users" not in paths


def test_support_governance_access_log_redacts_ids_and_queries():
    cid, bid, tid, gid, aid = str(uuid4()), str(uuid4()), str(uuid4()), str(uuid4()), str(uuid4())
    samples = [
        (f"/api/v1/support/cases/{tid}?secret=1", "/api/v1/support/cases/{id}"),
        (f"/api/v1/support/cases/{tid}/replies?token=abc", "/api/v1/support/cases/{id}/replies"),
        (f"/api/v1/support/cases/{tid}/access", "/api/v1/support/cases/{id}/access"),
        (f"/api/v1/support/grants/{gid}/revoke", "/api/v1/support/grants/{id}/revoke"),
        (f"/api/v1/clinics/{cid}/branches/{bid}/handoffs?x=1", "/api/v1/clinics/{id}/branches/{id}/handoffs"),
        (f"/api/v1/clinics/{cid}/branches/{bid}/alerts/{aid}/ack", "/api/v1/clinics/{id}/branches/{id}/alerts/{id}/ack"),
        (f"/api/v1/clinics/{cid}/audit?actor_id={tid}", "/api/v1/clinics/{id}/audit"),
        (f"/api/v1/admin/users?q=secret-email", "/api/v1/admin/users"),
        (f"/api/v1/admin/audit?ticket_id={tid}", "/api/v1/admin/audit"),
    ]
    flt = SupportGovernanceAccessFilter()
    for raw, expected in samples:
        rec = logging.LogRecord(
            "uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
            ("127.0.0.1", "GET", raw, "1.1", 200), None,
        )
        assert flt.filter(rec)
        assert rec.args[2] == expected
        for leak in (cid, bid, tid, gid, aid, "secret", "token=abc"):
            assert leak not in rec.getMessage()
