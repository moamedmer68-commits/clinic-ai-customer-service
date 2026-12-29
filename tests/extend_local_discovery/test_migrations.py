"""Migration, forced RLS, guarded downgrade, default-off, and access-log redaction tests for Feature 017."""

import logging
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.local_discovery.routes import LocalDiscoveryAccessFilter
from main import create_app
from tests.secure_account_lifecycle.conftest import migrate


def test_local_discovery_rls_guarded_downgrade_and_linear_round_trip(identity_postgres):
    pg = identity_postgres
    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert len(script.get_heads()) == 1
    rev = script.get_revision("015_extend_local_discovery")
    assert rev is not None and rev.down_revision == "014_reconcile_clinic_payments"

    migrate(pg, "upgrade", "015_extend_local_discovery")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "015_extend_local_discovery"
        # Verify branches coordinate columns and paired check exist.
        cols = db.scalars(text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'branches'
              AND column_name IN ('lat', 'lon')
            ORDER BY column_name
        """)).all()
        assert cols == ["lat", "lon"]

    with pg.runtime.begin() as db:
        assert db.execute(text("""
            SELECT relname, relrowsecurity, relforcerowsecurity, has_table_privilege(oid, 'SELECT')
            FROM pg_class
            WHERE relnamespace = current_schema()::regnamespace
              AND relname IN ('insurance_providers', 'branch_insurance', 'reviews', 'local_discovery_audit')
            ORDER BY relname
        """)).all() == [
            (name, True, True, False)
            for name in ("branch_insurance", "insurance_providers", "local_discovery_audit", "reviews")
        ]

    # Append-only audit refuses UPDATE/DELETE via protect_audit().
    with pg.writer.begin() as db:
        aid = db.scalar(text("""
            INSERT INTO local_discovery_audit (action, result, reason_code, request_id)
            VALUES ('insurers_list', 'allow', 'public_read', 'req-immutable-1')
            RETURNING id
        """))
    with pytest.raises(DBAPIError), pg.writer.begin() as db:
        db.execute(text("UPDATE local_discovery_audit SET reason_code = 'tampered' WHERE id = :id"), {"id": aid})
    with pytest.raises(DBAPIError), pg.writer.begin() as db:
        db.execute(text("DELETE FROM local_discovery_audit WHERE id = :id"), {"id": aid})

    # Guarded downgrade refuses execution whenever any Feature 017 table has rows.
    with pytest.raises(RuntimeError, match="Preserve Feature 017"):
        migrate(pg, "downgrade", "014_reconcile_clinic_payments")

    # On a clean disposable schema with empty 017 tables, round-trip 015 -> 014 -> 015 cleanly.
    with pg.writer.begin() as db:
        db.execute(text("DROP TRIGGER local_discovery_audit_immutable ON local_discovery_audit"))
        db.execute(text("DELETE FROM local_discovery_audit"))
        db.execute(text("""
            CREATE TRIGGER local_discovery_audit_immutable
            BEFORE UPDATE OR DELETE ON local_discovery_audit
            FOR EACH ROW EXECUTE FUNCTION protect_audit()
        """))

    migrate(pg, "downgrade", "014_reconcile_clinic_payments")
    with pg.writer.begin() as db:
        for table in ("insurance_providers", "branch_insurance", "reviews", "local_discovery_audit"):
            assert db.scalar(text(f"SELECT to_regclass('{table}')")) is None
        assert db.scalar(text("SELECT to_regclass('branches') IS NOT NULL"))

    migrate(pg, "upgrade", "015_extend_local_discovery")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "015_extend_local_discovery"


def test_default_off_omits_routes_and_access_log_redacts_coordinates(monkeypatch):
    monkeypatch.delenv("LOCAL_DISCOVERY_ENABLED", raising=False)
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    app = create_app()
    with TestClient(app) as client:
        assert client.post("/api/v1/directory/nearby", json={"location_consent": False}).status_code == 404
        assert client.get("/api/v1/directory/insurers").status_code == 404
        assert client.get("/api/v1/directory/local-doctors").status_code == 404
        assert client.get("/api/v1/directory/doctors/10000000-0000-0000-0000-000000000001/reviews").status_code == 404

    # Even with LOCAL_DISCOVERY_ENABLED=true, missing PROVIDER_DISCOVERY_ENABLED keeps it off.
    monkeypatch.setenv("LOCAL_DISCOVERY_ENABLED", "true")
    monkeypatch.delenv("PROVIDER_DISCOVERY_ENABLED", raising=False)
    app2 = create_app()
    with TestClient(app2) as client2:
        assert client2.get("/api/v1/directory/insurers").status_code == 404

    filt = LocalDiscoveryAccessFilter()
    for sensitive in (
        "/api/v1/directory/nearby?lat=29.9602&lon=31.2569",
        "/api/v1/directory/local-doctors?governorate=cairo&insurance_code=nextcare-eg&visit_date=2026-12-30",
        "/api/v1/directory/insurers",
        "/api/v1/directory/doctors/10000000-0000-0000-0000-000000000001/reviews",
        "/api/v1/clinics/10000000-0000-0000-0000-000000000001/branches/20000000-0000-0000-0000-000000000002/coordinates",
        "/api/v1/clinics/10000000-0000-0000-0000-000000000001/branches/20000000-0000-0000-0000-000000000002/insurance",
    ):
        record = logging.LogRecord(
            "uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
            ("127.0.0.1", "POST", sensitive, "1.1", 200), None,
        )
        assert filt.filter(record) is True
        assert record.args[2] == "/api/v1/[local-discovery]"
        assert "29.9602" not in str(record.args)
        assert "31.2569" not in str(record.args)
