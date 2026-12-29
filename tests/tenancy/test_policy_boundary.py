from dataclasses import replace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from clinic_platform.tenancy.policy import authorize


def test_missing_context_and_forged_foreign_selection_hide_rows(directory):
    with directory.postgres.runtime.begin() as db:
        assert db.scalars(text("SELECT id FROM branches")).all() == []
        scope = authorize(db, directory.receptionist, "roster", directory.clinic_b, directory.b_east)
        assert scope is None
        assert db.scalars(text("SELECT id FROM branches")).all() == []
        forged = replace(directory.receptionist, actor_id=directory.clinician_id)
        assert authorize(db, forged, "discovery") is None
        assert db.scalars(text("SELECT id FROM branches")).all() == []


def test_branch_reference_requires_matching_clinic(directory):
    with pytest.raises(IntegrityError), directory.postgres.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET branch_id = :branch WHERE id = :grant"),
                   {"branch": directory.b_east, "grant": directory.receptionist_grant})


def test_runtime_cannot_disable_policies_and_rollback_removes_scope(directory):
    runtime = directory.postgres.runtime
    with pytest.raises(DBAPIError), runtime.begin() as db:
        assert authorize(db, directory.receptionist, "roster", directory.clinic_a, directory.a_east)
        assert db.scalars(text("SELECT id FROM branches")).all() == [directory.a_east]
        db.execute(text("SET LOCAL row_security = off"))
        db.execute(text("SELECT id FROM branches"))
    with runtime.begin() as db:
        assert db.scalars(text("SELECT id FROM branches")).all() == []


def test_revision_changes_across_permission_window_without_update(directory):
    runtime = directory.postgres.runtime
    with runtime.begin() as db:
        initial = authorize(db, directory.receptionist, "discovery")
    with directory.expiring_extra_permission() as wait_for_expiry:
        with runtime.begin() as db:
            effective = authorize(db, directory.receptionist, "discovery")
        wait_for_expiry()
        with runtime.begin() as db:
            expired = authorize(db, directory.receptionist, "discovery")
    assert initial.revision != effective.revision
    assert expired.revision != effective.revision
