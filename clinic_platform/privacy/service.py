"""Scoped PostgreSQL 16 service for Feature 011 (PAT-02 fulfil privacy rights)."""

from __future__ import annotations

import hashlib
import json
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
    "expired": 410,
    "stale_revision": 412,
    "validation_error": 422,
    "unavailable": 503,
}


class PrivacyError(Exception):
    def __init__(self, code: str) -> None:
        self.code = "conflict" if code == "idempotency_mismatch" else code
        self.detail_code = code
        self.status = _STATUS_BY_CODE.get(code, 503)
        super().__init__(code)


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical_digest(payload: dict) -> str:
    return _sha256_hex(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str))


def _sql_error(exc: DBAPIError) -> PrivacyError:
    orig = getattr(exc, "orig", exc)
    sqlstate = getattr(orig, "sqlstate", None)
    if sqlstate == "P0001":
        diag = getattr(orig, "diag", None)
        primary = (getattr(diag, "message_primary", None) or str(orig).splitlines()[0]).strip()
        if primary in _STATUS_BY_CODE:
            return PrivacyError(primary)
    if sqlstate in {"23505", "23P01"}:
        return PrivacyError("conflict")
    if sqlstate in {"22P02", "22003", "22007", "23514", "23503"}:
        return PrivacyError("validation_error")
    raw = str(orig).splitlines()[0].strip()
    if raw in _STATUS_BY_CODE:
        return PrivacyError(raw)
    return PrivacyError("unavailable")


class PrivacyService:
    """Enforces patient privacy rights, atomic single-use exports, legal holds, retention and tombstone replay."""

    def __init__(self, engine: Engine, trusted_origins: frozenset[str]) -> None:
        self.engine = engine
        self.trusted_origins = trusted_origins

    def _record_denial(
        self,
        action: str,
        resource_type: str,
        reason: str,
        request_id: str,
        raw_token: str | None = None,
    ) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT privacy_record_denial(:action, :resource_type, :reason, :request_id)"),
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
        session = resolve_session(db, raw_token, touch=True)
        if session is None:
            raise PrivacyError("unauthorized")
        if session.audience != expected_audience:
            raise PrivacyError("forbidden")
        if mutate:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise PrivacyError(exc.code) from None
        return session

    # ------------------------------------------------------------------
    # Patient ME endpoints
    # ------------------------------------------------------------------

    def list_consents(self, *, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                result = db.execute(
                    text("SELECT privacy_list_consents(:request_id)"),
                    {"request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_read", "consent", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_read", "consent", err.code, request_id, raw_token)
            raise err from None

    def record_consent(
        self,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "purpose": (body.get("purpose") or "").strip(),
            "decision": (body.get("decision") or "").strip(),
            "policy_version": (body.get("policy_version") or "2026-12-v1").strip(),
        }
        payload = {
            **canonical,
            "proof_digest": _canonical_digest({**canonical, "request_id": request_id, "key": idempotency_key}),
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_record_consent(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_consent_record", "consent", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_consent_record", "consent", err.code, request_id, raw_token)
            raise err from None

    def check_send_permitted(self, patient_id: UUID, purpose: str) -> dict:
        """Deterministic consent check verifying optional sends honor latest withdrawal and erasure tombstones."""
        try:
            with self.engine.begin() as db:
                return db.execute(
                    text("SELECT privacy_check_send_permitted(:patient_id, :purpose)"),
                    {"patient_id": patient_id, "purpose": purpose},
                ).scalar_one()
        except DBAPIError as exc:
            raise _sql_error(exc) from None

    def correct_contact(
        self,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "phone": body.get("phone"),
            "display_name": body.get("display_name"),
            "reason": (body.get("reason") or "").strip(),
        }
        payload = {
            **canonical,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_correct_contact(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_contact_correct", "patient", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_contact_correct", "patient", err.code, request_id, raw_token)
            raise err from None

    def create_request(
        self,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "kind": (body.get("kind") or "").strip(),
            "note": (body.get("note") or "").strip(),
        }
        payload = {
            **canonical,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_create_request(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_create", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_create", "privacy_request", err.code, request_id, raw_token)
            raise err from None

    def list_requests(self, *, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                result = db.execute(
                    text("SELECT privacy_list_requests(:request_id)"),
                    {"request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_read", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_read", "privacy_request", err.code, request_id, raw_token)
            raise err from None

    def get_request(self, req_id: UUID, *, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                result = db.execute(
                    text("SELECT privacy_get_request(:req_id, :request_id)"),
                    {"req_id": req_id, "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_read", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_read", "privacy_request", err.code, request_id, raw_token)
            raise err from None

    def download_export(self, file_id: UUID, *, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", mutate=False)
                result = db.execute(
                    text("SELECT privacy_download_export(:file_id, :request_id)"),
                    {"file_id": file_id, "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_export_download", "file", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_export_download", "file", err.code, request_id, raw_token)
            raise err from None

    def reissue_export(
        self,
        req_id: UUID,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {"privacy_request_id": str(req_id), "action": "reissue"}
        payload = {
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="patient", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_reissue_export(:req_id, CAST(:body AS jsonb), :request_id)"),
                    {"req_id": req_id, "body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_export_reissue", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_export_reissue", "privacy_request", err.code, request_id, raw_token)
            raise err from None

    # ------------------------------------------------------------------
    # Admin ADM / AUD endpoints (platform_super_admin + fresh MFA <= 15m)
    # ------------------------------------------------------------------

    def admin_list_requests(
        self, *, status: str | None, limit: int, raw_token: str | None, request_id: str
    ) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", mutate=False)
                result = db.execute(
                    text("SELECT privacy_admin_list_requests(:status, :limit, :request_id)"),
                    {"status": status, "limit": limit, "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_read", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_read", "privacy_request", err.code, request_id, raw_token)
            raise err from None

    def admin_apply_decision(
        self,
        req_id: UUID,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "privacy_request_id": str(req_id),
            "decision": (body.get("decision") or "").strip(),
            "reason": (body.get("reason") or "").strip(),
        }
        payload = {
            **canonical,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_admin_apply_decision(:req_id, CAST(:body AS jsonb), :request_id)"),
                    {"req_id": req_id, "body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_decision_apply", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_decision_apply", "privacy_request", err.code, request_id, raw_token)
            raise err from None

    def admin_list_holds(self, *, include_released: bool, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", mutate=False)
                result = db.execute(
                    text("SELECT privacy_admin_list_holds(:include_released, :request_id)"),
                    {"include_released": include_released, "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_read", "legal_hold", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_read", "legal_hold", err.code, request_id, raw_token)
            raise err from None

    def admin_create_hold(
        self,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "clinic_id": body.get("clinic_id"),
            "subject_user_id": body.get("subject_user_id"),
            "resource_type": (body.get("resource_type") or "").strip(),
            "resource_id": body.get("resource_id"),
            "authority_ref": (body.get("authority_ref") or "").strip(),
            "scope_reason": (body.get("scope_reason") or "").strip(),
            "review_at": body.get("review_at"),
        }
        payload = {
            **canonical,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_admin_create_hold(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload, default=str), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_hold_create", "legal_hold", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_hold_create", "legal_hold", err.code, request_id, raw_token)
            raise err from None

    def admin_release_hold(
        self,
        hold_id: UUID,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "hold_id": str(hold_id),
            "release_reason": (body.get("release_reason") or "").strip(),
        }
        payload = {
            **canonical,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_admin_release_hold(:hold_id, CAST(:body AS jsonb), :request_id)"),
                    {"hold_id": hold_id, "body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_hold_release", "legal_hold", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_hold_release", "legal_hold", err.code, request_id, raw_token)
            raise err from None

    def admin_list_retention_rules(self, *, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", mutate=False)
                result = db.execute(
                    text("SELECT privacy_admin_list_retention_rules(:request_id)"),
                    {"request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_request_read", "retention_rule", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_request_read", "retention_rule", err.code, request_id, raw_token)
            raise err from None

    def admin_create_retention_rule(
        self,
        body: dict,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "clinic_id": body.get("clinic_id"),
            "class": (body.get("class") or "").strip(),
            "purpose": (body.get("purpose") or "").strip(),
            "days": body.get("days"),
            "disposition": (body.get("disposition") or "").strip(),
            "valid_from": body.get("valid_from"),
            "valid_until": body.get("valid_until"),
        }
        payload = {
            **canonical,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_admin_create_retention_rule(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload, default=str), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_retention_create", "retention_rule", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_retention_create", "retention_rule", err.code, request_id, raw_token)
            raise err from None

    def admin_replay_tombstones(
        self,
        body: dict,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT privacy_admin_replay_tombstones(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(body, default=str), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_tombstone_replay", "erasure_tombstone", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_tombstone_replay", "erasure_tombstone", err.code, request_id, raw_token)
            raise err from None

    def check_retrieval_access(
        self, resource_type: str, resource_ref: str, *, subject_user_id: UUID | None = None
    ) -> dict:
        """Deterministic retrieval/index/attachment gate verifying tombstones and legal-hold restriction."""
        try:
            with self.engine.begin() as db:
                return db.execute(
                    text(
                        "SELECT privacy_admin_check_retrieval_access("
                        ":resource_type, :resource_ref, :subject_user_id)"
                    ),
                    {
                        "resource_type": resource_type,
                        "resource_ref": resource_ref,
                        "subject_user_id": subject_user_id,
                    },
                ).scalar_one()
        except DBAPIError as exc:
            raise _sql_error(exc) from None

    def admin_list_audit(self, *, limit: int, raw_token: str | None, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, expected_audience="platform", mutate=False)
                result = db.execute(
                    text("SELECT privacy_admin_list_audit(:limit, :request_id)"),
                    {"limit": limit, "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PrivacyError as exc:
            self._record_denial("privacy_audit_read", "privacy_request", exc.code, request_id, raw_token)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("privacy_audit_read", "privacy_request", err.code, request_id, raw_token)
            raise err from None
