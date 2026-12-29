"""Scoped PostgreSQL 16 service for Feature 018 (PAT-03 delegate patient access & P05 favorites)."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from clinic_platform.identity.sessions import (
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)


_STATUS_BY_CODE = {
    "unauthorized": 401,
    "forbidden": 403,
    "mfa_required": 403,
    "not_found": 404,
    "conflict": 409,
    "idempotency_mismatch": 409,
    "terms_changed": 409,
    "expired": 410,
    "stale_revision": 412,
    "validation_error": 422,
    "unavailable": 503,
}


class DelegationError(Exception):
    def __init__(
        self,
        code: str,
        *,
        detail_code: str | None = None,
        current_terms: dict[str, Any] | None = None,
    ) -> None:
        self.detail_code = detail_code or code
        self.code = "conflict" if code in ("idempotency_mismatch", "terms_changed") else code
        self.status = _STATUS_BY_CODE.get(self.detail_code, _STATUS_BY_CODE.get(self.code, 503))
        self.current_terms = current_terms
        super().__init__(self.detail_code)


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical_digest(payload: dict[str, Any]) -> str:
    return _sha256_hex(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str))


def _sql_error(exc: DBAPIError) -> DelegationError:
    raw = str(getattr(exc, "orig", exc)).splitlines()[0].strip()
    if raw in _STATUS_BY_CODE:
        return DelegationError(raw)
    return DelegationError("unavailable")


class DelegationService:
    """Self-only P05 favorites and reviewed, revocable P04 delegated access."""

    def __init__(self, engine: Engine, trusted_origins: frozenset[str]) -> None:
        self.engine = engine
        self.trusted_origins = trusted_origins

    def _record_denial(
        self,
        action: str,
        resource_type: str,
        reason: str,
        raw_token: str | None,
        request_id: str,
    ) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT delegation_record_denial(:action, :resource_type, :reason, :request_id)"),
                    {
                        "action": action,
                        "resource_type": resource_type,
                        "reason": reason,
                        "request_id": request_id,
                    },
                )
        except SQLAlchemyError:
            pass

    def _authenticate(
        self,
        db,
        raw_token: str | None,
        *,
        expected_audience: str,
        csrf: str | None = None,
        origin: str | None = None,
        mutate: bool = False,
    ):
        session = resolve_session(db, raw_token, expected_audience=None, touch=True)
        if session is None:
            raise DelegationError("unauthorized")
        if session.audience != expected_audience:
            raise DelegationError("forbidden")
        if mutate:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise DelegationError(exc.code) from None
        return session

    # ---- P05 Favorites (self-only) ----

    def list_favorites(self, *, raw_token: str | None, request_id: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                row = db.execute(
                    text("SELECT delegation_list_favorites(:request_id)"),
                    {"request_id": request_id},
                ).scalar_one()
                return {**row, "request_id": request_id}
        except DelegationError as exc:
            self._record_denial("favorite_list", "favorite", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("favorite_list", "favorite", err.detail_code, raw_token, request_id)
            raise err from None

    def put_favorite(
        self,
        doctor_id: UUID,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True
                )
                row = db.execute(
                    text("SELECT delegation_put_favorite(:doctor_id, :request_id)"),
                    {"doctor_id": doctor_id, "request_id": request_id},
                ).scalar_one()
                return {**row, "request_id": request_id}
        except DelegationError as exc:
            self._record_denial("favorite_add", "favorite", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("favorite_add", "favorite", err.detail_code, raw_token, request_id)
            raise err from None

    def delete_favorite(
        self,
        doctor_id: UUID,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> None:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True
                )
                db.execute(
                    text("SELECT delegation_delete_favorite(:doctor_id, :request_id)"),
                    {"doctor_id": doctor_id, "request_id": request_id},
                ).scalar_one()
        except DelegationError as exc:
            self._record_denial("favorite_remove", "favorite", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("favorite_remove", "favorite", err.detail_code, raw_token, request_id)
            raise err from None

    # ---- P04 Delegations ----

    def list_delegations(self, *, raw_token: str | None, request_id: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                row = db.execute(
                    text("SELECT delegation_list_mine(:request_id)"),
                    {"request_id": request_id},
                ).scalar_one()
                return {**row, "request_id": request_id}
        except DelegationError as exc:
            self._record_denial("delegation_list", "delegation", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegation_list", "delegation", err.detail_code, raw_token, request_id)
            raise err from None

    def create_delegation_request(
        self,
        body: dict[str, Any],
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> tuple[dict[str, Any], str]:
        canonical = {
            "beneficiary_patient_id": body.get("beneficiary_patient_id"),
            "delegate_user_id": body.get("delegate_user_id"),
            "authority": body.get("authority"),
            "rights": sorted(body.get("rights") or []),
            "evidence_file_id": body.get("evidence_file_id"),
            "valid_from": body.get("valid_from"),
            "expires_at": body.get("expires_at"),
        }
        payload = {
            **body,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True
                )
                row = db.execute(
                    text("SELECT delegation_request_create(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload, default=str), "request_id": request_id},
                ).scalar_one()
                etag = f'"{int(row["delegation"]["version"])}"'
                return {**row, "request_id": request_id}, etag
        except DelegationError as exc:
            self._record_denial("delegation_request", "delegation", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegation_request", "delegation", err.detail_code, raw_token, request_id)
            raise err from None

    def decide_delegation(
        self,
        delegation_id: UUID,
        *,
        decision: str,
        reason_code: str,
        revision: int,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> tuple[dict[str, Any], str]:
        action = "delegation_approve" if decision == "approve" else "delegation_decline"
        payload = {
            "decision": decision,
            "reason_code": reason_code.strip(),
            "expected_version": revision,
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="platform", csrf=csrf, origin=origin, mutate=True
                )
                row = db.execute(
                    text("SELECT delegation_admin_decide(:delegation_id, CAST(:body AS jsonb), :request_id)"),
                    {
                        "delegation_id": delegation_id,
                        "body": json.dumps(payload, default=str),
                        "request_id": request_id,
                    },
                ).scalar_one()
                etag = f'"{int(row["delegation"]["version"])}"'
                return {**row, "request_id": request_id}, etag
        except DelegationError as exc:
            self._record_denial(action, "delegation", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial(action, "delegation", err.detail_code, raw_token, request_id)
            raise err from None

    def revoke_delegation(
        self,
        delegation_id: UUID,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> None:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True
                )
                db.execute(
                    text("SELECT delegation_revoke(:delegation_id, :request_id)"),
                    {"delegation_id": delegation_id, "request_id": request_id},
                ).scalar_one()
        except DelegationError as exc:
            self._record_denial("delegation_revoke", "delegation", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegation_revoke", "delegation", err.detail_code, raw_token, request_id)
            raise err from None

    # ---- Delegated Booking & Visits ----

    def book_delegated_appointment(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        body: dict[str, Any],
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> tuple[dict[str, Any], str]:
        payload = {
            **body,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest({
                "op": "delegated_booking_create",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "body": body,
            }),
        }
        pending_error: DelegationError | None = None
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True
                )
                row = db.execute(
                    text("SELECT delegation_book_appointment(:clinic_id, :branch_id, CAST(:body AS jsonb), :request_id)"),
                    {
                        "clinic_id": clinic_id,
                        "branch_id": branch_id,
                        "body": json.dumps(payload, default=str),
                        "request_id": request_id,
                    },
                ).scalar_one()
                if isinstance(row, dict) and row.get("outcome") == "terms_changed":
                    pending_error = DelegationError(
                        "conflict",
                        detail_code="terms_changed",
                        current_terms=row.get("current_terms"),
                    )
                else:
                    etag = f'"{int(row["receipt"]["version"])}"'
                    return {**row, "request_id": request_id}, etag
        except DelegationError as exc:
            self._record_denial("delegated_booking_create", "appointment", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegated_booking_create", "appointment", err.detail_code, raw_token, request_id)
            raise err from None
        if pending_error is not None:
            raise pending_error
        raise DelegationError("unavailable")

    def list_delegated_appointments(
        self,
        delegation_id: UUID,
        *,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                row = db.execute(
                    text("SELECT delegation_list_appointments(:delegation_id, :request_id)"),
                    {"delegation_id": delegation_id, "request_id": request_id},
                ).scalar_one()
                return {**row, "request_id": request_id}
        except DelegationError as exc:
            self._record_denial("delegated_visits_list", "delegation", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegated_visits_list", "delegation", err.detail_code, raw_token, request_id)
            raise err from None

    def get_delegated_appointment(
        self,
        delegation_id: UUID,
        appointment_id: UUID,
        *,
        raw_token: str | None,
        request_id: str,
    ) -> tuple[dict[str, Any], str]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                row = db.execute(
                    text("SELECT delegation_get_appointment(:delegation_id, :appointment_id, :request_id)"),
                    {
                        "delegation_id": delegation_id,
                        "appointment_id": appointment_id,
                        "request_id": request_id,
                    },
                ).scalar_one()
                etag = f'"{int(row["receipt"]["version"])}"'
                return {**row, "request_id": request_id}, etag
        except DelegationError as exc:
            self._record_denial("delegated_visit_read", "appointment", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegated_visit_read", "appointment", err.detail_code, raw_token, request_id)
            raise err from None

    def cancel_delegated_appointment(
        self,
        delegation_id: UUID,
        appointment_id: UUID,
        body: dict[str, Any],
        *,
        revision: int,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> tuple[dict[str, Any], str]:
        payload = {**body, "revision": revision}
        pending_error: DelegationError | None = None
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True
                )
                row = db.execute(
                    text(
                        "SELECT delegation_cancel_appointment("
                        ":delegation_id, :appointment_id, CAST(:body AS jsonb), :request_id)"
                    ),
                    {
                        "delegation_id": delegation_id,
                        "appointment_id": appointment_id,
                        "body": json.dumps(payload, default=str),
                        "request_id": request_id,
                    },
                ).scalar_one()
                if isinstance(row, dict) and row.get("outcome") == "terms_changed":
                    pending_error = DelegationError(
                        "conflict",
                        detail_code="terms_changed",
                        current_terms=row.get("current_terms"),
                    )
                else:
                    etag = f'"{int(row["receipt"]["version"])}"'
                    return {**row, "request_id": request_id}, etag
        except DelegationError as exc:
            self._record_denial("delegated_visit_cancel", "appointment", exc.detail_code, raw_token, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("delegated_visit_cancel", "appointment", err.detail_code, raw_token, request_id)
            raise err from None
        if pending_error is not None:
            raise pending_error
        raise DelegationError("unavailable")
