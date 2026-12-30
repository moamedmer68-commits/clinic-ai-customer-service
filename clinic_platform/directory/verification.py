"""Clinic directory verification, scoped offerings, X31/X32 controls and preview cache."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import logging
import threading
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from clinic_platform.identity.sessions import (
    ERRORS,
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)

logger = logging.getLogger(__name__)

READ_OPERATIONS = frozenset({"applications_read", "queue_read", "continuity_read"})
MUTATION_OPERATIONS = frozenset({
    "apply",
    "doctor_profile",
    "file_register",
    "file_scan",
    "verify_submit",
    "verify_decide",
    "clinic_control",
    "branch_create",
    "branch_update",
    "assignment_create",
    "service_create",
    "price_create",
    "import_preview",
})
OPERATIONS = READ_OPERATIONS | MUTATION_OPERATIONS
INVALIDATING_OPERATIONS = frozenset({
    "verify_decide",
    "clinic_control",
    "branch_update",
    "assignment_create",
    "service_create",
    "price_create",
    "doctor_profile",
    "file_scan",
})


@dataclass
class ClinicDirectoryService:
    engine: Engine
    trusted_origins: frozenset[str]
    subscription_metering: bool = False
    reviewed_clinic_control: bool = False
    _cache_lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)
    _preview_cache: dict[tuple[UUID, str], dict] = field(default_factory=dict, init=False, repr=False)

    def invalidate_preview(self, clinic_id: UUID | str | None = None) -> None:
        """Synchronously evict cached public preview projections."""
        target = UUID(str(clinic_id)) if clinic_id is not None else None
        with self._cache_lock:
            if target is None:
                self._preview_cache.clear()
                return
            for key in [k for k in self._preview_cache if k[0] == target]:
                self._preview_cache.pop(key, None)

    def cached_preview_count(self, clinic_id: UUID | str | None = None) -> int:
        target = UUID(str(clinic_id)) if clinic_id is not None else None
        with self._cache_lock:
            if target is None:
                return len(self._preview_cache)
            return sum(1 for key in self._preview_cache if key[0] == target)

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
    ) -> dict:
        if operation not in OPERATIONS:
            raise IdentityError("validation_error")
        try:
            with self.engine.begin() as db:
                session = resolve_session(db, raw_token, expected_audience=None, touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if operation in MUTATION_OPERATIONS:
                    verify_csrf_and_origin(session, csrf_header, origin_header, self.trusted_origins)
                    if self.subscription_metering:
                        db.execute(text("SET LOCAL caredesk.subscription_metering = 'on'"))
                if self.reviewed_clinic_control and operation == "clinic_control":
                    raise IdentityError("forbidden")
                payload = dict(params, locale=locale)
                result = db.scalar(
                    text("SELECT directory_execute(:operation, CAST(:payload AS jsonb), :request_id)"),
                    {"operation": operation, "payload": json.dumps(payload, default=str), "request_id": request_id},
                )
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
        except IdentityError as exc:
            self._deny(operation, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            code = self._safe_database_error(exc)
            self._deny(operation, code, raw_token, request_id)
            raise IdentityError(code) from None

        if operation in INVALIDATING_OPERATIONS:
            raw_ref = params.get("clinic_id") or (result.get("clinic_id") if isinstance(result, dict) else None)
            self.invalidate_preview(raw_ref)
        return result

    def public_preview(
        self,
        clinic_id: UUID,
        *,
        locale: str = "en-EG",
        at: datetime | None = None,
    ) -> dict:
        """Return allowlisted public preview; always revalidates live expiry/suspension."""
        effective_at = at if at is not None else datetime.now(timezone.utc)
        cache_key = (clinic_id, locale)
        try:
            with self.engine.begin() as db:
                result = db.scalar(
                    text("SELECT directory_public_preview(:clinic_id, :locale, :at)"),
                    {"clinic_id": clinic_id, "locale": locale, "at": effective_at},
                )
        except SQLAlchemyError as exc:
            self.invalidate_preview(clinic_id)
            code = self._safe_database_error(exc)
            raise IdentityError(code) from None

        with self._cache_lock:
            self._preview_cache[cache_key] = result
        return result

    @staticmethod
    def _safe_database_error(exc: SQLAlchemyError) -> str:
        if isinstance(exc, DBAPIError):
            state = getattr(exc.orig, "sqlstate", None)
            if state == "P0001":
                reason = exc.orig.diag.message_primary
                if reason in ERRORS:
                    return reason
            if state in {"23505", "23P01"}:
                return "conflict"
            if state in {"22P02", "22003", "22007", "23514", "23503"}:
                return "validation_error"
        return "unavailable"

    def _deny(self, operation: str, code: str, raw_token: str | None, request_id: str) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT directory_record_denial(:operation, :reason, :request_id)"),
                    {"operation": operation, "reason": "throttled" if code == "subscription_limit" else code,
                     "request_id": request_id},
                )
        except SQLAlchemyError:
            logger.warning("Clinic directory audit unavailable", extra={"request_id": request_id})
            raise IdentityError("unavailable") from None
