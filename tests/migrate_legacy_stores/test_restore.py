"""Exercise candidate restore without reopening writes or exposing the old projection."""

from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
import sqlite3
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from deployment.rehearsal.database import migrate, set_scope
from deployment.rehearsal.restore import (
    RecoveryBlocked, RestoreScope, backup_rehearsal, freeze_and_repair_forward,
    restore_rehearsal, rollback_before_first_write, verify_source_files,
)
from deployment.rehearsal.schema import account, authorize, batch, doctor, seed_workspace
from deployment.rehearsal.writer import Handover, Member, WriterDenied, WriterFence, initialize_group, sign_handover


KEY = b"Feature 002 disposable backup test key"
CONFIGURATION = sha256(b"synthetic-002 restore configuration v1").hexdigest()
SOURCE_FILES = {"csv-a": sha256(b"synthetic schedule").hexdigest()}


def test_source_validation_is_read_only_and_checks_sqlite_foreign_keys(tmp_path):
    csv_path = tmp_path / "schedule.csv"
    csv_path.write_bytes(b"synthetic schedule")
    sqlite_path = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(sqlite_path)) as db, db:
        db.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY)")
        db.execute("CREATE TABLE child (pid INTEGER REFERENCES parents(id))")
        db.execute("INSERT INTO parents VALUES (7)")
        db.execute("INSERT INTO child VALUES (7)")
    sqlite_bytes = sqlite_path.read_bytes()
    expected = {**SOURCE_FILES, "sqlite-b": sha256(sqlite_bytes).hexdigest()}
    assert verify_source_files({"csv-a": csv_path}, {"sqlite-b": sqlite_path}) == expected
    assert csv_path.read_bytes() == b"synthetic schedule"
    assert sqlite_path.read_bytes() == sqlite_bytes
    with closing(sqlite3.connect(sqlite_path)) as db, db:
        db.execute("INSERT INTO child VALUES (8)")
    with pytest.raises(RecoveryBlocked, match="restore_fenced"):
        verify_source_files({"csv-a": csv_path}, {"sqlite-b": sqlite_path})


def prepare_candidate(target, actor, clinic, branch):
    migrate(target.migration, target.schema)
    with target.migration.begin() as owner:
        seed_workspace(owner, clinic, branch)
        authorize(owner, target.import_role, actor, clinic, branch, "import", "current")
        authorize(owner, target.result_role, actor, clinic, branch, "read", "current")
        authorize(owner, target.audit_role, actor, clinic, branch, "audit", "current")


def restore(target, backup, settings):
    return restore_rehearsal(target.migration, target.importer, target.audit, target.schema, backup, **settings)


def test_verified_backup_restores_twice_with_rows_fenced(rehearsal_postgres, rehearsal_allocations):
    source = rehearsal_postgres
    actor, clinic, branch, batch_id, account_id = (uuid4() for _ in range(5))
    prepare_candidate(source, actor, clinic, branch)
    with source.importer.begin() as connection:
        set_scope(connection, actor, clinic, branch, "current")
        connection.execute(batch.insert().values(
            id=batch_id, digest="1" * 64, mapping_revision="mapping-1", stage=3,
            verified=True, reconciliation_digest="2" * 64,
        ))
        connection.execute(account.insert().values(
            id=account_id, clinic_id=clinic, branch_id=branch, batch_id=batch_id,
            status="pending_review", email_digest="3" * 64,
        ))
    settings = {
        "key": KEY, "configuration_digest": CONFIGURATION, "source_digests": SOURCE_FILES,
        "mapping_revision": "mapping-1",
        "scopes": (RestoreScope(actor, clinic, branch, "current"),),
    }
    backup = backup_rehearsal(
        source.migration, source.audit, source.schema, batch_id, key=KEY, configuration_digest=CONFIGURATION,
        source_digests=SOURCE_FILES, scopes=settings["scopes"],
    )
    with rehearsal_allocations() as first, rehearsal_allocations() as second:
        for candidate in (first, second):
            prepare_candidate(candidate, actor, clinic, branch)
        tampered = json.loads(backup)
        tampered["backup"]["batch"]["mapping_revision"] = "different"
        with pytest.raises(RecoveryBlocked, match="restore_fenced"):
            restore(first, json.dumps(tampered).encode(), settings)
        with pytest.raises(RecoveryBlocked, match="restore_fenced"):
            restore(first, backup, {**settings, "configuration_digest": "4" * 64})
        with first.migration.begin() as connection:
            connection.execute(text("UPDATE scope_grant SET active = false WHERE role_name = :role"), {"role": first.import_role})
        with pytest.raises(RecoveryBlocked, match="restore_fenced"):
            restore(first, backup, settings)
        with first.migration.begin() as connection:
            connection.execute(text("UPDATE scope_grant SET active = true WHERE role_name = :role"), {"role": first.import_role})
            connection.exec_driver_sql(f"REVOKE INSERT ON audit_logs FROM {first.audit_role}")
        with pytest.raises(RecoveryBlocked, match="restore_fenced"):
            restore(first, backup, settings)
        with first.migration.begin() as connection:
            connection.exec_driver_sql(f"GRANT INSERT ON audit_logs TO {first.audit_role}")
        with first.migration.connect() as connection:
            assert connection.execute(select(batch)).first() is None
            assert connection.scalar(text("SELECT count(*) FROM audit_logs WHERE result = 'deny'")) == 3
        first_result = restore(first, backup, settings)
        second_result = restore(second, backup, settings)
        assert first_result == second_result
        assert dict(first_result.counts)["account_projection"] == 1
        for candidate in (first, second):
            with candidate.migration.connect() as connection:
                assert connection.scalar(select(account.c.id)) == account_id
                assert connection.scalar(select(batch.c.verified)) is False
                assert connection.scalar(text("SELECT count(*) FROM audit_logs WHERE result = 'allow' AND action = 'restore'")) == 1
            with candidate.result.begin() as connection:
                set_scope(connection, actor, clinic, branch, "current")
                assert connection.execute(select(account.c.id)).first() is None
        with pytest.raises(RecoveryBlocked, match="restore_fenced"):
            restore(first, backup, settings)
        with source.migration.connect() as connection:
            assert connection.scalar(select(batch.c.verified)) is True
            assert connection.scalar(select(account.c.id)) == account_id
        with first.migration.begin() as connection:
            connection.execute(text("CREATE TABLE unrelated_legacy (id integer PRIMARY KEY)"))
        migrate(first.migration, first.schema, downgrade=True)
        migrate(first.migration, first.schema)
        with first.migration.connect() as connection:
            assert connection.scalar(text("SELECT to_regclass('unrelated_legacy')")) == "unrelated_legacy"


def _seed_handover_target(target, actor, members, batch_id, doctor_id):
    migrate(target.migration, target.schema)
    with target.migration.begin() as owner:
        for member in members:
            seed_workspace(owner, member.clinic, member.branch)
            authorize(owner, target.import_role, actor, member.clinic, member.branch, "import", member.revision)
            authorize(owner, target.import_role, actor, member.clinic, member.branch, "handover", member.revision)
            authorize(owner, target.result_role, actor, member.clinic, member.branch, "read", member.revision)
            authorize(owner, target.audit_role, actor, member.clinic, member.branch, "audit", member.revision)


def test_before_first_write_rollback_and_after_first_write_freeze_repair_forward(
    rehearsal_postgres, rehearsal_allocations,
):
    primary = rehearsal_postgres
    actor, batch_id, doctor_id, group_id = (uuid4() for _ in range(4))
    members = tuple(Member(uuid4(), uuid4(), "rev-cutover", 0) for _ in range(2))
    keys = {member.clinic: uuid4().bytes + uuid4().bytes for member in members}
    scopes = tuple(RestoreScope(actor, member.clinic, member.branch, member.revision) for member in members)
    reconciliation_digest = "d" * 64

    _seed_handover_target(primary, actor, members, batch_id, doctor_id)
    with primary.importer.begin() as conn:
        set_scope(conn, actor, members[0].clinic, members[0].branch, members[0].revision)
        conn.execute(batch.insert().values(
            id=batch_id, digest="c" * 64, mapping_revision="mapping-cutover-1", stage=3,
            verified=True, reconciliation_digest=reconciliation_digest,
        ))
        for member in members:
            set_scope(conn, actor, member.clinic, member.branch, member.revision)
            conn.execute(doctor.insert().values(
                id=uuid4(), batch_id=batch_id, clinic_id=member.clinic, branch_id=member.branch,
                doctor_id=doctor_id, proof_digest="e" * 64,
            ))

    initialize_group(primary.migration, group_id, members)
    fence = WriterFence(primary.importer, primary.audit, actor, keys)
    now = datetime.now(UTC)
    opens, closes = now - timedelta(minutes=2), now + timedelta(minutes=5)

    def sign_all(proposal: Handover) -> dict:
        return {clinic: sign_handover(proposal, key) for clinic, key in keys.items()}

    # 1. Transfer legacy -> target (zero target writes so far)
    transfer_req = Handover(group_id, batch_id, 0, reconciliation_digest, opens, closes, members, operation="transfer")
    fence.transfer(transfer_req, sign_all(transfer_req))

    # Before-first-write rollback refuses missing approval or stale watermark
    stale_members = (replace(members[0], watermark=9), members[1])
    stale_rollback = Handover(group_id, batch_id, 1, reconciliation_digest, opens, closes, stale_members, operation="restore_legacy")
    with pytest.raises(RecoveryBlocked, match="restore_fenced"):
        rollback_before_first_write(primary.migration, primary.schema, fence, stale_rollback, sign_all(stale_rollback))

    rollback_req = Handover(group_id, batch_id, 1, reconciliation_digest, opens, closes, members, operation="restore_legacy")
    with pytest.raises(RecoveryBlocked, match="restore_fenced"):
        rollback_before_first_write(primary.migration, primary.schema, fence, rollback_req, {members[0].clinic: sign_handover(rollback_req, keys[members[0].clinic])})

    # Approved before-first-write rollback with current watermarks succeeds cleanly
    rolled_back = rollback_before_first_write(primary.migration, primary.schema, fence, rollback_req, sign_all(rollback_req))
    assert rolled_back.action == "restore_legacy" and rolled_back.owner == "legacy" and rolled_back.target_writes == 0

    # Legacy writes work again before next handover (advancing watermark for member 0 -> 1)
    fence.write(group_id, members[0], "legacy", uuid4())
    updated_members = (replace(members[0], watermark=1), members[1])

    # 2. Re-transfer with updated watermarks, then execute first and second target writes
    transfer_2 = Handover(group_id, batch_id, 2, reconciliation_digest, opens, closes, updated_members, operation="transfer")
    fence.transfer(transfer_2, sign_all(transfer_2))
    cmd_1, cmd_2 = uuid4(), uuid4()
    fence.write(group_id, updated_members[0], "target", cmd_1)
    fence.write(group_id, updated_members[1], "target", cmd_2)

    # After first new write, before-first-write rollback to legacy MUST fail closed!
    forbidden_rollback = Handover(group_id, batch_id, 3, reconciliation_digest, opens, closes, updated_members, operation="restore_legacy")
    with pytest.raises(RecoveryBlocked, match="restore_fenced"):
        rollback_before_first_write(primary.migration, primary.schema, fence, forbidden_rollback, sign_all(forbidden_rollback))

    # 3. After-first-write freeze + repair-forward into fresh allocation from verified ledger (no stale CSV fallback)
    with rehearsal_allocations() as repaired_target:
        _seed_handover_target(repaired_target, actor, updated_members, batch_id, doctor_id)
        freeze_req = Handover(group_id, batch_id, 3, reconciliation_digest, opens, closes, updated_members, operation="freeze")
        repaired_group = uuid4()
        evidence, repaired_fence = freeze_and_repair_forward(
            primary.migration, primary.audit, primary.schema,
            repaired_target.migration, repaired_target.importer, repaired_target.audit, repaired_target.schema,
            source_fence=fence, freeze_request=freeze_req, freeze_signatures=sign_all(freeze_req),
            backup_key=KEY, configuration_digest=CONFIGURATION, source_digests=SOURCE_FILES,
            mapping_revision="mapping-cutover-1", scopes=scopes,
            repaired_group=repaired_group, repaired_members=updated_members,
            practice_keys=keys, opens_at=opens, closes_at=closes,
        )
        assert evidence.action == "repair_forward"
        assert evidence.owner == "target"
        assert evidence.target_writes == 2
        assert evidence.replayed_commands == 2
        assert evidence.backup_digest is not None

        # Frozen primary rejects BOTH legacy and target writes
        for channel in ("legacy", "target"):
            with pytest.raises(WriterDenied):
                fence.write(group_id, updated_members[0], channel, uuid4())

        # Repaired target rejects legacy writes & rollback-to-legacy, deduplicates replayed commands, and accepts new writes
        with pytest.raises(WriterDenied):
            repaired_fence.write(repaired_group, updated_members[0], "legacy", uuid4())
        repaired_fence.write(repaired_group, updated_members[0], "target", cmd_1)
        repaired_fence.write(repaired_group, updated_members[1], "target", cmd_2)
        with repaired_target.migration.connect() as owner:
            assert owner.scalar(text("SELECT target_writes FROM writer_fence WHERE id = :g"), {"g": repaired_group}) == 2
        repaired_fence.write(repaired_group, updated_members[0], "target", uuid4())
        with repaired_target.migration.connect() as owner:
            assert owner.scalar(text("SELECT target_writes FROM writer_fence WHERE id = :g"), {"g": repaired_group}) == 3
