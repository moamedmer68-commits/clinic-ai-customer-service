"""Transactional PostgreSQL 16 clinic shift operations service (Feature 012 — OPS-01)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.booking.service import canonical_digest, sha256_hex
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    ERRORS,
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)

logger = logging.getLogger(__name__)


class ClinicShiftError(Exception):
    def __init__(self, code: str, *, detail_code: str | None = None) -> None:
        super().__init__(detail_code or code)
        self.code = code
        self.detail_code = detail_code or code
        self.status = ERRORS.get(code, 503)


_CUSTOM_DB_ERRORS: tuple[tuple[str, str, str], ...] = (
    ("idempotency_mismatch", "conflict", "idempotency_mismatch"),
    ("grace_period_active", "conflict", "grace_period_active"),
    ("no_show_blocked_after_checkin", "conflict", "no_show_blocked_after_checkin"),
    ("queue_already_called", "conflict", "queue_already_called"),
    ("drawer_closed", "conflict", "drawer_closed"),
    ("over_refund", "conflict", "over_refund"),
    ("variance_reason_required", "validation_error", "variance_reason_required"),
    ("self_approval_forbidden", "forbidden", "self_approval_forbidden"),
    ("mfa_required", "mfa_required", "mfa_required"),
)


def _map_db_error(exc: SQLAlchemyError) -> ClinicShiftError:
    raw = str(getattr(exc, "orig", exc))
    for needle, code, detail in _CUSTOM_DB_ERRORS:
        if needle in raw:
            return ClinicShiftError(code, detail_code=detail)
    code = ClinicDirectoryService._safe_database_error(exc)
    return ClinicShiftError(code)


@dataclass
class ClinicShiftService:
    engine: Engine
    trusted_origins: frozenset[str]

    def _deny(
        self, action: str, resource_type: str, reason: str, raw_token: str | None, request_id: str
    ) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT shift_record_denial(:action, :resource, :reason, :req)"),
                    {
                        "action": action,
                        "resource": resource_type,
                        "reason": reason,
                        "req": request_id,
                    },
                )
        except SQLAlchemyError:
            logger.warning("Clinic shift audit unavailable", extra={"request_id": request_id})
            raise ClinicShiftError("unavailable") from None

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
        if session is None:
            raise ClinicShiftError("unauthorized")
        if session.audience != "staff":
            raise ClinicShiftError("forbidden")
        if write:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise ClinicShiftError(exc.code) from None
        return session

    def _touch(self, db) -> None:
        if not db.scalar(text("SELECT identity_touch_session()")):
            raise ClinicShiftError("unauthorized")

    def list_appointments(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        *,
        day: date | None,
        doctor_id: UUID | None,
        appointment_id: UUID | None,
        status: str | None,
        q: str | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text(
                        "SELECT shift_list_appointments("
                        ":clinic, :branch, :day, :doctor, :appt, :status, :q, :limit, :req)"
                    ),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "day": day,
                        "doctor": doctor_id,
                        "appt": appointment_id,
                        "status": status,
                        "q": q,
                        "limit": limit,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_agenda_read", "appointment", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_agenda_read", "appointment", mapped.code, raw_token, request_id)
            raise mapped from None

    def search_patients(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        *,
        q: str | None,
        phone: str | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT shift_search_patients(:clinic, :branch, :q, :phone, :limit, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "q": q,
                        "phone": phone,
                        "limit": limit,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_patient_search", "clinic_patient", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_patient_search", "clinic_patient", mapped.code, raw_token, request_id)
            raise mapped from None

    def transition_appointment(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        appointment_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        action = "shift_checkin" if payload.get("target_status") == "checked_in" else "shift_transition"
        enriched = {
            **payload,
            "expected_version": expected_version,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": action,
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "appointment_id": str(appointment_id),
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_transition_appointment(:clinic, :branch, :appt, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "appt": appointment_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny(action, "appointment", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny(action, "appointment", mapped.code, raw_token, request_id)
            raise mapped from None

    def list_queue(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        *,
        day: date | None,
        doctor_id: UUID | None,
        view: str,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT shift_list_queue(:clinic, :branch, :day, :doctor, :view, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "day": day,
                        "doctor": doctor_id,
                        "view": view,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_queue_read", "queue_entry", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_queue_read", "queue_entry", mapped.code, raw_token, request_id)
            raise mapped from None

    def call_queue_entry(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        entry_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        enriched = {
            **payload,
            "expected_version": expected_version,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_queue_call",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "entry_id": str(entry_id),
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_call_queue_entry(:clinic, :branch, :entry, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "entry": entry_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_queue_call", "queue_entry", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_queue_call", "queue_entry", mapped.code, raw_token, request_id)
            raise mapped from None

    def list_invoices(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        *,
        day: date | None,
        appointment_id: UUID | None,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT shift_list_invoices(:clinic, :branch, :day, :appt, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "day": day,
                        "appt": appointment_id,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_receipt_read", "invoice", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_receipt_read", "invoice", mapped.code, raw_token, request_id)
            raise mapped from None

    def create_invoice(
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
        enriched = {
            **payload,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_invoice_create",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_create_invoice(:clinic, :branch, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_invoice_create", "invoice", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_invoice_create", "invoice", mapped.code, raw_token, request_id)
            raise mapped from None

    def collect_cash(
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
        enriched = {
            **payload,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_cash_collect",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_collect_cash(:clinic, :branch, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_cash_collect", "payment", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_cash_collect", "payment", mapped.code, raw_token, request_id)
            raise mapped from None

    def get_receipt(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        payment_id: UUID,
        *,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT shift_get_receipt(:clinic, :branch, :payment, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "payment": payment_id,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_receipt_read", "payment", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_receipt_read", "payment", mapped.code, raw_token, request_id)
            raise mapped from None

    def refund_cash(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        payment_id: UUID,
        payload: dict[str, Any],
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        enriched = {
            **payload,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_cash_refund",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "payment_id": str(payment_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_refund_cash(:clinic, :branch, :payment, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "payment": payment_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_cash_refund", "payment", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_cash_refund", "payment", mapped.code, raw_token, request_id)
            raise mapped from None

    def record_expense(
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
        enriched = {
            **payload,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_cash_expense",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_record_expense(:clinic, :branch, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_cash_expense", "cash_expense", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_cash_expense", "cash_expense", mapped.code, raw_token, request_id)
            raise mapped from None

    def get_close(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        *,
        day: date | None,
        currency: str,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT shift_get_close(:clinic, :branch, :day, :currency, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "day": day,
                        "currency": currency,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_close_read", "reconciliation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_close_read", "reconciliation", mapped.code, raw_token, request_id)
            raise mapped from None

    def submit_close(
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
        enriched = {
            **payload,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_close_submit",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_submit_close(:clinic, :branch, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_close_submit", "reconciliation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_close_submit", "reconciliation", mapped.code, raw_token, request_id)
            raise mapped from None

    def approve_close(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        reconciliation_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        enriched = {
            **payload,
            "expected_version": expected_version,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "shift_close_approve",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "reconciliation_id": str(reconciliation_id),
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT shift_approve_close(:clinic, :branch, :rec, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "rec": reconciliation_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except ClinicShiftError as exc:
            self._deny("shift_close_approve", "reconciliation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("shift_close_approve", "reconciliation", mapped.code, raw_token, request_id)
            raise mapped from None
