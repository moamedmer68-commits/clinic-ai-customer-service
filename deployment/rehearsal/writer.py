"""Synthetic writer adapters sharing one transactional authority."""

from dataclasses import dataclass
from datetime import UTC, datetime
import hmac
import json
from typing import Literal, Mapping
from uuid import UUID, uuid4

from sqlalchemy import Engine, text

from deployment.rehearsal.database import check_connection, inferred_schema, set_scope
from deployment.rehearsal.evidence import record_decision
from deployment.rehearsal.manifest import canonical_bytes


class WriterDenied(PermissionError):
    """A neutral response for an unavailable synthetic write authority."""

    def __init__(self):
        super().__init__("writer_unavailable")


@dataclass(frozen=True)
class Member:
    clinic: UUID
    branch: UUID
    revision: str
    watermark: int

    @property
    def key(self) -> str:
        return f"{self.clinic}:{self.branch}"


@dataclass(frozen=True)
class Handover:
    group: UUID
    batch: UUID
    generation: int
    digest: str
    opens_at: datetime
    closes_at: datetime
    members: tuple[Member, ...]
    operation: Literal["transfer", "freeze", "restore_legacy"] = "transfer"


def sign_handover(request: Handover, key: bytes) -> str:
    if len(key) < 32 or request.opens_at.tzinfo is None or request.closes_at.tzinfo is None:
        raise WriterDenied()
    signed = {
        "purpose": "synthetic-002-writer-handover",
        "operation": request.operation,
        "group": str(request.group),
        "batch": str(request.batch),
        "generation": request.generation,
        "digest": request.digest,
        "opens_at": request.opens_at.astimezone(UTC).isoformat(),
        "closes_at": request.closes_at.astimezone(UTC).isoformat(),
        "members": [
            [member.key, member.revision, member.watermark]
            for member in sorted(request.members, key=lambda item: item.key)
        ],
    }
    return hmac.digest(key, canonical_bytes(signed), "sha256").hex()


def initialize_group(engine: Engine, group: UUID, members: tuple[Member, ...]) -> None:
    schema = inferred_schema(engine, "migrate")
    if not members or len({member.key for member in members}) != len(members):
        raise WriterDenied()
    with engine.begin() as db:
        check_connection(db, schema, "migrate")
        for member in members:
            if member.watermark < 0 or not db.scalar(text("""
                SELECT EXISTS (SELECT 1 FROM workplace WHERE clinic_id = :clinic AND branch_id = :branch)
            """), {"clinic": member.clinic, "branch": member.branch}):
                raise WriterDenied()
        db.execute(text("""
            INSERT INTO writer_fence(id, watermarks) VALUES (:group, CAST(:watermarks AS jsonb))
        """), {"group": group, "watermarks": json.dumps({member.key: member.watermark for member in members})})
        db.execute(text("""
            INSERT INTO writer_member(clinic_id, branch_id, group_id) VALUES (:clinic, :branch, :group)
        """), [{"clinic": member.clinic, "branch": member.branch, "group": group} for member in members])


class WriterFence:
    def __init__(self, importer: Engine, audit: Engine, actor: UUID, practice_keys: Mapping[UUID, bytes]):
        self.importer = importer
        self.audit = audit
        self.actor = actor
        self.practice_keys = dict(practice_keys)
        self.schema = inferred_schema(importer, "import")
        if inferred_schema(audit, "audit") != self.schema:
            raise WriterDenied()

    def _scope(self, db, member: Member) -> None:
        set_scope(db, self.actor, member.clinic, member.branch, member.revision)
        if not db.scalar(text("SELECT writer_scope_lock()")):
            raise WriterDenied()

    def _record(self, db, group: UUID, command: UUID, member: Member, action: str) -> None:
        db.execute(text("""
            INSERT INTO writer_receipt(group_id, request_id, actor_id, clinic_id, branch_id, action)
            VALUES (:group, :command, :actor, :clinic, :branch, :action)
        """), {"group": group, "command": command, "actor": self.actor, "clinic": member.clinic,
               "branch": member.branch, "action": action})

    def _state(self, db, group: UUID):
        state = db.execute(text("""
            SELECT owner, generation, watermarks, target_writes, verified_batch
            FROM writer_fence WHERE id = :group FOR UPDATE
        """), {"group": group}).mappings().one_or_none()
        if state is None:
            raise WriterDenied()
        return state

    def transfer(self, request: Handover, signatures: Mapping[UUID, str]) -> None:
        if request.operation != "transfer":
            raise WriterDenied()
        self._decide(request, signatures)

    def recover(self, request: Handover, signatures: Mapping[UUID, str]) -> None:
        if request.operation not in ("freeze", "restore_legacy"):
            raise WriterDenied()
        self._decide(request, signatures)

    def _decide(self, request: Handover, signatures: Mapping[UUID, str]) -> None:
        command = uuid4()
        try:
            self._transition(request, signatures, command)
        except WriterDenied:
            record_decision(self.audit, actor=self.actor, request_id=command, action="handover",
                            result="deny", reason="not_ready")
            raise

    def _transition(self, request: Handover, signatures: Mapping[UUID, str], command: UUID) -> None:
        members = sorted(request.members, key=lambda member: member.key)
        clinics = {member.clinic for member in members}
        watermarks = {member.key: member.watermark for member in members}
        if not members or len(watermarks) != len(members) or signatures.keys() != clinics:
            raise WriterDenied()
        for clinic in clinics:
            key, signature = self.practice_keys.get(clinic), signatures[clinic]
            if key is None or not isinstance(signature, str) or not hmac.compare_digest(
                sign_handover(request, key).encode(), signature.encode(),
            ):
                raise WriterDenied()

        with self.importer.begin() as db:
            check_connection(db, self.schema, "import")
            for member in members:
                self._scope(db, member)
            anchor = members[0]
            self._scope(db, anchor)
            state = self._state(db, request.group)
            now = db.scalar(text("SELECT clock_timestamp()"))
            if request.operation == "transfer":
                allowed = state["owner"] == "legacy"
                next_writer = "target"
            else:
                allowed = state["owner"] in ("target", "frozen") and state["verified_batch"] == request.batch
                next_writer = "frozen"
                if request.operation == "restore_legacy":
                    allowed = allowed and state["target_writes"] == 0
                    next_writer = "legacy"
            if not (
                allowed and state["generation"] == request.generation
                and state["watermarks"] == watermarks and request.opens_at <= now < request.closes_at
                and db.scalar(text("""
                    SELECT EXISTS (
                        SELECT 1 FROM rehearsal_batch WHERE id = :batch AND stage = 3 AND verified
                            AND reconciliation_digest = :digest
                    ) AND writer_group_closed(:batch, CAST(:members AS jsonb))
                """), {"batch": request.batch, "digest": request.digest, "members": json.dumps(watermarks)})
            ):
                raise WriterDenied()
            record_decision(self.audit, actor=self.actor, request_id=command, action="handover",
                            result="allow", reason="verified", clinic=anchor.clinic, branch=anchor.branch,
                            revision=anchor.revision, batch_id=request.batch)
            db.execute(text("""
                UPDATE writer_fence SET owner = :owner, generation = generation + 1,
                    verified_batch = :batch, last_decision = :command
                WHERE id = :group
            """), {"batch": request.batch, "group": request.group, "owner": next_writer, "command": command})
            self._record(db, request.group, command, anchor, request.operation)

    def write(self, group: UUID, member: Member, channel: Literal["legacy", "target"], command: UUID) -> None:
        """Write an opaque synthetic receipt through the current adapter and advance its fence."""
        with self.importer.begin() as db:
            check_connection(db, self.schema, "import")
            self._scope(db, member)
            state = self._state(db, group)
            if state["owner"] != channel:
                raise WriterDenied()
            previous = db.execute(text("""
                SELECT action FROM writer_receipt WHERE group_id = :group AND request_id = :command
            """), {"group": group, "command": command}).scalar_one_or_none()
            if previous is not None:
                if previous != channel:
                    raise WriterDenied()
                return
            self._record(db, group, command, member, channel)
            if channel == "target":
                db.execute(text("UPDATE writer_fence SET target_writes = target_writes + 1 WHERE id = :group"),
                           {"group": group})
            else:
                watermarks = state["watermarks"]
                watermarks[member.key] += 1
                db.execute(text("UPDATE writer_fence SET watermarks = CAST(:watermarks AS jsonb) WHERE id = :group"),
                           {"group": group, "watermarks": json.dumps(watermarks)})
