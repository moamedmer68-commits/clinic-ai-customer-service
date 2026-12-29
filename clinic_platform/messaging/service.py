"""Run scoped Feature 015 commands under the non-owner identity role."""

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin
from clinic_platform.messaging.worker import SimulatedDelivery


_ARGUMENTS = {
    "waiting": ("clinic", "branch"),
    "join": ("clinic", "branch", "service", "earliest", "latest", "key", "digest"),
    "match": ("clinic", "branch", "slot"),
    "decide": ("clinic", "branch", "entry", "decision", "version"),
    "turn": ("visit",),
    "branch": ("clinic", "branch", "cursor"),
    "preferences": (),
    "set_preference": ("purpose", "channel", "enabled", "locale", "start", "end", "version"),
    "inbox": (),
    "read_notice": ("notice", "version"),
    "delay": ("clinic", "branch", "entry", "version"),
    "reminders": ("clinic", "branch"),
    "delivery": ("clinic", "branch", "notice", "mode"),
    "outbox_replay": ("clinic", "branch", "event_id"),
}
_COMMANDS = {
    name: text(f"SELECT queue_updates_{name}(" + ", ".join(f":{arg}" for arg in (*args, "request_id")) + ")")
    for name, args in _ARGUMENTS.items()
}
_AUDIT_DENIAL = text("SELECT queue_updates_audit_denial(:action, :reason, :request_id)")


@dataclass
class QueueUpdatesService:
    engine: Engine
    trusted_origins: frozenset[str]
    delivery: SimulatedDelivery = field(default_factory=SimulatedDelivery)

    def execute(
        self, action: str, params: dict[str, Any], *, raw_token: str | None,
        csrf: str | None, origin: str | None, write: bool, request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                session = resolve_session(db, raw_token, touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if write:
                    verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
                payload = {**params, "request_id": request_id}
                if action == "delivery":
                    payload["mode"] = self.delivery.outcome
                result = db.scalar(_COMMANDS[action], payload)
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                return result
        except IdentityError as exc:
            code = exc.code
        except SQLAlchemyError as exc:
            code = ClinicDirectoryService._safe_database_error(exc)

        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token)
                db.execute(_AUDIT_DENIAL, {"action": action, "reason": code, "request_id": request_id})
        except SQLAlchemyError:
            raise IdentityError("unavailable") from None
        raise IdentityError(code) from None
