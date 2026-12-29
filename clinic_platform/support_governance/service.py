"""Transactional PostgreSQL 16 support governance & pilot oversight service (Feature 013 — OPS-02)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import os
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

_DEFAULT_FALLBACK = {
    "fallback_contact_ar": "تواصل مباشرة مع مكتب الاستقبال أو خط دعم CareDesk المعتمد: +20220001900",
    "fallback_contact_en": "Contact the clinic reception directly or CareDesk approved support line: +20220001900",
    "staffed_hours": {
        "tz": "Africa/Cairo",
        "days": ["sat", "sun", "mon", "tue", "wed", "thu"],
        "open": "09:00",
        "close": "21:00",
    },
}


class SupportGovernanceError(Exception):
    def __init__(
        self,
        code: str,
        *,
        detail_code: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail_code or code)
        self.code = code
        self.detail_code = detail_code or code
        self.status = ERRORS.get(code, 503)
        self.extra = extra or {}


_CUSTOM_DB_ERRORS: tuple[tuple[str, str, str], ...] = (
    ("idempotency_mismatch", "conflict", "idempotency_mismatch"),
    ("fallback_owner_unconfigured", "unavailable", "fallback_owner_unconfigured"),
    ("platform_ticket_metadata_only", "conflict", "platform_ticket_metadata_only"),
    ("platform_kill_switch_active", "conflict", "platform_kill_switch_active"),
    ("self_approval_forbidden", "forbidden", "self_approval_forbidden"),
    ("mfa_required", "mfa_required", "mfa_required"),
)


def _map_db_error(exc: SQLAlchemyError) -> SupportGovernanceError:
    raw = str(getattr(exc, "orig", exc))
    for needle, code, detail in _CUSTOM_DB_ERRORS:
        if needle in raw:
            return SupportGovernanceError(code, detail_code=detail)
    code = ClinicDirectoryService._safe_database_error(exc)
    return SupportGovernanceError(code)


@dataclass
class SupportGovernanceService:
    engine: Engine
    trusted_origins: frozenset[str]
    delivery_disabled: bool = False

    def _is_delivery_disabled(self) -> bool:
        if self.delivery_disabled:
            return True
        return os.getenv("SUPPORT_DELIVERY_DISABLED", "").strip().lower() == "true"

    def _deny(
        self, action: str, resource_type: str, reason: str, raw_token: str | None, request_id: str
    ) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT support_gov_record_denial(:action, :resource, :reason, :req)"),
                    {
                        "action": action,
                        "resource": resource_type,
                        "reason": reason,
                        "req": request_id,
                    },
                )
        except SQLAlchemyError:
            logger.warning("Support governance audit unavailable", extra={"request_id": request_id})

    def _authenticate(
        self,
        db,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        write: bool,
        allowed_audiences: tuple[str, ...] = ("patient", "staff", "platform"),
    ):
        session = resolve_session(db, raw_token, expected_audience=None, touch=False)
        if session is None:
            raise SupportGovernanceError("unauthorized")
        if session.audience not in allowed_audiences:
            raise SupportGovernanceError("forbidden")
        if write:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise SupportGovernanceError(exc.code) from None
        return session

    def _touch(self, db) -> None:
        if not db.scalar(text("SELECT identity_touch_session()")):
            raise SupportGovernanceError("unauthorized")

    def _lookup_fallback(self, clinic_id: UUID | None, branch_id: UUID | None, locale: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                res = db.scalar(
                    text("SELECT support_gov_get_fallback_contact(:clinic, :branch, :locale)"),
                    {"clinic": clinic_id, "branch": branch_id, "locale": locale},
                )
                if isinstance(res, dict):
                    return res
        except SQLAlchemyError:
            pass
        return dict(_DEFAULT_FALLBACK)

    # ------------------------------------------------------------------
    # Routing configuration (branch default owner, shift manager, fallback)
    # ------------------------------------------------------------------

    def upsert_routing_config(
        self,
        clinic_id: UUID,
        branch_id: UUID | None,
        payload: dict[str, Any],
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff", "platform"),
                )
                result = db.scalar(
                    text("SELECT support_gov_upsert_routing_config(:clinic, :branch, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "body": json.dumps(payload, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_update", "operational_alert", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_update", "operational_alert", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # US1: Durable support case / handoff intake & listing
    # ------------------------------------------------------------------

    def create_case(
        self,
        payload: dict[str, Any],
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        clinic_id = UUID(str(payload["clinic_id"])) if payload.get("clinic_id") else None
        branch_id = UUID(str(payload["branch_id"])) if payload.get("branch_id") else None
        locale = str(payload.get("locale") or "en-EG")
        enriched = {
            **payload,
            "delivery_disabled": self._is_delivery_disabled(),
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({"op": "support_case_create", "body": payload}),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                )
                result = db.scalar(
                    text("SELECT support_gov_create_case(CAST(:body AS jsonb), :req)"),
                    {"body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_create", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_create", "support_ticket", mapped.code, raw_token, request_id)
            if mapped.code == "unavailable":
                mapped.extra = self._lookup_fallback(clinic_id, branch_id, locale)
            raise mapped from None

    def list_cases(
        self,
        *,
        clinic_id: UUID | None,
        branch_id: UUID | None,
        status: str | None,
        overdue_only: bool,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT support_gov_list_cases(:clinic, :branch, :status, :overdue, :limit, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "status": status,
                        "overdue": overdue_only,
                        "limit": limit,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_read", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_read", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None

    def get_case(
        self,
        case_id: UUID,
        *,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False)
                result = db.scalar(
                    text("SELECT support_gov_get_case(:case_id, :req)"),
                    {"case_id": case_id, "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_read", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_read", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # US2: Case update, reassignment, internal/requester replies, escalation
    # ------------------------------------------------------------------

    def update_case(
        self,
        case_id: UUID,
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
                "op": "support_case_update",
                "case_id": str(case_id),
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff", "platform"),
                )
                result = db.scalar(
                    text("SELECT support_gov_update_case(:case_id, CAST(:body AS jsonb), :req)"),
                    {"case_id": case_id, "body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_update", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_update", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None

    def add_reply(
        self,
        case_id: UUID,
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
                "op": "support_case_reply",
                "case_id": str(case_id),
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True)
                result = db.scalar(
                    text("SELECT support_gov_add_reply(:case_id, CAST(:body AS jsonb), :req)"),
                    {"case_id": case_id, "body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_reply", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_reply", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None

    def escalate_overdue(
        self,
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
            "request_digest": canonical_digest({"op": "support_case_escalate", "body": payload}),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff", "platform"),
                )
                result = db.scalar(
                    text("SELECT support_gov_escalate_overdue(CAST(:body AS jsonb), :req)"),
                    {"body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_case_escalate", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_case_escalate", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # US3: Temporary scoped support grants & immediate revocation
    # ------------------------------------------------------------------

    def create_grant(
        self,
        case_id: UUID,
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
                "op": "support_grant_create",
                "case_id": str(case_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff", "platform"),
                )
                result = db.scalar(
                    text("SELECT support_gov_create_grant(:case_id, CAST(:body AS jsonb), :req)"),
                    {"case_id": case_id, "body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_grant_create", "support_grant", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_grant_create", "support_grant", mapped.code, raw_token, request_id)
            raise mapped from None

    def revoke_grant(
        self,
        grant_id: UUID,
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
                "op": "support_grant_revoke",
                "grant_id": str(grant_id),
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff", "platform"),
                )
                result = db.scalar(
                    text("SELECT support_gov_revoke_grant(:grant_id, CAST(:body AS jsonb), :req)"),
                    {"grant_id": grant_id, "body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_grant_revoke", "support_grant", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_grant_revoke", "support_grant", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # R07 alerts/notices, T12 notification retry, R06 branch activity
    # ------------------------------------------------------------------

    def list_branch_alerts(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        *,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("staff",),
                )
                result = db.scalar(
                    text("SELECT support_gov_list_branch_alerts(:clinic, :branch, :limit, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "limit": limit, "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_inbox_read", "notification", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_inbox_read", "notification", mapped.code, raw_token, request_id)
            raise mapped from None

    def ack_branch_alert(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        alert_id: UUID,
        *,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        enriched = {
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "support_alert_ack",
                "clinic_id": str(clinic_id),
                "branch_id": str(branch_id),
                "alert_id": str(alert_id),
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff",),
                )
                result = db.scalar(
                    text("SELECT support_gov_ack_branch_alert(:clinic, :branch, :alert, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "alert": alert_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_inbox_ack", "notification", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_inbox_ack", "notification", mapped.code, raw_token, request_id)
            raise mapped from None

    def process_notification_retry(
        self,
        notification_id: UUID,
        payload: dict[str, Any],
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("staff", "platform"),
                )
                result = db.scalar(
                    text("SELECT support_gov_process_notification_retry(:notif, CAST(:body AS jsonb), :req)"),
                    {"notif": notification_id, "body": json.dumps(payload, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_inbox_ack", "notification", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_inbox_ack", "notification", mapped.code, raw_token, request_id)
            raise mapped from None

    def list_clinic_audit(
        self,
        clinic_id: UUID,
        *,
        branch_id: UUID | None,
        actor_filter: UUID | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("staff",),
                )
                result = db.scalar(
                    text("SELECT support_gov_list_clinic_audit(:clinic, :branch, :actor_filter, :limit, :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "actor_filter": actor_filter,
                        "limit": limit,
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_activity_read", "operational_alert", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_activity_read", "operational_alert", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # Minimum pilot platform oversight (A01, A04, A10, A11, A12)
    # ------------------------------------------------------------------

    def get_admin_overview(self, *, raw_token: str | None, request_id: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("platform",),
                )
                result = db.scalar(text("SELECT support_gov_admin_overview(:req)"), {"req": request_id})
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_overview_read", "operational_alert", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_overview_read", "operational_alert", mapped.code, raw_token, request_id)
            raise mapped from None

    def get_admin_health(
        self, *, ai_available: bool, raw_token: str | None, request_id: str
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("platform",),
                )
                result = db.scalar(
                    text("SELECT support_gov_admin_health(:ai_ok, :req)"),
                    {"ai_ok": ai_available, "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_health_read", "operational_alert", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_health_read", "operational_alert", mapped.code, raw_token, request_id)
            raise mapped from None

    def list_feature_flags(self, *, raw_token: str | None, request_id: str) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("platform",),
                )
                result = db.scalar(text("SELECT support_gov_list_flags(:req)"), {"req": request_id})
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_overview_read", "feature_flag", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_overview_read", "feature_flag", mapped.code, raw_token, request_id)
            raise mapped from None

    def upsert_feature_flag(
        self,
        payload: dict[str, Any],
        *,
        expected_version: int | None,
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
                "op": "support_flag_update",
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    write=True,
                    allowed_audiences=("platform",),
                )
                result = db.scalar(
                    text("SELECT support_gov_upsert_flag(CAST(:body AS jsonb), :req)"),
                    {"body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_flag_update", "feature_flag", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_flag_update", "feature_flag", mapped.code, raw_token, request_id)
            raise mapped from None

    def list_admin_audit(
        self,
        *,
        clinic_id: UUID | None,
        ticket_id: UUID | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("platform",),
                )
                result = db.scalar(
                    text("SELECT support_gov_admin_audit(:clinic, :ticket, :limit, :req)"),
                    {"clinic": clinic_id, "ticket": ticket_id, "limit": limit, "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_activity_read", "operational_alert", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_activity_read", "operational_alert", mapped.code, raw_token, request_id)
            raise mapped from None

    def list_admin_users(
        self,
        *,
        q: str | None,
        status: str | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(
                    db,
                    raw_token=raw_token,
                    csrf=None,
                    origin=None,
                    write=False,
                    allowed_audiences=("platform",),
                )
                result = db.scalar(
                    text("SELECT support_gov_admin_users(:q, :status, :limit, :req)"),
                    {"q": q, "status": status, "limit": limit, "req": request_id},
                )
                self._touch(db)
                return result
        except SupportGovernanceError as exc:
            self._deny("support_overview_read", "user", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("support_overview_read", "user", mapped.code, raw_token, request_id)
            raise mapped from None
