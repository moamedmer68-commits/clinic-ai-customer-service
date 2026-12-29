from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from main import create_app
from tests.reconcile_clinic_payments.conftest import migrate


HEAD = "014_reconcile_clinic_payments"
PREVIOUS = (
    "013_deliver_queue_updates"
    if Path("migrations/versions/013_deliver_queue_updates.py").exists()
    else "012_ground_clinic_reception"
)


def test_linear_head():
    config = Config()
    config.set_main_option("script_location", "migrations")
    graph = ScriptDirectory.from_config(config)
    assert graph.get_heads() == [HEAD]
    assert graph.get_revision(HEAD).down_revision == PREVIOUS


def test_empty_roundtrip_and_restricted_runtime(identity_postgres):
    migrate(identity_postgres, "upgrade", HEAD)
    for name in ("checkout_sessions", "billing_inbox_events", "billing_refunds", "billing_audit"):
        with identity_postgres.writer.begin() as db:
            assert db.execute(text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = to_regclass(:name)"
            ), {"name": name}).one() == (True, True)
        with pytest.raises(DBAPIError), identity_postgres.runtime.begin() as db:
            db.execute(text(f"SELECT 1 FROM {name}"))
    migrate(identity_postgres, "downgrade", PREVIOUS)
    with identity_postgres.writer.begin() as db:
        assert db.scalar(text("SELECT to_regclass('checkout_sessions')")) is None
    migrate(identity_postgres, "upgrade", HEAD)


def test_downgrade_refuses_non_empty_evidence(identity_postgres):
    migrate(identity_postgres, "upgrade", HEAD)
    with identity_postgres.runtime.begin() as db:
        db.execute(text("SELECT billing_record_denial('callback', 'invalid_event', 'req-guard-016')"))
    with pytest.raises(RuntimeError, match="Preserve sandbox payment and audit evidence"):
        migrate(identity_postgres, "downgrade", PREVIOUS)


def test_routes_default_off(monkeypatch):
    monkeypatch.delenv("SANDBOX_PAYMENTS_ENABLED", raising=False)
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/v1/me/payments").status_code == 404
        assert client.post("/api/v1/callbacks/payments/sandbox", json={}).status_code == 404
        assert client.get("/api/v1/admin/payments").status_code == 404
