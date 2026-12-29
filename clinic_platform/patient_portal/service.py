"""Scoped PostgreSQL 16 service for Feature 010 (PAT-01 manage patient visits & direct P13 support)."""

from __future__ import annotations

import base64
from datetime import date, datetime
import hashlib
import hmac
import json
import secrets
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from clinic_platform.identity.sessions import IdentityError, resolve_session, verify_csrf_and_origin


_STATUS_BY_CODE = {
    "unauthorized": 401,
    "forbidden": 403,
    "not_found": 404,
    "conflict": 409,
    "idempotency_mismatch": 409,
    "stale_revision": 412,
    "validation_error": 422,
    "unavailable": 503,
}


class PatientPortalError(Exception):
    def __init__(self, code: str) -> None:
        self.code = "conflict" if code == "idempotency_mismatch" else code
        self.detail_code = code
        self.status = _STATUS_BY_CODE.get(code, 503)
        super().__init__(code)


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical_digest(payload: dict) -> str:
    return _sha256_hex(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str))


def _sql_error(exc: DBAPIError) -> PatientPortalError:
    raw = str(getattr(exc, "orig", exc)).splitlines()[0].strip()
    if raw in _STATUS_BY_CODE:
        return PatientPortalError(raw)
    return PatientPortalError("unavailable")


class PatientPortalService:
    """Self-only patient appointment listings and direct P13 support tickets (013 fixture boundary)."""

    def __init__(self, engine: Engine, trusted_origins: frozenset[str], *, cursor_secret: bytes | None = None) -> None:
        self.engine = engine
        self.trusted_origins = trusted_origins
        self._cursor_secret = cursor_secret or secrets.token_bytes(32)

    def _encode_cursor(self, actor_id: str, filter_digest: str, starts_at: str, appointment_id: str) -> str:
        payload = json.dumps(
            {"u": actor_id, "f": filter_digest, "s": starts_at, "i": appointment_id},
            separators=(",", ":"),
        ).encode("utf-8")
        sig = hmac.new(self._cursor_secret, payload, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(payload + b"." + sig).decode("ascii")

    def _decode_cursor(self, cursor: str, actor_id: str, filter_digest: str) -> tuple[datetime, UUID]:
        try:
            raw = base64.urlsafe_b64decode(cursor.encode("ascii"))
            if len(raw) <= 33 or raw[-33:-32] != b".":
                raise PatientPortalError("validation_error")
            payload, sig = raw[:-33], raw[-32:]
            expected_sig = hmac.new(self._cursor_secret, payload, hashlib.sha256).digest()
            if not hmac.compare_digest(sig, expected_sig):
                raise PatientPortalError("validation_error")
            data = json.loads(payload.decode("utf-8"))
            if data.get("u") != actor_id or data.get("f") != filter_digest:
                raise PatientPortalError("validation_error")
            starts_at = datetime.fromisoformat(str(data["s"]).replace("Z", "+00:00"))
            appt_id = UUID(str(data["i"]))
            return starts_at, appt_id
        except PatientPortalError:
            raise
        except Exception:
            raise PatientPortalError("validation_error") from None

    def _record_denial(self, action: str, resource_type: str, reason: str, request_id: str) -> None:
        try:
            with self.engine.begin() as db:
                db.execute(
                    text("SELECT patient_portal_record_denial(:action, :resource_type, :reason, :request_id)"),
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
        csrf: str | None = None,
        origin: str | None = None,
        mutate: bool = False,
    ):
        session = resolve_session(db, raw_token, touch=True)
        if session is None:
            raise PatientPortalError("unauthorized")
        if session.audience != "patient":
            raise PatientPortalError("forbidden")
        if mutate:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise PatientPortalError(exc.code) from None
        return session

    def list_my_appointments(
        self,
        *,
        bucket: str,
        clinic_id: UUID | None,
        status: str | None,
        from_date: date | None,
        to_date: date | None,
        cursor: str | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict:
        if bucket not in {"upcoming", "past", "all"}:
            raise PatientPortalError("validation_error")
        if from_date and to_date and to_date < from_date:
            raise PatientPortalError("validation_error")
        filter_digest = _canonical_digest({
            "bucket": bucket,
            "clinic_id": str(clinic_id) if clinic_id else None,
            "status": status,
            "from_date": from_date.isoformat() if from_date else None,
            "to_date": to_date.isoformat() if to_date else None,
        })
        try:
            with self.engine.begin() as db:
                session = self._authenticate(db, raw_token, mutate=False)
                cursor_starts_at: datetime | None = None
                cursor_id: UUID | None = None
                if cursor:
                    cursor_starts_at, cursor_id = self._decode_cursor(cursor, str(session.actor_id), filter_digest)
                row = db.execute(
                    text(
                        "SELECT patient_portal_list_appointments("
                        ":bucket, :clinic_id, :status, :from_date, :to_date, "
                        ":cursor_starts_at, :cursor_id, :limit, :request_id)"
                    ),
                    {
                        "bucket": bucket,
                        "clinic_id": clinic_id,
                        "status": status,
                        "from_date": from_date,
                        "to_date": to_date,
                        "cursor_starts_at": cursor_starts_at,
                        "cursor_id": cursor_id,
                        "limit": limit,
                        "request_id": request_id,
                    },
                ).scalar_one()
        except PatientPortalError as exc:
            self._record_denial("patient_visits_list", "patient", exc.code, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("patient_visits_list", "patient", err.code, request_id)
            raise err from None

        next_cursor = None
        if row.get("has_more") and row.get("last_starts_at") and row.get("last_id"):
            next_cursor = self._encode_cursor(
                str(row["subject_user_id"]),
                filter_digest,
                str(row["last_starts_at"]),
                str(row["last_id"]),
            )
        return {
            "subject_user_id": row["subject_user_id"],
            "patient_id": row["patient_id"],
            "bucket": row["bucket"],
            "items": row["items"],
            "next_cursor": next_cursor,
            "generated_at": row["generated_at"],
            "request_id": request_id,
        }

    def create_ticket(
        self,
        body: dict,
        *,
        locale: str,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict:
        canonical = {
            "kind": body.get("kind"),
            "summary": (body.get("summary") or "").strip(),
            "clinic_id": body.get("clinic_id"),
            "branch_id": body.get("branch_id"),
            "appointment_id": body.get("appointment_id"),
        }
        payload = {
            **canonical,
            "locale": locale,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT patient_portal_create_ticket(CAST(:body AS jsonb), :request_id)"),
                    {"body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PatientPortalError as exc:
            self._record_denial("support_ticket_create", "support_ticket", exc.code, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("support_ticket_create", "support_ticket", err.code, request_id)
            raise err from None

    def list_tickets(
        self,
        *,
        status: str | None,
        limit: int,
        raw_token: str | None,
        request_id: str,
    ) -> dict:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, mutate=False)
                result = db.execute(
                    text("SELECT patient_portal_list_tickets(:status, :limit, :request_id)"),
                    {"status": status, "limit": limit, "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}
        except PatientPortalError as exc:
            self._record_denial("support_ticket_read", "support_ticket", exc.code, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("support_ticket_read", "support_ticket", err.code, request_id)
            raise err from None

    def get_ticket(self, ticket_id: UUID, *, raw_token: str | None, request_id: str) -> tuple[dict, str]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, mutate=False)
                ticket = db.execute(
                    text("SELECT patient_portal_get_ticket(:ticket_id, :request_id)"),
                    {"ticket_id": ticket_id, "request_id": request_id},
                ).scalar_one()
                return {**ticket, "request_id": request_id}, f'"{int(ticket["version"])}"'
        except PatientPortalError as exc:
            self._record_denial("support_ticket_read", "support_ticket", exc.code, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("support_ticket_read", "support_ticket", err.code, request_id)
            raise err from None

    def reply_ticket(
        self,
        ticket_id: UUID,
        *,
        body_text: str,
        revision: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> tuple[dict, str]:
        canonical = {"ticket_id": str(ticket_id), "body": body_text.strip()}
        payload = {
            "body": body_text.strip(),
            "expected_version": revision,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT patient_portal_reply_ticket(:ticket_id, CAST(:body AS jsonb), :request_id)"),
                    {"ticket_id": ticket_id, "body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}, f'"{int(result["ticket"]["version"])}"'
        except PatientPortalError as exc:
            self._record_denial("support_ticket_reply", "support_ticket", exc.code, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("support_ticket_reply", "support_ticket", err.code, request_id)
            raise err from None

    def close_ticket(
        self,
        ticket_id: UUID,
        *,
        locale: str,
        revision: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> tuple[dict, str]:
        canonical = {"ticket_id": str(ticket_id), "action": "close"}
        payload = {
            "expected_version": revision,
            "locale": locale,
            "key_digest": _sha256_hex(idempotency_key),
            "request_digest": _canonical_digest(canonical),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token, csrf=csrf, origin=origin, mutate=True)
                result = db.execute(
                    text("SELECT patient_portal_close_ticket(:ticket_id, CAST(:body AS jsonb), :request_id)"),
                    {"ticket_id": ticket_id, "body": json.dumps(payload), "request_id": request_id},
                ).scalar_one()
                return {**result, "request_id": request_id}, f'"{int(result["ticket"]["version"])}"'
        except PatientPortalError as exc:
            self._record_denial("support_ticket_close", "support_ticket", exc.code, request_id)
            raise
        except DBAPIError as exc:
            err = _sql_error(exc)
            self._record_denial("support_ticket_close", "support_ticket", err.code, request_id)
            raise err from None
