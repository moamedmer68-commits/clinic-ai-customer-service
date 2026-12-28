"""Scoped inventory transactions and deterministic offer generation."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import logging
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin
from clinic_platform.scheduling.rules import CivilTimeError, HORIZON, compile_offers, resolve_local, validate_windows


logger = logging.getLogger(__name__)
WRITES = frozenset({"hours_write", "preview", "close", "reopen"})
COMMANDS = WRITES - {"preview"}
MAX_OFFERS = 200_000


def _exception_input(payload: dict) -> dict:
    interval = {}
    for name in ("starts", "ends"):
        value = datetime.fromisoformat(payload.pop(name + "_local"))
        try:
            interval[name + "_at"] = resolve_local(value, payload.pop(name + "_offset", None)).isoformat()
        except CivilTimeError as exc:
            raise CivilTimeError(str(exc), exc.offsets, name + "_local") from None
    start, end = (datetime.fromisoformat(interval[name]) for name in ("starts_at", "ends_at"))
    if end <= start or end - start > timedelta(days=HORIZON):
        raise CivilTimeError("invalid_interval")
    return {**payload, **interval}


@dataclass
class InventoryService:
    engine: Engine
    trusted_origins: frozenset[str]

    def _deny(self, action: str, error: str, raw_token: str | None, request_id: str) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(text("SELECT schedule_record_denial(:action,:reason,:request_id)"),
                           {"action": action, "reason": error, "request_id": request_id})
        except SQLAlchemyError:
            logger.warning("Schedule audit unavailable", extra={"request_id": request_id})
            raise IdentityError("unavailable") from None

    def public_slots(self, clinic: UUID, branch: UUID, service: UUID, start: date, end: date) -> dict:
        if (end - start).days not in range(31) or end >= date.max:
            raise IdentityError("validation_error")
        try:
            with self.engine.begin() as db:
                return db.scalar(text("SELECT schedule_public_slots(:clinic,:branch,:service,:start,:end)"),
                                 {"clinic": clinic, "branch": branch, "service": service, "start": start, "end": end})
        except SQLAlchemyError as exc:
            raise IdentityError(ClinicDirectoryService._safe_database_error(exc)) from None

    def execute(
        self, action: str, clinic: UUID, branch: UUID, payload: dict, *,
        raw_token: str | None, csrf: str | None, origin: str | None, request_id: str,
    ) -> dict:
        try:
            with self.engine.begin() as db:
                session = resolve_session(db, raw_token, expected_audience="staff", touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if action in WRITES:
                    verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
                if action in {"preview", "close"}:
                    payload = _exception_input(dict(payload))
                if action == "hours_write":
                    validate_windows(payload["rules"])
                result = self._run(db, action, clinic, branch, payload, request_id)
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                return result
        except (CivilTimeError, IdentityError) as exc:
            self._deny(action, str(exc), raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            code = ClinicDirectoryService._safe_database_error(exc)
            self._deny(action, code, raw_token, request_id)
            raise IdentityError(code) from None

    def _run(self, db: Connection, action: str, clinic: UUID, branch: UUID, payload: dict, request_id: str) -> dict:
        params = {"action": action, "clinic": clinic, "branch": branch,
                  "assignment": payload.get("assignment_id"), "payload": json.dumps(payload, default=str),
                  "request_id": request_id}
        context = db.scalar(text("SELECT schedule_context(:clinic,:branch,:assignment,:action,CAST(:payload AS jsonb),:request_id)"), params)
        if action not in COMMANDS:
            return context
        if "replay" in context:
            return context["replay"]

        now = datetime.now(timezone.utc)
        offers = []
        for assignment in context["assignments"]:
            if action == "hours_write":
                assignment["rules"] = payload["rules"]
            elif action == "close":
                assignment["exceptions"].append({key: payload[key] for key in ("kind", "starts_at", "ends_at")})
            elif action == "reopen":
                assignment["exceptions"] = [item for item in assignment["exceptions"] if item["id"] != payload["exception_id"]]
            offers.extend(compile_offers(assignment, now))
            if len(offers) > MAX_OFFERS:
                raise IdentityError("validation_error")

        params["offers"] = json.dumps(offers, default=str)
        return db.scalar(text(
            "SELECT schedule_commit(:clinic,:branch,:assignment,:action,CAST(:payload AS jsonb),CAST(:offers AS jsonb),:request_id)"
        ), params)
