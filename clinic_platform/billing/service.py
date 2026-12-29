"""Scope-bound transaction adapter for electronic checkouts and settlements."""

from dataclasses import dataclass
import json
import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.booking.service import canonical_digest, sha256_hex
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    ERRORS, IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin,
)
from .sandbox import SandboxAdapter, SandboxError


logger = logging.getLogger(__name__)


class BillingError(Exception):
    def __init__(self, code: str, detail: str | None = None):
        self.code = detail or code
        self.status = ERRORS[code]
        super().__init__(self.code)


@dataclass(frozen=True)
class Caller:
    token: str | None
    csrf: str | None
    origin: str | None
    request_id: str


COMMANDS = {
    "quote_read": "billing_payment_quote(:id,:req)",
    "checkout": "billing_checkout(:clinic,:branch,CAST(:payload AS jsonb),:req)",
    "payment_read": "billing_my_payments(:id,:limit,:before,:cursor,:req)",
    "confirm": "billing_confirm(:id,:req)",
    "callback": "billing_post_event(CAST(:payload AS jsonb),:req)",
    "refund_request": "billing_request_refund(:clinic,:branch,CAST(:payload AS jsonb),:req)",
    "refund_approve": "billing_approve_refund(:clinic,:branch,:id,:revision,:req)",
    "refund_settle": "billing_settle_refund(:clinic,:branch,:id,:reference,:req)",
    "settlement_read": "billing_settlement(:clinic,:branch,:day,:req)",
    "exception_read": "billing_admin_exceptions(:req)",
}


@dataclass(frozen=True)
class BillingService:
    engine: Engine
    origins: frozenset[str]
    sandbox: SandboxAdapter

    def _deny(self, action: str, reason: str, actor: Caller) -> None:
        try:
            with self.engine.begin() as db:
                if actor.token and len(actor.token) <= 256:
                    bind_session_token(db, actor.token)
                db.execute(text("SELECT billing_record_denial(:action,:reason,:req)"), {
                    "action": action, "reason": reason, "req": actor.request_id,
                })
        except SQLAlchemyError:
            logger.warning("Electronic payment audit unavailable", extra={"request_id": actor.request_id})
            raise BillingError("unavailable") from None

    def _authorize(self, db, actor: Caller, *, write: bool):
        session = resolve_session(db, actor.token, touch=False)
        if session is None:
            raise BillingError("unauthorized")
        if write:
            try:
                verify_csrf_and_origin(session, actor.csrf, actor.origin, self.origins)
            except IdentityError as exc:
                raise BillingError(exc.code) from None

    def _run(self, action: str, actor: Caller, *, write=False, provider=False, **params):
        try:
            with self.engine.begin() as db:
                if not provider:
                    self._authorize(db, actor, write=write)
                result = db.scalar(text("SELECT " + COMMANDS[action]), {"req": actor.request_id, **params})
                if not provider and not db.scalar(text("SELECT identity_touch_session()")):
                    raise BillingError("unauthorized")
                return result
        except BillingError as exc:
            self._deny(action, exc.code, actor)
            raise
        except SQLAlchemyError as exc:
            raw = str(getattr(exc, "orig", exc))
            for detail, code in (
                ("over_refund", "conflict"), ("idempotency_mismatch", "conflict"),
                ("self_approval_forbidden", "forbidden"), ("mfa_required", "mfa_required"),
            ):
                if detail in raw:
                    error = BillingError(code, detail)
                    break
            else:
                code = ClinicDirectoryService._safe_database_error(exc)
                error = BillingError(code if code in ERRORS else "unavailable")
            self._deny(action, error.code, actor)
            raise error from None

    def quote(self, hold_id, actor):
        return self._run("quote_read", actor, id=hold_id)

    def payment_read(self, actor, payment_id=None, *, limit=1, before=None, cursor=None):
        return self._run("payment_read", actor, id=payment_id, limit=limit, before=before, cursor=cursor)

    def _scoped_write(self, action, clinic, branch, payload, actor, key):
        scoped = {"action": action, "clinic": clinic, "branch": branch, "payload": payload}
        command = {**payload, "key_digest": sha256_hex(key), "request_digest": canonical_digest(scoped)}
        return self._run(action, actor, write=True, clinic=clinic, branch=branch, payload=json.dumps(command))

    def checkout(self, clinic, branch, payload, actor, key):
        return self._scoped_write("checkout", clinic, branch, payload, actor, key)

    def confirm(self, payment_id, actor):
        return self._run("confirm", actor, write=True, id=payment_id)

    def _submit_event(self, event, actor):
        received = self._run("callback", actor, provider=True, payload=json.dumps(event))
        if not received["accepted"]:
            raise BillingError("conflict", "amount_mismatch")
        return received

    def receive(self, raw, timestamp, signature, actor):
        try:
            event = self.sandbox.verify(raw, timestamp, signature)
        except SandboxError:
            self._deny("callback", "invalid_event", actor)
            raise BillingError("unauthorized", "invalid_event") from None
        return self._submit_event(event, actor)

    def simulate(self, payment_id, outcome, actor):
        owned = self._run("payment_read", actor, write=True, id=payment_id, limit=1, before=None, cursor=None)
        event = self.sandbox.simulate(owned, outcome)
        self._submit_event(event, Caller(None, None, None, actor.request_id))
        return self.payment_read(actor, payment_id)

    def request_refund(self, clinic, branch, payload, actor, key):
        return self._scoped_write("refund_request", clinic, branch, payload, actor, key)

    def approve_refund(self, clinic, branch, refund_id, revision, actor):
        decision = self._run("refund_approve", actor, write=True, clinic=clinic, branch=branch,
                             id=refund_id, revision=revision)
        reference = self.sandbox.refund(decision["sandbox_reference"])
        return self._run("refund_settle", actor, write=True, clinic=clinic, branch=branch,
                         id=refund_id, reference=reference)

    def settlement(self, clinic, branch, day, actor):
        return self._run("settlement_read", actor, clinic=clinic, branch=branch, day=day)

    def admin_exceptions(self, actor):
        return self._run("exception_read", actor)
