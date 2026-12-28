from sqlalchemy import inspect, text

from tests.tenancy.conftest import migrate


def test_empty_upgrade_and_downgrade(directory_postgres):
    target = directory_postgres
    migrate(target, "upgrade", "001_workplace_directory")
    with target.migration.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "001_workplace_directory"
        assert db.scalar(text(
            "SELECT count(*) FROM pg_class WHERE relnamespace = current_schema()::regnamespace "
            "AND relforcerowsecurity"
        )) == 6
    migrate(target, "downgrade", "base")
    with target.migration.connect() as db:
        assert inspect(db).get_table_names(schema=target.schema) == ["alembic_version"]


def test_seeded_recovery_keeps_legacy_tables(directory):
    target = directory.postgres
    with target.migration.connect() as db:
        before = db.execute(text("SELECT id, username FROM staff_accounts ORDER BY id")).all()
        assert len(before) == 5
        assert db.scalar(text("SELECT count(*) FROM clinics")) == 10
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE action = 'grant'")) == 4
    migrate(target, "downgrade", "base")
    migrate(target, "upgrade", "head")
    with target.migration.connect() as db:
        assert db.execute(text("SELECT id, username FROM staff_accounts ORDER BY id")).all() == before
        assert db.scalar(text("SELECT count(*) FROM clinics")) == 0
