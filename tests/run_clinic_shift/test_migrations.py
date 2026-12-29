"""Migration 010_run_clinic_shift, forced RLS, default-off omission, log redaction and guarded downgrade."""

from __future__ import annotations

import logging
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.operations.routes import ClinicShiftAccessFilter
from main import create_app
from tests.run_clinic_shift.conftest import migrate


TABLES = (
    "queue_entries",
    "invoices",
    "payments",
    "cash_expenses",
    "reconciliations",
)


def test_single_alembic_head_and_coordinated_constraints():
    cfg = Config()
    cfg.set_main_option("script_location", "migrations")
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    assert "010_run_clinic_shift" in {rev.revision for rev in script.walk_revisions()}
    assert script.get_revision("010_run_clinic_shift").down_revision == "009_fulfil_privacy_rights"
    assert script.get_revision("009_fulfil_privacy_rights").down_revision == "008_manage_patient_visits"

    # Verify parallel-011 coordination guards exist in both upgrade and downgrade SQL.
    up_sql = Path("migrations/versions/010_run_clinic_shift.sql").read_text(encoding="utf-8")
    down_sql = Path("migrations/versions/010_run_clinic_shift_downgrade.sql").read_text(encoding="utf-8")
    for sql in (up_sql, down_sql):
        assert "privacy_requests" in sql
        assert "'privacy_request_create'" in sql
        assert "'privacy_tombstone_replay'" in sql
        assert "'erasure_tombstone'" in sql
    assert "'shift_close_approve'" in up_sql
    assert "'cash_expense'" in up_sql


def test_forced_rls_runtime_denial_and_guarded_downgrade(identity_postgres):
    migrate(identity_postgres, "upgrade", "010_run_clinic_shift")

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

    # Non-owner runtime role must have ZERO direct SELECT privileges on any 012 table.
    for table in TABLES:
        with pytest.raises(DBAPIError):
            with identity_postgres.runtime.begin() as db:
                db.execute(text(f"SELECT count(*) FROM {table}"))

    # Clean empty round-trip: 010 -> 009 -> 008 -> 010
    migrate(identity_postgres, "downgrade", "009_fulfil_privacy_rights")
    with identity_postgres.writer.begin() as db:
        for table in TABLES:
            assert db.scalar(text("SELECT to_regclass(:t)"), {"t": table}) is None
        assert db.scalar(text("SELECT to_regclass('privacy_requests')")) is not None
    migrate(identity_postgres, "downgrade", "008_manage_patient_visits")
    with identity_postgres.writer.begin() as db:
        assert db.scalar(text("SELECT to_regclass('privacy_requests')")) is None
    migrate(identity_postgres, "upgrade", "010_run_clinic_shift")

    # Guarded downgrade refuses when 012 audit evidence exists.
    with identity_postgres.writer.begin() as db:
        db.execute(
            text(
                "INSERT INTO audit_logs (request_id, action, resource_type, result, reason_code) "
                "VALUES ('req-012-guard', 'shift_close_read', 'reconciliation', 'deny', 'unauthorized')"
            )
        )
    with pytest.raises(RuntimeError, match="clinic shift"):
        migrate(identity_postgres, "downgrade", "008_manage_patient_visits")


def test_default_off_omission_and_access_log_redaction(monkeypatch):
    monkeypatch.delenv("CLINIC_SHIFT_ENABLED", raising=False)
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")

    app = create_app()
    c, b = uuid4(), uuid4()
    with TestClient(app) as client:
        assert app.state.clinic_shift is None
        # GET on booking-shared paths returns 405 (only 009 POST exists); 012-only paths return 404.
        for path, expected in (
            (f"/api/v1/clinics/{c}/branches/{b}/appointments", 405),
            (f"/api/v1/clinics/{c}/branches/{b}/patients?q=01001234567", 405),
            (f"/api/v1/clinics/{c}/branches/{b}/queue", 404),
            (f"/api/v1/clinics/{c}/branches/{b}/invoices", 404),
            (f"/api/v1/clinics/{c}/branches/{b}/close", 404),
        ):
            res = client.get(path)
            assert res.status_code == expected, (path, res.status_code)

    # Access log filter redacts clinic, branch, resource IDs and sensitive query parameters.
    filt = ClinicShiftAccessFilter()
    cases = [
        (
            f"/api/v1/clinics/{c}/branches/{b}/patients?q=Ahmed&phone=01005551234",
            "/api/v1/clinics/{id}/branches/{id}/patients",
        ),
        (
            f"/api/v1/clinics/{c}/branches/{b}/appointments/{uuid4()}/transition",
            "/api/v1/clinics/{id}/branches/{id}/appointments/{id}/transition",
        ),
        (
            f"/api/v1/clinics/{c}/branches/{b}/receipts/{uuid4()}",
            "/api/v1/clinics/{id}/branches/{id}/receipts/{id}",
        ),
        (
            f"/api/v1/clinics/{c}/branches/{b}/close/{uuid4()}/approve",
            "/api/v1/clinics/{id}/branches/{id}/close/{id}/approve",
        ),
    ]
    for raw_path, expected in cases:
        rec = logging.LogRecord(
            name="uvicorn.access",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg='%s - "%s %s HTTP/%s" %s',
            args=("127.0.0.1:1234", "GET", raw_path, "1.1", 200),
            exc_info=None,
        )
        assert filt.filter(rec) is True
        assert rec.args[2] == expected
        assert "01005551234" not in str(rec.args)
        assert "Ahmed" not in str(rec.args)
