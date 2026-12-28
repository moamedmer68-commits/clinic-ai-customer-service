"""Capture and restore a restricted synthetic projection into a fenced allocation."""

from collections.abc import Callable, Mapping
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import file_digest
import hmac
import json
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, Table, select, text
from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.database import check_connection, check_url, set_scope
from deployment.rehearsal.evidence import record_decision
from deployment.rehearsal.manifest import canonical_bytes, checked_digest, digest_document
from deployment.rehearsal.schema import (
    account, batch, crosswalk, disposition, doctor, history, patient, slot, verify_scope, visit,
)
from deployment.rehearsal.writer import (
    Handover, Member, WriterDenied, WriterFence, initialize_group, sign_handover,
)


PROJECTIONS = (account, patient, doctor, slot, visit, history, disposition, crosswalk)


class RecoveryBlocked(ValueError):
    def __init__(self) -> None:
        super().__init__("restore_fenced")


@dataclass(frozen=True)
class RestoreScope:
    actor: UUID
    clinic: UUID
    branch: UUID
    revision: str


@dataclass(frozen=True)
class RecoveryEvidence:
    digest: str
    counts: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class RecoveryActionEvidence:
    action: str
    owner: str
    target_writes: int
    replayed_commands: int
    backup_digest: str | None = None


def hash_path(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def sqlite_has_sidecars(path: Path) -> bool:
    return any(path.with_name(path.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal"))


def verify_source_files(csv_files: dict[str, Path], sqlite_files: dict[str, Path]) -> dict[str, str]:
    """Hash closed source snapshots and verify physical and relational SQLite integrity."""
    if csv_files.keys() & sqlite_files.keys():
        raise RecoveryBlocked()
    try:
        result = {name: hash_path(path) for name, path in csv_files.items()}
        for name, path in sqlite_files.items():
            if not path.is_file() or sqlite_has_sidecars(path):
                raise RecoveryBlocked()
            digest = hash_path(path)
            uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RecoveryBlocked()
                if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise RecoveryBlocked()
            if sqlite_has_sidecars(path) or hash_path(path) != digest:
                raise RecoveryBlocked()
            result[name] = digest
        return result
    except (OSError, sqlite3.Error):
        raise RecoveryBlocked() from None


def wire_row(row) -> dict:
    def encode(value):
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, datetime):
            return value.astimezone(UTC).isoformat()
        return value

    return {key: encode(value) for key, value in row.items()}


def data_row(table: Table, row: dict) -> dict:
    if set(row) != set(table.c.keys()):
        raise RecoveryBlocked()
    decoded = dict(row)
    for column in table.c:
        value = decoded[column.name]
        if value is None:
            continue
        if column.type.python_type is UUID:
            decoded[column.name] = UUID(value)
        elif column.type.python_type is datetime:
            decoded[column.name] = datetime.fromisoformat(value)
    return decoded


def projection_rows(connection: Connection, table: Table, batch_id: UUID, scope: RestoreScope | None = None) -> list[dict]:
    query = select(table).where(table.c.batch_id == batch_id)
    if scope is not None:
        query = query.where(table.c.clinic_id == scope.clinic, table.c.branch_id == scope.branch)
    return [wire_row(row) for row in connection.execute(query).mappings()]


def revisions(connection: Connection) -> list[str]:
    return list(connection.scalars(text("SELECT version_num FROM rehearsal_versions ORDER BY version_num")))


def source_hashes(digests: dict[str, str]) -> dict[str, str]:
    if not digests or not all(isinstance(name, str) and name for name in digests):
        raise RecoveryBlocked()
    return {name: checked_digest(digest) for name, digest in digests.items()}


def authorize_recovery(audit: Engine, batch_id: UUID, request_id: UUID, scopes: tuple[RestoreScope, ...]) -> None:
    for scope in scopes:
        record_decision(
            audit, actor=scope.actor, request_id=request_id, action="restore", result="allow",
            reason="verified", clinic=scope.clinic, branch=scope.branch, revision=scope.revision, batch_id=batch_id,
        )


def redact_denial(audit: Engine, schema: str, request_id: UUID, actor: UUID) -> None:
    try:
        check_url(audit, schema, "audit")
        record_decision(audit, actor=actor, request_id=request_id, action="restore", result="deny", reason="not_ready")
    except (RuntimeError, ValueError):
        # Keep the operation fenced even when independent evidence is unavailable.
        pass


def backup_rehearsal(
    migration: Engine, audit: Engine, schema: str, batch_id: UUID, *, key: bytes,
    configuration_digest: str, source_digests: dict[str, str], scopes: tuple[RestoreScope, ...],
) -> bytes:
    """Copy only the verified synthetic projection from a read-only, stable transaction."""
    request_id = uuid4()
    if len(key) < 32 or not scopes or len({scope.actor for scope in scopes}) != 1:
        raise RecoveryBlocked()
    try:
        check_url(migration, schema, "migrate")
        check_url(audit, schema, "audit")
        with migration.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
            with connection.begin():
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                check_connection(connection, schema, "migrate")
                source = connection.execute(select(batch).where(batch.c.id == batch_id, batch.c.verified)).mappings().one()
                if source["stage"] != 3 or not source["reconciliation_digest"]:
                    raise RecoveryBlocked()
                payload = {
                    "version": 1,
                    "classification": "synthetic-002",
                    "origin": schema,
                    "revisions": revisions(connection),
                    "configuration_digest": checked_digest(configuration_digest),
                    "source_digests": source_hashes(source_digests),
                    "batch": wire_row(source),
                    "rows": {
                        table.name: sorted(projection_rows(connection, table, batch_id), key=canonical_bytes)
                        for table in PROJECTIONS
                    },
                }
        extracted_scopes = {
            (row["clinic_id"], row["branch_id"]) for records in payload["rows"].values() for row in records
        }
        if len(extracted_scopes) != len(scopes) or extracted_scopes != {
            (str(scope.clinic), str(scope.branch)) for scope in scopes
        }:
            raise RecoveryBlocked()
        authorize_recovery(audit, batch_id, request_id, scopes)
        tag = hmac.digest(key, canonical_bytes(payload), "sha256").hex()
        return canonical_bytes({"backup": payload, "tag": tag})
    except (RuntimeError, SQLAlchemyError, TypeError, ValueError):
        redact_denial(audit, schema, request_id, scopes[0].actor)
        raise RecoveryBlocked() from None


def verify_backup(protected: bytes, key: bytes) -> dict:
    bundle = json.loads(protected)
    payload = bundle["backup"]
    if len(key) < 32 or set(bundle) != {"backup", "tag"} or not hmac.compare_digest(
        hmac.digest(key, canonical_bytes(payload), "sha256").hex(), checked_digest(bundle["tag"]),
    ):
        raise RecoveryBlocked()
    if payload["version"] != 1 or payload["classification"] != "synthetic-002":
        raise RecoveryBlocked()
    return payload


def restore_rehearsal(
    migration: Engine, importer: Engine, audit: Engine, schema: str, protected: bytes, *, key: bytes,
    configuration_digest: str, source_digests: dict[str, str], mapping_revision: str,
    scopes: tuple[RestoreScope, ...],
) -> RecoveryEvidence:
    """Copy into a fresh allocation as an unreconciled candidate using current grants."""
    request_id = uuid4()
    if not scopes or len({scope.actor for scope in scopes}) != 1:
        raise RecoveryBlocked()
    try:
        check_url(migration, schema, "migrate")
        check_url(importer, schema, "import")
        check_url(audit, schema, "audit")
        payload = verify_backup(protected, key)
        recovered = data_row(batch, payload["batch"])
        if (payload["origin"] == schema or payload["configuration_digest"] != checked_digest(configuration_digest)
            or payload["source_digests"] != source_hashes(source_digests) or recovered["mapping_revision"] != mapping_revision
            or recovered["verified"] is not True or recovered["stage"] != 3 or not recovered["reconciliation_digest"]):
            raise RecoveryBlocked()
        rows = {
            table.name: [data_row(table, row) for row in payload["rows"][table.name]] for table in PROJECTIONS
        }
        batch_id = recovered["id"]
        all_rows = [row for records in rows.values() for row in records]
        scope_by_workplace = {(scope.clinic, scope.branch): scope for scope in scopes}
        required = {(row["clinic_id"], row["branch_id"]) for row in all_rows}
        if (not required or required != scope_by_workplace.keys() or len(scopes) != len(required)
            or any(row["batch_id"] != batch_id for row in all_rows)):
            raise RecoveryBlocked()
        with migration.begin() as owner:
            check_connection(owner, schema, "migrate")
            if revisions(owner) != payload["revisions"]:
                raise RecoveryBlocked()
        restored = {table.name: [] for table in PROJECTIONS}
        with importer.begin() as connection:
            check_connection(connection, schema, "import")
            connection.execute(text("SELECT pg_advisory_xact_lock(2002, hashtext(:target))"), {"target": schema})
            if connection.execute(select(batch.c.id).limit(1)).first() is not None:
                raise RecoveryBlocked()
            connection.execute(batch.insert(), {**recovered, "verified": False})
            for (clinic, branch), scope in scope_by_workplace.items():
                set_scope(connection, scope.actor, clinic, branch, scope.revision)
                verify_scope(connection, "import")
                for table in PROJECTIONS:
                    scoped_rows = [row for row in rows[table.name] if (row["clinic_id"], row["branch_id"]) == (clinic, branch)]
                    if scoped_rows:
                        connection.execute(table.insert(), scoped_rows)
                    restored[table.name].extend(projection_rows(connection, table, batch_id, scope))
            for records in restored.values():
                records.sort(key=canonical_bytes)
            if restored != payload["rows"]:
                raise RecoveryBlocked()
            authorize_recovery(audit, batch_id, request_id, scopes)
        return RecoveryEvidence(digest_document(restored), tuple((name, len(records)) for name, records in restored.items()))
    except (AttributeError, KeyError, PermissionError, RuntimeError, SQLAlchemyError, TypeError, ValueError):
        redact_denial(audit, schema, request_id, scopes[0].actor)
        raise RecoveryBlocked() from None


def rollback_before_first_write(
    migration: Engine,
    schema: str,
    fence: WriterFence,
    request: Handover,
    signatures: Mapping[UUID, str],
) -> RecoveryActionEvidence:
    """Return the original writer only before the first target write with approval and current watermarks."""
    if request.operation != "restore_legacy":
        raise RecoveryBlocked()
    try:
        check_url(migration, schema, "migrate")
        with migration.connect() as owner:
            check_connection(owner, schema, "migrate")
            state = owner.execute(
                text("SELECT owner, target_writes FROM writer_fence WHERE id = :group"),
                {"group": request.group},
            ).mappings().one_or_none()
            if state is None or state["target_writes"] != 0:
                raise RecoveryBlocked()
        fence.recover(request, signatures)
        with migration.connect() as owner:
            check_connection(owner, schema, "migrate")
            after = owner.execute(
                text("SELECT owner, target_writes FROM writer_fence WHERE id = :group"),
                {"group": request.group},
            ).mappings().one()
            if after["owner"] != "legacy" or after["target_writes"] != 0:
                raise RecoveryBlocked()
        return RecoveryActionEvidence(action="restore_legacy", owner="legacy", target_writes=0, replayed_commands=0)
    except (RecoveryBlocked, WriterDenied, SQLAlchemyError, ValueError):
        raise RecoveryBlocked() from None


def freeze_and_repair_forward(
    source_migration: Engine,
    source_audit: Engine,
    source_schema: str,
    target_migration: Engine,
    target_importer: Engine,
    target_audit: Engine,
    target_schema: str,
    *,
    source_fence: WriterFence,
    freeze_request: Handover,
    freeze_signatures: Mapping[UUID, str],
    backup_key: bytes,
    configuration_digest: str,
    source_digests: dict[str, str],
    mapping_revision: str,
    scopes: tuple[RestoreScope, ...],
    repaired_group: UUID,
    repaired_members: tuple[Member, ...],
    practice_keys: Mapping[UUID, bytes],
    opens_at: datetime,
    closes_at: datetime,
    on_restored: Callable[[UUID], None] | None = None,
) -> tuple[RecoveryActionEvidence, WriterFence]:
    """After first target write, freeze candidate and repair forward from verified ledger with zero CSV fallback."""
    if freeze_request.operation != "freeze":
        raise RecoveryBlocked()
    request_id = uuid4()
    try:
        check_url(source_migration, source_schema, "migrate")
        check_url(target_migration, target_schema, "migrate")
        check_url(target_importer, target_schema, "import")
        check_url(target_audit, target_schema, "audit")

        with source_migration.connect() as owner:
            check_connection(owner, source_schema, "migrate")
            state = owner.execute(
                text("SELECT owner, target_writes, verified_batch FROM writer_fence WHERE id = :group"),
                {"group": freeze_request.group},
            ).mappings().one_or_none()
            if state is None or state["target_writes"] <= 0 or state["verified_batch"] != freeze_request.batch:
                raise RecoveryBlocked()

        # Freeze the primary writer so neither legacy nor damaged target accepts mutations.
        source_fence.recover(freeze_request, freeze_signatures)

        with source_migration.connect() as owner:
            check_connection(owner, source_schema, "migrate")
            frozen = owner.execute(
                text("SELECT owner, target_writes FROM writer_fence WHERE id = :group"),
                {"group": freeze_request.group},
            ).mappings().one()
            if frozen["owner"] != "frozen":
                raise RecoveryBlocked()
            committed = [
                (row["request_id"], row["clinic_id"], row["branch_id"])
                for row in owner.execute(
                    text("""
                        SELECT request_id, clinic_id, branch_id
                        FROM writer_receipt
                        WHERE group_id = :group AND action = 'target'
                        ORDER BY request_id
                    """),
                    {"group": freeze_request.group},
                ).mappings()
            ]
            if len(committed) != frozen["target_writes"]:
                raise RecoveryBlocked()
            reconciliation_digest = owner.scalar(
                select(batch.c.reconciliation_digest).where(batch.c.id == freeze_request.batch, batch.c.verified)
            )
            if not reconciliation_digest:
                raise RecoveryBlocked()

        # Backup strictly from verified target ledger (never stale CSV), then restore into fresh fenced allocation.
        protected_backup = backup_rehearsal(
            source_migration, source_audit, source_schema, freeze_request.batch,
            key=backup_key, configuration_digest=configuration_digest,
            source_digests=source_digests, scopes=scopes,
        )
        restored = restore_rehearsal(
            target_migration, target_importer, target_audit, target_schema, protected_backup,
            key=backup_key, configuration_digest=configuration_digest,
            source_digests=source_digests, mapping_revision=mapping_revision, scopes=scopes,
        )
        if on_restored is not None:
            on_restored(freeze_request.batch)

        # Verify restored candidate and transfer sole write authority to repaired target before idempotent replay.
        with target_importer.begin() as connection:
            check_connection(connection, target_schema, "import")
            for scope in scopes:
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                verify_scope(connection, "import")
            authorize_recovery(target_audit, freeze_request.batch, request_id, scopes)
            connection.execute(batch.update().where(batch.c.id == freeze_request.batch).values(verified=True))

        initialize_group(target_migration, repaired_group, repaired_members)
        repaired_fence = WriterFence(target_importer, target_audit, scopes[0].actor, practice_keys)
        repaired_handover = Handover(
            group=repaired_group,
            batch=freeze_request.batch,
            generation=0,
            digest=reconciliation_digest,
            opens_at=opens_at,
            closes_at=closes_at,
            members=repaired_members,
            operation="transfer",
        )
        repaired_sigs = {clinic: sign_handover(repaired_handover, key) for clinic, key in practice_keys.items()}
        repaired_fence.transfer(repaired_handover, repaired_sigs)

        member_by_scope = {(member.clinic, member.branch): member for member in repaired_members}
        for command_id, clinic_id, branch_id in committed:
            member = member_by_scope.get((clinic_id, branch_id))
            if member is None:
                raise RecoveryBlocked()
            repaired_fence.write(repaired_group, member, "target", command_id)

        with target_migration.connect() as owner:
            check_connection(owner, target_schema, "migrate")
            after = owner.execute(
                text("SELECT owner, target_writes FROM writer_fence WHERE id = :group"),
                {"group": repaired_group},
            ).mappings().one()
            if after["owner"] != "target" or after["target_writes"] != len(committed):
                raise RecoveryBlocked()

        return (
            RecoveryActionEvidence(
                action="repair_forward",
                owner="target",
                target_writes=len(committed),
                replayed_commands=len(committed),
                backup_digest=restored.digest,
            ),
            repaired_fence,
        )
    except (RecoveryBlocked, WriterDenied, RuntimeError, SQLAlchemyError, ValueError):
        raise RecoveryBlocked() from None
