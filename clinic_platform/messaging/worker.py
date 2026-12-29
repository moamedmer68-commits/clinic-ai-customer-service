"""Offline delivery adapter and versioned outbox/inbox worker under the restricted runtime role."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.booking.service import canonical_digest
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import IdentityError

SimulatedOutcome = Literal["delivered", "rejected", "uncertain", "reconciled", "unresolved"]

_OUTBOX_LEASE = text(
    "SELECT queue_updates_outbox_lease(:worker, :limit, :lease_seconds, :request_id)"
)
_OUTBOX_COMPLETE = text(
    "SELECT queue_updates_outbox_complete(:event_id, :worker, :request_id)"
)
_OUTBOX_FAIL = text(
    "SELECT queue_updates_outbox_fail(:event_id, :worker, :request_id)"
)
_INBOX_INGEST = text(
    "SELECT queue_updates_inbox_ingest("
    ":clinic, :branch, :source, :event_key, :digest, :schema_revision, :notice_id, :mode, :request_id"
    ")"
)


@dataclass(frozen=True)
class SimulatedDelivery:
    outcome: SimulatedOutcome = "delivered"


@dataclass
class QueueEventWorker:
    """Leases outbox reference events and records deduplicated inbox outcomes via SQL functions only."""

    engine: Engine
    delivery: SimulatedDelivery = field(default_factory=SimulatedDelivery)
    worker_id: UUID = field(default_factory=uuid4)
    lease_seconds: int = 30

    def lease_outbox(self, *, limit: int = 10, request_id: str) -> list[dict[str, Any]]:
        try:
            with self.engine.begin() as db:
                result = db.scalar(
                    _OUTBOX_LEASE,
                    {
                        "worker": self.worker_id,
                        "limit": limit,
                        "lease_seconds": self.lease_seconds,
                        "request_id": request_id,
                    },
                )
            return list((result or {}).get("events", []))
        except SQLAlchemyError as exc:
            raise IdentityError(ClinicDirectoryService._safe_database_error(exc)) from None

    def complete_event(self, event_id: UUID, *, request_id: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                return db.scalar(
                    _OUTBOX_COMPLETE,
                    {"event_id": event_id, "worker": self.worker_id, "request_id": request_id},
                )
        except SQLAlchemyError as exc:
            raise IdentityError(ClinicDirectoryService._safe_database_error(exc)) from None

    def fail_event(self, event_id: UUID, *, request_id: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                return db.scalar(
                    _OUTBOX_FAIL,
                    {"event_id": event_id, "worker": self.worker_id, "request_id": request_id},
                )
        except SQLAlchemyError as exc:
            raise IdentityError(ClinicDirectoryService._safe_database_error(exc)) from None

    def process_batch(self, *, limit: int = 10, request_id: str) -> list[dict[str, Any]]:
        leased = self.lease_outbox(limit=limit, request_id=request_id)
        results: list[dict[str, Any]] = []
        for event in leased:
            event_id = UUID(str(event["id"]))
            try:
                results.append(self.complete_event(event_id, request_id=request_id))
            except IdentityError as exc:
                if exc.code not in ("validation_error", "conflict"):
                    self.fail_event(event_id, request_id=request_id)
                results.append({"event_id": str(event_id), "status": "failed", "error": exc.code})
        return results

    def ingest_simulated_outcome(
        self,
        *,
        clinic_id: UUID,
        branch_id: UUID,
        source: str,
        event_key: str,
        payload: dict[str, Any],
        notice_id: UUID | None = None,
        outcome: SimulatedOutcome | None = None,
        schema_revision: int = 1,
        request_id: str,
    ) -> dict[str, Any]:
        digest = canonical_digest(payload)
        mode = outcome or self.delivery.outcome
        try:
            with self.engine.begin() as db:
                return db.scalar(
                    _INBOX_INGEST,
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "source": source,
                        "event_key": event_key,
                        "digest": digest,
                        "schema_revision": schema_revision,
                        "notice_id": notice_id,
                        "mode": mode,
                        "request_id": request_id,
                    },
                )
        except SQLAlchemyError as exc:
            raise IdentityError(ClinicDirectoryService._safe_database_error(exc)) from None
