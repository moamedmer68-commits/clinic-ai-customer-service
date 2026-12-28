"""PostgreSQL 16 constraints and rehearsal migration boundaries."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from deployment.rehearsal.database import migrate, set_scope
from deployment.rehearsal.schema import authorize, seed_workspace


def test_upgrade_retry_and_rollback_preserve_legacy(rehearsal_postgres):
    target = rehearsal_postgres
    with target.migration.begin() as connection:
        connection.execute(text("CREATE TABLE legacy_slot_probe (id int primary key)"))
        connection.execute(text("INSERT INTO legacy_slot_probe VALUES (7)"))
    migrate(target.migration, target.schema)
    migrate(target.migration, target.schema)
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM rehearsal_versions")) == "004_privacy_restore"
        assert connection.scalar(text("SELECT id FROM legacy_slot_probe")) == 7
        for table_name in (
            "slot_projection",
            "writer_fence",
            "erasure_tombstone",
            "withdrawn_authority",
            "consent_projection",
            "legal_hold_projection",
            "conversation_projection",
            "support_ticket_projection",
            "pending_action_projection",
            "restored_derivative",
            "context_quarantine",
            "restore_privacy_gate",
        ):
            assert connection.scalar(text("SELECT relforcerowsecurity FROM pg_class WHERE oid = CAST(:tbl AS regclass)"), {"tbl": table_name})
    migrate(target.migration, target.schema, downgrade=True)
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT to_regclass('slot_projection')")) is None
        assert connection.scalar(text("SELECT to_regclass('restore_privacy_gate')")) is None
        assert connection.scalar(text("SELECT id FROM legacy_slot_probe")) == 7
    migrate(target.migration, target.schema)
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM rehearsal_versions")) == "004_privacy_restore"


def test_target_role_and_workspace_scope_are_enforced(rehearsal_postgres):
    target = rehearsal_postgres
    with pytest.raises(ValueError, match="isolated"):
        migrate(target.result, target.schema)
    migrate(target.migration, target.schema)
    actor = uuid4()
    clinic_a, branch_a, clinic_b, branch_b = [uuid4() for _ in range(4)]
    with target.migration.begin() as connection:
        seed_workspace(connection, clinic_a, branch_a)
        seed_workspace(connection, clinic_b, branch_b)
        authorize(connection, target.result.url.username, actor, clinic_a, branch_a, "read", "revision-one")
    with target.result.begin() as connection:
        assert not connection.scalar(text("SELECT permitted('read')"))
        set_scope(connection, actor, clinic_a, branch_a, "revision-one")
        assert connection.scalar(text("SELECT permitted('read')"))
        set_scope(connection, actor, clinic_b, branch_b, "revision-one")
        assert not connection.scalar(text("SELECT permitted('read')"))
    with target.result.connect() as connection:
        assert not connection.scalar(text("SELECT permitted('read')"))
    with target.result.begin() as connection:
        with pytest.raises(DBAPIError):
            connection.execute(text("ALTER TABLE slot_projection DISABLE ROW LEVEL SECURITY"))
    with target.migration.begin() as connection:
        connection.execute(text("UPDATE scope_grant SET active = false"))
    with target.result.begin() as connection:
        set_scope(connection, actor, clinic_a, branch_a, "revision-one")
        assert not connection.scalar(text("SELECT permitted('read')"))
