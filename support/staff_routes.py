"""Internal staff authentication, RBAC, handoff queue, console, and ops routes."""
from __future__ import annotations

import hmac
import logging
import os
import time
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from sqlalchemy import select

from patient_accounts import PatientAccount, approve_account, deactivate_account
from security_controls import clear_login_failures, login_is_locked, record_login_failure, write_audit_event
from support import staff_auth
from support.api_common import HandoffStatusUpdate, StaffLogin, bearer_token, db_session, error_response, safe_account
from support.data_lifecycle import retention_policy, run_retention_purge
from support.handoff import get_handoff_case, list_pending_handoffs, update_handoff_status
from support.handoff_notifier import support_policy

logger = logging.getLogger(__name__)
router = APIRouter()
_SUPPORT_DIR = Path(__file__).resolve().parent


def _staff_mode() -> str:
    return os.getenv("STAFF_AUTH_MODE", "legacy").strip().lower()


def _authorize_staff(request: Request, permission: str = "patient:manage") -> JSONResponse | None:
    mode = _staff_mode()
    if mode == "named":
        factory = request.app.state.security_session_factory
        if factory is None:
            return error_response(request, 503, "security_store_unavailable", "Staff authentication is unavailable.")
        with factory() as db:
            account = staff_auth.identify(db, bearer_token(request))
            if account is None:
                return error_response(request, 401, "unauthorized_staff", "Valid staff credentials are required.")
            if permission not in staff_auth.ROLES[account.role]:
                return error_response(request, 403, "staff_forbidden", "Insufficient staff permissions.")
            request.state.staff_id = account.id
        return None
    configured = os.getenv("STAFF_REVIEW_TOKEN", "").strip()
    supplied = request.headers.get("X-Staff-Review-Key", "")
    if mode != "legacy" or not configured:
        return error_response(request, 503, "staff_review_not_configured", "Staff review access is not configured.")
    if not supplied or not hmac.compare_digest(configured, supplied):
        return error_response(request, 401, "unauthorized_staff", "Valid staff review credentials are required.")
    return None


def _staff_audit(db, request: Request, action: str) -> None:
    if request.state.staff_id is not None:
        staff_auth.audit(db, request.state.staff_id, action, request.state.request_id)


@router.get("/staff/auth-mode")
def staff_auth_mode(request: Request):
    mode = _staff_mode()
    if mode == "named":
        return {"mode": "named"}
    if mode == "legacy" and os.getenv("STAFF_REVIEW_TOKEN", "").strip():
        return {"mode": "legacy"}
    return error_response(request, 503, "staff_review_not_configured", "Staff access is not configured.")


@router.post("/staff/login")
def staff_login(payload: StaffLogin, request: Request):
    factory = request.app.state.security_session_factory
    if _staff_mode() != "named" or factory is None:
        return error_response(request, 503, "staff_review_not_configured", "Named staff access is not configured.")
    identifier = "staff:" + payload.username.strip().lower()
    with factory() as db:
        if login_is_locked(db, identifier):
            return error_response(request, 429, "login_throttled", "Too many failed attempts.")
        account, token = staff_auth.authenticate(db, payload.username, payload.password)
        if account is None:
            record_login_failure(db, identifier)
            return error_response(request, 401, "unauthorized_staff", "Invalid staff credentials.")
        clear_login_failures(db, identifier)
        staff_auth.audit(db, account.id, "login", request.state.request_id)
        return {"access_token": token, "role": account.role, "expires_in": 28800}


@router.post("/staff/logout")
def staff_logout(request: Request):
    denied = _authorize_staff(request, "handoff:read")
    if denied is not None:
        return denied
    if _staff_mode() != "named":
        return error_response(request, 503, "staff_review_not_configured", "Named staff access is not configured.")
    with request.app.state.security_session_factory() as db:
        staff_auth.revoke(db, bearer_token(request))
        _staff_audit(db, request, "logout")
    return {"status": "logged_out"}


@router.get("/staff/ops/metrics")
def staff_metrics(request: Request):
    if _staff_mode() != "named":
        return error_response(request, 503, "staff_review_not_configured", "Named staff access is required.")
    denied = _authorize_staff(request, "ops:read")
    if denied is not None:
        return denied
    with request.app.state.metrics_lock:
        counts = dict(request.app.state.metrics)
    return {
        "scope": "current_process",
        "uptime_seconds": int(time.monotonic() - request.app.state.started_at),
        "responses": counts,
        "graph_ready": request.app.state.graph is not None,
        "patient_database_ready": request.app.state.patient_session_factory is not None,
        "support_policy": support_policy(),
    }


@router.get("/staff/ops/metrics/prometheus")
def staff_metrics_prometheus(request: Request):
    if _staff_mode() != "named":
        return error_response(request, 503, "staff_review_not_configured", "Named staff access is required.")
    denied = _authorize_staff(request, "ops:read")
    if denied is not None:
        return denied
    with request.app.state.metrics_lock:
        counts = dict(request.app.state.metrics)
    uptime = int(time.monotonic() - request.app.state.started_at)
    graph_ready = 1 if request.app.state.graph is not None else 0
    db_ready = 1 if request.app.state.patient_session_factory is not None else 0
    lines = [
        "# HELP caredesk_uptime_seconds Process uptime in seconds.",
        "# TYPE caredesk_uptime_seconds gauge",
        f"caredesk_uptime_seconds {uptime}",
        "# HELP caredesk_graph_ready Whether the agent graph is initialized (1=ready, 0=not ready).",
        "# TYPE caredesk_graph_ready gauge",
        f"caredesk_graph_ready {graph_ready}",
        "# HELP caredesk_patient_db_ready Whether the patient database is initialized (1=ready, 0=not ready).",
        "# TYPE caredesk_patient_db_ready gauge",
        f"caredesk_patient_db_ready {db_ready}",
        "# HELP caredesk_http_responses_total HTTP responses grouped by status class.",
        "# TYPE caredesk_http_responses_total counter",
    ]
    for key in sorted(counts):
        status_class = key.replace("http_", "")
        lines.append(f'caredesk_http_responses_total{{status_class="{status_class}"}} {counts[key]}')
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@router.post("/staff/ops/retention-purge")
def staff_retention_purge(request: Request):
    denied = _authorize_staff(request, "ops:read")
    if denied is not None:
        return denied
    security_factory = request.app.state.security_session_factory
    if security_factory is None:
        return error_response(request, 503, "security_store_unavailable", "Security database is unavailable.")
    with security_factory() as security_db:
        deleted = run_retention_purge(security_db=security_db)
        write_audit_event(security_db, event_type="retention_purge_executed", request_id=request.state.request_id)
        _staff_audit(security_db, request, "ops:retention_purge")
    return {
        "status": "purged",
        "policy_days": retention_policy(),
        "deleted": deleted,
        "request_id": request.state.request_id,
    }


@router.get("/staff/pending-registrations")
def pending_registrations(request: Request):
    denied = _authorize_staff(request)
    if denied is not None:
        return denied
    with db_session(request) as db:
        accounts = db.scalars(
            select(PatientAccount).where(PatientAccount.status == "pending_review").order_by(PatientAccount.created_at)
        ).all()
        return {
            "items": [
                {
                    "account_id": row.id,
                    "full_name": row.full_name,
                    "email": row.email,
                    "phone": row.phone,
                    "created_at": row.created_at.isoformat(),
                }
                for row in accounts
            ],
            "request_id": request.state.request_id,
        }


@router.post("/staff/registrations/{account_id}/approve")
def approve_registration(account_id: int, request: Request):
    denied = _authorize_staff(request)
    if denied is not None:
        return denied
    with db_session(request) as db:
        try:
            account = approve_account(db, account_id)
        except ValueError:
            return error_response(request, 409, "registration_state_conflict", "The registration is not awaiting review.")
    if account is None:
        return error_response(request, 404, "registration_not_found", "Registration was not found.")
    with request.app.state.security_session_factory() as security_db:
        write_audit_event(security_db, event_type="staff_account_approved", request_id=request.state.request_id, target_account_id=account.id)
        _staff_audit(security_db, request, "patient:approve")
    return {"status": "approved", "patient": safe_account(account), "request_id": request.state.request_id}


@router.post("/staff/accounts/{account_id}/deactivate")
def deactivate_patient_account(account_id: int, request: Request):
    denied = _authorize_staff(request)
    if denied is not None:
        return denied
    with db_session(request) as db:
        account = deactivate_account(db, account_id)
    if account is None:
        return error_response(request, 404, "account_not_found", "Patient account was not found.")
    with request.app.state.security_session_factory() as security_db:
        write_audit_event(security_db, event_type="staff_account_deactivated", request_id=request.state.request_id, target_account_id=account.id)
        _staff_audit(security_db, request, "patient:deactivate")
    logger.info("Patient account deactivated by staff", extra={"request_id": request.state.request_id})
    return {"status": "deactivated", "patient": safe_account(account), "request_id": request.state.request_id}


# The console shell contains no credentials or patient data. All data requests
# still require staff authentication. The patient proxy does not expose it.
@router.get("/staff/console", include_in_schema=False)
@router.get("/staff/console/{asset}", include_in_schema=False)
def staff_console(request: Request, asset: str = "index.html"):
    if _staff_mode() != "named" and (_staff_mode() != "legacy" or not os.getenv("STAFF_REVIEW_TOKEN", "").strip()):
        return error_response(request, 503, "staff_review_not_configured", "Staff review access is not configured.")
    assets = {
        "index.html": ("staff_console.html", "text/html"),
        "console.js": ("staff_console.js", "text/javascript"),
        "console.css": ("staff_console.css", "text/css"),
    }
    if asset not in assets:
        return error_response(request, 404, "asset_not_found", "Asset not found.")
    filename, media_type = assets[asset]
    return FileResponse(
        _SUPPORT_DIR / filename,
        media_type=media_type,
        headers={
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        },
    )


# Internal staff queue: not exposed through the patient frontend proxy.
@router.get("/staff/handoffs")
def staff_handoffs(request: Request):
    denied = _authorize_staff(request, "handoff:read")
    if denied is not None:
        return denied
    items = list_pending_handoffs()
    return {"items": [{k: v for k, v in item.items() if k != "thread_ref"} for item in items]}


@router.get("/staff/handoffs/{case_id}")
def staff_handoff(case_id: str, request: Request):
    denied = _authorize_staff(request, "handoff:read")
    if denied is not None:
        return denied
    item = get_handoff_case(case_id)
    if item is None:
        return error_response(request, 404, "handoff_not_found", "Support case was not found.")
    return {"case": {k: v for k, v in item.items() if k != "thread_ref"}}


@router.patch("/staff/handoffs/{case_id}")
def staff_update_handoff(case_id: str, payload: HandoffStatusUpdate, request: Request):
    denied = _authorize_staff(request, "handoff:write")
    if denied is not None:
        return denied
    factory = request.app.state.security_session_factory
    if factory is None:
        return error_response(request, 503, "security_store_unavailable", "Staff audit storage is unavailable.")
    try:
        updated = update_handoff_status(case_id, payload.status)
    except ValueError:
        return error_response(request, 409, "handoff_state_conflict", "Invalid support case transition.")
    if not updated:
        return error_response(request, 404, "handoff_not_found", "Support case was not found.")
    with factory() as audit_db:
        write_audit_event(audit_db, event_type="staff_handoff_" + payload.status, request_id=request.state.request_id)
        _staff_audit(audit_db, request, "handoff:" + payload.status)
    return {"case_id": case_id, "status": payload.status}
