from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from deployment.rehearsal.database import migrate, set_scope
from deployment.rehearsal.schema import authorize, seed_workspace
from deployment.rehearsal.writer import (
    Handover,
    Member,
    WriterDenied,
    WriterFence,
    initialize_group,
    sign_handover,
)


@pytest.fixture
def transfer(rehearsal_postgres):
    target = rehearsal_postgres
    migrate(target.migration, target.schema)
    actor, group, batch = uuid4(), uuid4(), uuid4()
    members = tuple(Member(uuid4(), uuid4(), "review-v1", 0) for _ in range(2))
    digest = "a" * 64
    doctor = uuid4()
    with target.migration.begin() as db:
        for member in members:
            seed_workspace(db, member.clinic, member.branch)
            authorize(db, target.import_role, actor, member.clinic, member.branch, "handover", member.revision)
            authorize(db, target.import_role, actor, member.clinic, member.branch, "import", member.revision)
            authorize(db, target.audit_role, actor, member.clinic, member.branch, "audit", member.revision)
        db.execute(text("""
            INSERT INTO rehearsal_batch(id, digest, mapping_revision, stage, verified, reconciliation_digest)
            VALUES (:batch, :digest, 'review-v1', 3, true, :digest)
        """), {"batch": batch, "digest": digest})
    with target.importer.begin() as db:
        for member in members:
            set_scope(db, actor, member.clinic, member.branch, member.revision)
            db.execute(text("""
                INSERT INTO doctor_assignment(id, batch_id, clinic_id, branch_id, doctor_id, proof_digest)
                VALUES (:id, :batch, :clinic, :branch, :doctor, :digest)
            """), {"id": uuid4(), "batch": batch, "clinic": member.clinic, "branch": member.branch,
                   "doctor": doctor, "digest": digest})
    initialize_group(target.migration, group, members)
    now = datetime.now(UTC)
    request = Handover(group, batch, 0, digest, now - timedelta(minutes=1), now + timedelta(minutes=1), members)
    keys = {member.clinic: uuid4().bytes + uuid4().bytes for member in members}
    return target, WriterFence(target.importer, target.audit, actor, keys), request, keys


def test_one_writer_and_idempotent_target_probe(transfer):
    _, fence, request, keys = transfer
    signatures = {clinic: sign_handover(request, key) for clinic, key in keys.items()}
    with pytest.raises(WriterDenied):
        fence.write(request.group, request.members[0], "target", uuid4())
    with pytest.raises(WriterDenied):
        fence.transfer(request, {request.members[0].clinic: signatures[request.members[0].clinic]})
    fence.transfer(request, signatures)
    with pytest.raises(WriterDenied):
        fence.write(request.group, request.members[0], "legacy", uuid4())
    command = uuid4()
    fence.write(request.group, request.members[0], "target", command)
    fence.write(request.group, request.members[0], "target", command)


def test_unchanged_signatures_cannot_open_after_new_legacy_watermark(transfer):
    _, fence, request, keys = transfer
    signatures = {clinic: sign_handover(request, key) for clinic, key in keys.items()}
    fence.write(request.group, request.members[1], "legacy", uuid4())
    with pytest.raises(WriterDenied):
        fence.transfer(request, signatures)


def test_direct_state_change_requires_committed_audit_and_removed_grant_blocks_transfer(transfer):
    target, fence, request, keys = transfer
    anchor = request.members[0]
    with pytest.raises(DBAPIError, match="current writer decision required"):
        with target.importer.begin() as db:
            set_scope(db, fence.actor, anchor.clinic, anchor.branch, anchor.revision)
            db.execute(text("""
                UPDATE writer_fence SET owner = 'target', generation = 1 WHERE id = :id
            """), {"id": request.group})
    with target.migration.begin() as db:
        db.execute(text("""
            UPDATE scope_grant SET active = false WHERE purpose = 'handover' AND branch_id = :branch
        """), {"branch": request.members[1].branch})
    signatures = {clinic: sign_handover(request, key) for clinic, key in keys.items()}
    with pytest.raises(WriterDenied):
        fence.transfer(request, signatures)


def test_competing_transfers_allow_one_and_audit_failure_preserves_legacy(transfer):
    target, fence, request, keys = transfer
    signatures = {clinic: sign_handover(request, key) for clinic, key in keys.items()}
    with target.migration.begin() as db:
        db.exec_driver_sql(f"REVOKE INSERT ON audit_logs FROM {target.audit_role}")
    with pytest.raises(RuntimeError, match="audit_unavailable"):
        fence.transfer(request, signatures)
    with target.migration.begin() as db:
        db.exec_driver_sql(f"GRANT INSERT ON audit_logs TO {target.audit_role}")

    def compete():
        try:
            fence.transfer(request, signatures)
            return True
        except WriterDenied:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: compete(), range(2))).count(True) == 1


def test_rollback_before_first_write_and_freeze_after_first_write(transfer):
    _, fence, request, keys = transfer

    def signed(proposal):
        return {clinic: sign_handover(proposal, key) for clinic, key in keys.items()}

    fence.transfer(request, signed(request))
    rollback = replace(request, generation=1, operation="restore_legacy")
    fence.recover(rollback, signed(rollback))
    request = replace(request, generation=2)
    fence.transfer(request, signed(request))
    fence.write(request.group, request.members[0], "target", uuid4())
    rollback = replace(request, generation=3, operation="restore_legacy")
    with pytest.raises(WriterDenied):
        fence.recover(rollback, signed(rollback))
    freeze = replace(request, generation=3, operation="freeze")
    fence.recover(freeze, signed(freeze))
    for channel in ("legacy", "target"):
        with pytest.raises(WriterDenied):
            fence.write(request.group, request.members[0], channel, uuid4())
