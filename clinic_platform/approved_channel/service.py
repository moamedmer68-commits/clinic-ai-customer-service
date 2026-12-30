"""Authorize and commit synthetic channel consent, decisions and receipts."""

from dataclasses import dataclass
import json

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin

from .sandbox import OfflineCalendar


@dataclass(frozen=True)
class ChannelService:
    engine: Engine
    origins: frozenset[str]
    calendar: OfflineCalendar

    def _deny(self, actor, code):
        try:
            with self.engine.begin() as db:
                if actor.token and len(actor.token) <= 256:
                    bind_session_token(db, actor.token)
                db.execute(text("SELECT approved_channel_deny(:code, :req)"), {"code": code, "req": actor.request_id})
        except SQLAlchemyError:
            raise BillingError("unavailable") from None

    def _run(self, sql, params, actor, *, write=False, callback=False):
        try:
            with self.engine.begin() as db:
                if not callback:
                    session = resolve_session(db, actor.token, touch=False)
                    if session is None:
                        raise IdentityError("unauthorized")
                    if write:
                        verify_csrf_and_origin(session, actor.csrf, actor.origin, self.origins)
                result = db.scalar(text(sql), {**params, "req": actor.request_id})
                if not callback and not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                return result
        except IdentityError as exc:
            code = exc.code
        except SQLAlchemyError as exc:
            code = ClinicDirectoryService._safe_database_error(exc)
        self._deny(actor, code)
        raise BillingError(code) from None

    def workplaces(self, actor):
        return self._run("SELECT approved_channel_workplaces()", {}, actor)

    def action(self, action, clinic, data, actor):
        return self._run("SELECT approved_channel_command(:action, :clinic, CAST(:body AS jsonb), :req)",
                         {"action": action, "clinic": clinic, "body": json.dumps(data)}, actor,
                         write=action not in {"read", "queue"})

    def callback(self, body, timestamp, signature, request_id):
        actor = Caller(None, None, None, request_id)
        try:
            payload = self.calendar.verify(body, timestamp, signature)
        except ValueError as exc:
            code = "unauthorized" if str(exc) == "invalid_calendar_signature" else "validation_error"
            self._deny(actor, code)
            raise BillingError(code) from None
        return self._run("SELECT approved_channel_receive(CAST(:body AS jsonb), :req)",
                         {"body": json.dumps(payload)}, actor, callback=True)
