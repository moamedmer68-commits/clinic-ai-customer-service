"""Transactional PostgreSQL 16 booking authority service (Feature 009 — APT-02)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    ERRORS,
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)

logger = logging.getLogger(__name__)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return sha256_hex(encoded)


class BookingError(Exception):
    def __init__(
        self,
        code: str,
        *,
        detail_code: str | None = None,
        current_terms: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail_code or code)
        self.code = code
        self.detail_code = detail_code or code
        self.status = ERRORS.get(code, 503)
        self.current_terms = current_terms


def _map_db_error(exc: SQLAlchemyError) -> BookingError:
    raw = str(getattr(exc, "orig", exc))
    if "idempotency_mismatch" in raw:
        return BookingError("conflict", detail_code="idempotency_mismatch")
    code = ClinicDirectoryService._safe_database_error(exc)
    return BookingError(code)


@dataclass
class BookingService:
    engine: Engine
    trusted_origins: frozenset[str]
    allow_foreign_cleanup: bool = True
    fault_injector: Callable[[str, dict[str, Any]], None] | None = None

    def _deny(self, action: str, reason: str, raw_token: str | None, request_id: str) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT booking_record_denial(:action, :reason, :request_id)"),
                    {"action": action, "reason": reason, "request_id": request_id},
                )
        except SQLAlchemyError:
            logger.warning("Booking audit unavailable", extra={"request_id": request_id})
            raise BookingError("unavailable") from None

    def _authenticate(
        self,
        db,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        write: bool,
    ):
        session = resolve_session(db, raw_token, expected_audience=None, touch=False)
        if session is None or session.audience not in ("patient", "staff"):
            raise BookingError("unauthorized")
        if write:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise BookingError(exc.code) from None
        return session

    def _touch(self, db) -> None:
        if not db.scalar(text("SELECT identity_touch_session()")):
            raise BookingError("unauthorized")

    def register_clinic_patient(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        payload: dict[str, Any],
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_patient_register"
        enriched = {
            **payload,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": action, "clinic_id": str(clinic_id), "branch_id": str(branch_id), "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT booking_register_clinic_patient(:clinic, :branch, CAST(:input AS jsonb), :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "input": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None

    def create_or_hold(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        mode: str,
        payload: dict[str, Any],
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_hold" if mode == "hold" else "booking_create"
        enriched = {
            **payload,
            "allow_foreign_cleanup": self.allow_foreign_cleanup,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": action, "clinic_id": str(clinic_id), "branch_id": str(branch_id), "body": payload,
            }),
        }
        pending_error: BookingError | None = None
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT booking_create_or_hold(:clinic, :branch, :mode, CAST(:input AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "mode": mode,
                        "input": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                if isinstance(result, dict) and result.get("outcome") == "terms_changed":
                    pending_error = BookingError(
                        "conflict",
                        detail_code="terms_changed",
                        current_terms=result.get("current_terms"),
                    )
                else:
                    return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None
        if pending_error is not None:
            raise pending_error
        raise BookingError("unavailable")

    def confirm_hold(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        appointment_id: UUID,
        payload: dict[str, Any],
        *,
        revision: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_confirm"
        enriched = {
            **payload,
            "revision": revision,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": action,
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "appointment_id": str(appointment_id),
                "revision": revision,
                "body": payload,
            }),
        }
        pending_error: BookingError | None = None
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT booking_confirm_hold(:clinic, :branch, :appt, CAST(:input AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "appt": appointment_id,
                        "input": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                outcome = result.get("outcome") if isinstance(result, dict) else None
                if outcome == "expired":
                    pending_error = BookingError("expired", current_terms=result.get("current_terms"))
                elif outcome == "terms_changed":
                    pending_error = BookingError(
                        "conflict", detail_code="terms_changed", current_terms=result.get("current_terms")
                    )
                else:
                    return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None
        if pending_error is not None:
            raise pending_error
        raise BookingError("unavailable")

    def cancel(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        appointment_id: UUID,
        payload: dict[str, Any],
        *,
        revision: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_cancel"
        enriched = {
            **payload,
            "revision": revision,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": action,
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "appointment_id": str(appointment_id),
                "revision": revision,
                "body": payload,
            }),
        }
        pending_error: BookingError | None = None
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT booking_cancel(:clinic, :branch, :appt, CAST(:input AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "appt": appointment_id,
                        "input": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                if isinstance(result, dict) and result.get("outcome") == "terms_changed":
                    pending_error = BookingError(
                        "conflict", detail_code="terms_changed", current_terms=result.get("current_terms")
                    )
                else:
                    return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None
        if pending_error is not None:
            raise pending_error
        raise BookingError("unavailable")

    def reschedule(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        appointment_id: UUID,
        payload: dict[str, Any],
        *,
        revision: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_reschedule"
        enriched = {
            **payload,
            "revision": revision,
            "allow_foreign_cleanup": self.allow_foreign_cleanup,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": action,
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "appointment_id": str(appointment_id),
                "revision": revision,
                "body": payload,
            }),
        }
        input_json = json.dumps(enriched, default=str)
        pending_error: BookingError | None = None
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                prepared = db.scalar(
                    text("SELECT booking_reschedule_retire(:clinic, :branch, :appt, CAST(:input AS jsonb), :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "appt": appointment_id, "input": input_json, "req": request_id},
                )
                if isinstance(prepared, dict) and prepared.get("replayed"):
                    self._touch(db)
                    return prepared
                if isinstance(prepared, dict) and prepared.get("outcome") == "terms_changed":
                    self._touch(db)
                    pending_error = BookingError(
                        "conflict", detail_code="terms_changed", current_terms=prepared.get("current_terms")
                    )
                else:
                    if self.fault_injector is not None:
                        self.fault_injector(
                            "after_retire_before_successor",
                            {"appointment_id": str(appointment_id), "target_slot_id": str(payload["target_slot_id"])},
                        )
                    committed = db.scalar(
                        text(
                            "SELECT booking_reschedule_commit_successor("
                            ":clinic, :branch, :appt, CAST(:prep AS jsonb), CAST(:input AS jsonb), :req)"
                        ),
                        {
                            "clinic": clinic_id,
                            "branch": branch_id,
                            "appt": appointment_id,
                            "prep": json.dumps(prepared, default=str),
                            "input": input_json,
                            "req": request_id,
                        },
                    )
                    self._touch(db)
                    return committed
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None
        except RuntimeError:
            # Injected or transient mid-move failure: transaction rolled back, original remains confirmed.
            self._deny(action, "unavailable", raw_token, request_id)
            raise BookingError("unavailable") from None
        if pending_error is not None:
            raise pending_error
        raise BookingError("unavailable")

    def read_appointment(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        appointment_id: UUID,
        *,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_read"
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT booking_read(:clinic, :branch, :appt, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "appt": appointment_id, "req": request_id},
                )
                self._touch(db)
                return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None

    def read_patient_visit(
        self,
        appointment_id: UUID,
        *,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_read"
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT booking_patient_read(:appt, :req)"),
                    {"appt": appointment_id, "req": request_id},
                )
                self._touch(db)
                return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None

    def lookup_operation(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        operation: str,
        idempotency_key: str,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "booking_lookup"
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT booking_lookup_operation(:clinic, :branch, :op, :key_digest, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "op": operation,
                        "key_digest": sha256_hex(idempotency_key),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except BookingError as exc:
            self._deny(action, exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, mapped.code, raw_token, request_id)
            raise mapped from None
