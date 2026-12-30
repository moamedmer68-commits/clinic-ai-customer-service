"""Restricted transaction adapter for moderation and outcome reports."""

from dataclasses import dataclass
import json

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin


@dataclass(frozen=True)
class OutcomesService:
    engine: Engine
    origins: frozenset[str]

    def _run(self, sql, params, actor: Caller, *, write):
        args = {**params, "req": actor.request_id}
        try:
            with self.engine.begin() as db:
                session = resolve_session(db, actor.token, touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if write:
                    verify_csrf_and_origin(session, actor.csrf, actor.origin, self.origins)
                outcome = db.scalar(text(sql), args)
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                return outcome
        except IdentityError as exc:
            code = exc.code
        except SQLAlchemyError as exc:
            code = ClinicDirectoryService._safe_database_error(exc)

        try:
            with self.engine.begin() as db:
                if actor.token and len(actor.token) <= 256:
                    bind_session_token(db, actor.token)
                db.execute(text("SELECT outcome_denial(:reason, :req)"), {"reason": code, "req": actor.request_id})
        except SQLAlchemyError:
            raise BillingError("unavailable") from None
        raise BillingError(code) from None

    def review(self, action, payload, actor):
        return self._run("SELECT outcome_review_command(:action, CAST(:payload AS jsonb), :req)",
                         {"action": action, "payload": json.dumps(payload)}, actor,
                         write=action not in {"queue", "staff_reviews"})

    def report(self, clinic, branch, metric, month, actor):
        return self._run("SELECT outcome_report(:clinic, :branch, :metric, :month, :req)",
                         {"clinic": clinic, "branch": branch, "metric": metric, "month": month}, actor, write=False)
