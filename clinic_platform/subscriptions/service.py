"""Subscription transactions over the restricted PostgreSQL runtime role."""

from dataclasses import dataclass
import json
import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.billing.sandbox import SandboxAdapter, SandboxError
from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.booking.service import canonical_digest, sha256_hex
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SubscriptionService:
    engine: Engine
    origins: frozenset[str]
    sandbox: SandboxAdapter

    def catalog(self):
        try:
            with self.engine.begin() as db:
                return db.scalar(text("SELECT subscription_catalog()"))
        except SQLAlchemyError:
            raise BillingError("unavailable") from None

    def workplaces(self, actor):
        try:
            with self.engine.begin() as db:
                if resolve_session(db, actor.token, expected_audience="staff", touch=False) is None:
                    raise BillingError("unauthorized")
                items = db.scalar(text("SELECT subscription_workplaces()"))
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise BillingError("unauthorized")
                return {"items": items}
        except SQLAlchemyError as exc:
            raise self._database_error(exc) from None

    def _deny(self, action, code, actor):
        try:
            with self.engine.begin() as db:
                if actor.token and len(actor.token) <= 256:
                    bind_session_token(db, actor.token)
                db.execute(text("SELECT subscription_record_denial(:action, :code, :request_id)"), {
                    "action": action, "code": code, "request_id": actor.request_id,
                })
        except SQLAlchemyError:
            logger.warning("Subscription audit unavailable", extra={"request_id": actor.request_id})
            raise BillingError("unavailable") from None

    @staticmethod
    def _database_error(exc):
        original = getattr(exc, "orig", None)
        diagnostic = getattr(original, "diag", None)
        reason = getattr(diagnostic, "message_primary", None)
        if getattr(original, "sqlstate", None) == "P0001":
            if reason == "invalid_event":
                return BillingError("unauthorized", reason)
            if reason == "idempotency_mismatch":
                return BillingError("conflict", reason)
        return BillingError(ClinicDirectoryService._safe_database_error(exc))

    def owner(self, clinic_id, action, actor, data=None, *, key=None):
        payload = dict(data or {})
        if key is not None:
            payload["key_digest"] = sha256_hex(key)
            payload["request_digest"] = canonical_digest({"action": action, "submission": data})
        try:
            with self.engine.begin() as db:
                session = resolve_session(db, actor.token, expected_audience="staff", touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if action in {"preview", "change", "checkout", "cancel", "simulate"}:
                    verify_csrf_and_origin(session, actor.csrf, actor.origin, self.origins)
                result = db.scalar(text(
                    "SELECT subscription_owner_command(:clinic, :action, CAST(:payload AS jsonb), :req)"
                ), {"clinic": clinic_id, "action": action, "payload": json.dumps(payload), "req": actor.request_id})
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                return result
        except IdentityError as exc:
            error = BillingError(exc.code)
        except SQLAlchemyError as exc:
            error = self._database_error(exc)
        self._deny(action, error.code, actor)
        raise error from None

    def _settle(self, data, actor):
        try:
            with self.engine.begin() as db:
                return db.scalar(text("SELECT subscription_post_event(CAST(:payload AS jsonb), :request_id)"), {
                    "payload": json.dumps(data), "request_id": actor.request_id,
                })
        except SQLAlchemyError as exc:
            error = self._database_error(exc)
        self._deny("callback", error.code, actor)
        raise error from None

    def receive(self, raw, timestamp, signature, actor):
        try:
            event = self.sandbox.verify(raw, timestamp, signature)
        except SandboxError:
            self._deny("callback", "invalid_event", actor)
            raise BillingError("unauthorized", "invalid_event") from None
        return self._settle(event, actor)

    def simulate(self, clinic_id, invoice_id, outcome, actor):
        owned = self.owner(clinic_id, "simulate", actor, {"invoice_id": str(invoice_id)})
        event = self.sandbox.simulate(owned, outcome)
        return self._settle(event, Caller(None, None, None, actor.request_id))

    def run_sandbox_renewals(self, *, outcome: str, limit: int, request_id: str):
        if outcome not in {"captured", "failed"}:
            raise BillingError("validation_error")
        try:
            with self.engine.begin() as db:
                invoices = db.scalar(text("SELECT subscription_due_renewals(:limit, :request_id)"), {
                    "limit": limit, "request_id": request_id,
                })
        except SQLAlchemyError as exc:
            raise self._database_error(exc) from None
        worker = Caller(None, None, None, request_id)
        return [self._settle(self.sandbox.simulate(invoice, outcome), worker) for invoice in invoices]
