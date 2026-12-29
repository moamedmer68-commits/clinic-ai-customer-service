import logging
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.messaging.routes import QueueUpdatesAccessFilter
from main import create_app
from tests.deliver_queue_updates.conftest import migrate


def test_queue_tables_are_forced_and_disposable_rollback_is_linear(identity_postgres):
    pg = identity_postgres
    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert len(script.get_heads()) == 1
    rev = script.get_revision("013_deliver_queue_updates")
    assert rev is not None and rev.down_revision == "012_ground_clinic_reception"

    migrate(pg, "upgrade", "013_deliver_queue_updates")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "013_deliver_queue_updates"
    with pg.runtime.begin() as db:
        assert db.execute(text("""
            SELECT relname, relrowsecurity, relforcerowsecurity, has_table_privilege(oid, 'SELECT')
            FROM pg_class
            WHERE relnamespace = current_schema()::regnamespace
              AND relname IN (
                  'waiting_lists', 'notification_preferences', 'queue_update_audit',
                  'queue_update_receipts', 'inbox_events', 'queue_stream_events'
              )
            ORDER BY relname
        """)).all() == [(name, True, True, False) for name in (
            "inbox_events", "notification_preferences", "queue_stream_events",
            "queue_update_audit", "queue_update_receipts", "waiting_lists",
        )]
    migrate(pg, "downgrade", "012_ground_clinic_reception")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT to_regclass('waiting_lists')")) is None
        assert db.scalar(text("SELECT to_regclass('notification_preferences')")) is None
        assert db.scalar(text("SELECT to_regclass('queue_update_audit')")) is None
        assert db.scalar(text("SELECT to_regclass('queue_update_receipts')")) is None
        assert db.scalar(text("SELECT to_regclass('inbox_events')")) is None
        assert db.scalar(text("SELECT to_regclass('queue_stream_events')")) is None
        assert db.scalar(text("SELECT to_regclass('queue_entries') IS NOT NULL"))
        assert db.scalar(text("SELECT to_regclass('notifications') IS NOT NULL"))
    migrate(pg, "upgrade", "013_deliver_queue_updates")


def test_default_off_omits_routes_and_access_log_redacts_targets(monkeypatch):
    monkeypatch.delenv("QUEUE_UPDATES_ENABLED", raising=False)
    app = create_app()
    with TestClient(app) as client:
        for path in (
            "/api/v1/me/queue/CD-TEST0001",
            "/api/v1/me/notification-preferences",
            "/api/v1/me/notifications",
            "/api/v1/clinics/10000000-0000-0000-0000-000000000001/branches/20000000-0000-0000-0000-000000000002/waitlist",
            "/api/v1/clinics/10000000-0000-0000-0000-000000000001/branches/20000000-0000-0000-0000-000000000002/queue/events",
        ):
            assert client.get(path).status_code == 404

    filt = QueueUpdatesAccessFilter()
    for sensitive in (
        "/api/v1/me/queue/CD-SECRET99?lang=ar-EG",
        "/api/v1/clinics/10000000-0000-0000-0000-000000000001/branches/20000000-0000-0000-0000-000000000002/waitlist",
        "/api/v1/me/notifications/40000000-0000-0000-0000-000000000004/read",
    ):
        record = logging.LogRecord(
            "uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
            ("127.0.0.1", "GET", sensitive, "1.1", 200), None,
        )
        assert filt.filter(record) is True
        assert record.args[2] == "/api/v1/[queue-update]"
