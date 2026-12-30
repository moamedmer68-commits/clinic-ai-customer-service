"""Use the existing staff session and transactional workplace grant commands."""

from collections.abc import Callable
from dataclasses import dataclass
import json
import logging
import re

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from clinic_platform.identity.crypto import new_opaque_token, normalize_email, token_digest
from clinic_platform.identity.sessions import (
    ERRORS,
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)


InviteNotifier = Callable[[str, str, int], None]
READ_OPERATIONS = frozenset({"list_invitations", "preview", "members", "check_access"})
RECIPIENT_OPERATIONS = frozenset({"preview", "accept", "decline"})
DELIVERY_OPERATIONS = frozenset({"create", "approve"})
MUTATION_OPERATIONS = frozenset({"accept", "decline", "revoke", "update"}) | DELIVERY_OPERATIONS
OPERATIONS = READ_OPERATIONS | MUTATION_OPERATIONS
OPERATIONS_WITH_CSRF = MUTATION_OPERATIONS | {"preview"}
PROOF_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
logger = logging.getLogger(__name__)


@dataclass
class WorkplaceGrantService:
    engine: Engine
    trusted_origins: frozenset[str]
    invite_notifier: InviteNotifier | None = None
    subscription_metering: bool = False

    def execute(
        self,
        operation: str,
        *,
        raw_token: str | None,
        csrf_header: str | None = None,
        origin_header: str | None = None,
        request_id: str,
        locale: str = "en-EG",
        **params,
    ) -> dict | None:
        if operation not in OPERATIONS:
            raise IdentityError("validation_error")
        try:
            with self.engine.begin() as db:
                session = resolve_session(db, raw_token, expected_audience="staff", touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if operation in OPERATIONS_WITH_CSRF:
                    verify_csrf_and_origin(session, csrf_header, origin_header, self.trusted_origins)
                    if self.subscription_metering:
                        db.execute(text("SET LOCAL caredesk.subscription_metering = 'on'"))
                payload = dict(params, locale=locale)
                proof = self._prepare_payload(operation, payload)
                result = db.scalar(
                    text("SELECT workplace_execute(:operation, CAST(:payload AS jsonb), :request_id)"),
                    {"operation": operation, "payload": json.dumps(payload, default=str), "request_id": request_id},
                )
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                destination = result.pop("_delivery_email", None)
                remaining = result.pop("_delivery_ttl", None)
                if destination:
                    self._deliver(destination, proof, remaining, request_id)
        except IdentityError as exc:
            self._deny(operation, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            code = self._safe_database_error(exc)
            self._deny(operation, code, raw_token, request_id)
            raise IdentityError(code) from None

        return None if operation == "revoke" else result

    def _deliver(self, destination: str, proof: str | None, remaining: int | None, request_id: str) -> None:
        # The injected adapter is offline and synthetic. Proof reaches its
        # mailbox only after required audit succeeds. A failed transaction
        # leaves any delivered proof unusable.
        if self.invite_notifier is None or proof is None or not remaining:
            raise IdentityError("unavailable")
        try:
            self.invite_notifier(destination, proof, remaining)
        except Exception:
            logger.warning("Workplace invitation delivery unavailable", extra={"request_id": request_id})
            raise IdentityError("unavailable") from None

    def _prepare_payload(self, operation: str, payload: dict) -> str | None:
        if operation == "create":
            try:
                payload["recipient_email"] = normalize_email(payload["recipient_email"])
            except (KeyError, ValueError):
                raise IdentityError("validation_error") from None
        if operation in RECIPIENT_OPERATIONS:
            proof = payload.pop("proof", "")
            if not isinstance(proof, str) or not PROOF_PATTERN.fullmatch(proof):
                raise IdentityError("not_found")
            payload["token_digest"] = token_digest(proof)
        elif operation in DELIVERY_OPERATIONS:
            if self.invite_notifier is None:
                raise IdentityError("unavailable")
            proof = new_opaque_token()
            payload["token_digest"] = token_digest(proof)
            return proof
        return None

    @staticmethod
    def _safe_database_error(exc: SQLAlchemyError) -> str:
        if isinstance(exc, DBAPIError):
            state = getattr(exc.orig, "sqlstate", None)
            if state == "P0001":
                reason = exc.orig.diag.message_primary
                if reason in ERRORS:
                    return reason
            if state == "23505":
                return "conflict"
            if state in {"22P02", "22003"}:
                return "validation_error"
        return "unavailable"

    def _deny(self, operation: str, code: str, raw_token: str | None, request_id: str) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience="staff")
                db.execute(
                    text("SELECT workplace_record_denial(:operation, :reason, :request_id)"),
                    {"operation": operation, "reason": "throttled" if code == "subscription_limit" else code,
                     "request_id": request_id},
                )
        except SQLAlchemyError:
            logger.warning("Workplace grant audit unavailable", extra={"request_id": request_id})
            raise IdentityError("unavailable") from None
