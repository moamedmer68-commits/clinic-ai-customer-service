import hmac
import logging
import os
import re
import sqlite3
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from patient_accounts import (
    account_for_token, approve_account, authenticate_and_create_session,
    confirm_password_reset, create_password_reset_token,
    create_pending_account, deactivate_account, initialize_database, make_engine, revoke_token, session_factory,
)
from security_controls import (
    check_and_record_rate_limit, clear_login_failures, initialize_security_tables, login_is_locked,
    record_login_failure, security_session_factory, write_audit_event,
)

load_dotenv()

from agent import DoctorAppointmentAgent, _is_arabic, _escalate
from support import staff_auth
from support.checkpointer import build_checkpointer
from support.data_lifecycle import delete_patient_data, export_patient_data, retention_policy, run_retention_purge
from support.handoff import detect_escalation_trigger, get_handoff_case, list_pending_handoffs, update_handoff_status
from support.handoff_notifier import support_policy
from support.recovery_delivery import build_recovery_notifier
from data_models.models import DateTimeModel, IdentificationNumberModel
from support.pending_actions import (
    cancel_pending_action,
    claim_pending_action,
    classify_confirmation,
    finish_pending_action,
    format_pending_action,
    get_pending_action,
)
from toolkit.toolkits import cancel_appointment, reschedule_appointment, set_appointment
from utils.session import make_thread_id


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s",
)
logger = logging.getLogger(__name__)

_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,64}")
_SUCCESS_RESULTS = {
    "book": "Successfully done",
    "cancel": "Successfully cancelled",
    "reschedule": "Successfully rescheduled for the desired time",
}


class UserQuery(BaseModel):
    id_number: int = Field(..., ge=1000000, le=99999999)
    messages: str = Field(..., min_length=1, max_length=10_000)
    session_id: str | None = Field(default=None, min_length=1, max_length=128)


class PatientRegistration(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=254)
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value


class PatientLogin(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=12, max_length=128)


class StaffLogin(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=128)


class HandoffStatusUpdate(BaseModel):
    status: Literal["acknowledged", "resolved", "cancelled"]


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = "-"
        return True


logger.addFilter(RequestIdFilter())
for _handler in logging.getLogger().handlers:
    _handler.addFilter(RequestIdFilter())


def _unauthenticated_local_dev_allowed() -> bool:
    return os.getenv("ALLOW_UNAUTHENTICATED_LOCAL_DEV", "").strip().lower() == "true"


def _error_response(request: Request, status_code: int, code: str, message: str, details=None) -> JSONResponse:
    body = {"error": {"code": code, "message": message}, "request_id": request.state.request_id}
    if details is not None:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


def _build_graph() -> tuple[object, object]:
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is not configured")
    checkpointer, close_fn = build_checkpointer()
    try:
        return DoctorAppointmentAgent().workflow(checkpointer=checkpointer), close_fn
    except Exception:
        close_fn()
        raise


def _perform_pending_action(action: dict, patient_id: int) -> str:
    """Execute only the validated, stored action payload—not fresh LLM arguments."""
    payload = action["payload"]
    operation = action["operation"]
    identification = IdentificationNumberModel(id=patient_id)
    if operation == "book":
        return set_appointment.invoke({
            "desired_date": DateTimeModel(date=payload["desired_date"]),
            "id_number": identification,
            "doctor_name": payload["doctor_name"],
        })
    if operation == "cancel":
        return cancel_appointment.invoke({
            "date": DateTimeModel(date=payload["date"]),
            "id_number": identification,
            "doctor_name": payload["doctor_name"],
        })
    if operation == "reschedule":
        return reschedule_appointment.invoke({
            "old_date": DateTimeModel(date=payload["old_date"]),
            "new_date": DateTimeModel(date=payload["new_date"]),
            "id_number": identification,
            "doctor_name": payload["doctor_name"],
        })
    raise ValueError("Unsupported pending appointment action")


def _record_pending_turn(graph, config: dict, user_text: str, answer: str) -> dict:
    """Persist the confirmation turn in the existing conversation checkpoint."""
    try:
        graph.update_state(
            config,
            {
                "messages": [
                    HumanMessage(content=user_text),
                    AIMessage(content=answer, name="booking_node"),
                ],
                "next": "",
                "query": user_text,
                "current_reasoning": "Appointment mutation handled by deterministic confirmation service.",
                "escalation_case_id": "",
                "escalation_status": "",
                "escalation_trigger": "",
            },
        )
        snapshot = graph.get_state(config)
        values = getattr(snapshot, "values", None)
        if isinstance(values, dict):
            return values
    except Exception:
        # A successful appointment write must not be re-executed just because
        # persisting the displayed response failed. The action has already been
        # claimed and finalized in the pending-action database.
        logger.error("Could not persist deterministic confirmation turn")
    return {
        "messages": [
            HumanMessage(content=user_text),
            AIMessage(content=answer, name="booking_node"),
        ],
        "escalation_status": "",
    }


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.graph = None
        app.state.checkpoint_connection = None
        app.state.startup_error = None
        app.state.patient_db_error = None
        app.state.patient_engine = None
        app.state.patient_session_factory = None
        app.state.security_session_factory = None
        app.state.password_reset_notifier = build_recovery_notifier()
        try:
            app.state.graph, app.state.checkpoint_connection = _build_graph()
            logger.info("Application dependencies initialized")
        except Exception as exc:
            app.state.startup_error = type(exc).__name__
            logger.error("Application started without an available graph: %s", type(exc).__name__)
        try:
            database_url = os.getenv("PATIENT_DATABASE_URL", "sqlite:///./runtime-data/patient_accounts.sqlite3")
            if database_url.startswith("sqlite:") and database_url not in ("sqlite://", "sqlite:///:memory:"):
                Path(database_url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)
            app.state.patient_engine = make_engine(database_url)
            initialize_database(app.state.patient_engine)
            initialize_security_tables(app.state.patient_engine)
            app.state.patient_session_factory = session_factory(app.state.patient_engine)
            app.state.security_session_factory = security_session_factory(app.state.patient_engine)
        except Exception as exc:
            app.state.patient_db_error = type(exc).__name__
            logger.error("Patient account database initialization failed: %s", type(exc).__name__)
        yield
        if app.state.checkpoint_connection is not None:
            closer = app.state.checkpoint_connection
            if hasattr(closer, "close"):
                closer.close()
            else:
                closer()
        if app.state.patient_engine is not None:
            app.state.patient_engine.dispose()

    api = FastAPI(title="Clinic AI Customer Service", lifespan=lifespan)
    api.state.invoke_lock = threading.Lock()
    metrics_lock = threading.Lock()
    metrics = Counter()
    started_at = time.monotonic()

    @api.middleware("http")
    async def add_request_context(request: Request, call_next):
        request.state.staff_id = None
        incoming_id = request.headers.get("X-Request-ID", "")
        request.state.request_id = incoming_id if _REQUEST_ID_PATTERN.fullmatch(incoming_id) else str(uuid4())

        auth_error = None
        if request.url.path == "/execute" and request.method.upper() == "POST":
            configured_token = os.getenv("API_ACCESS_TOKEN", "").strip()
            supplied_token = request.headers.get("X-API-Key", "")
            if not configured_token:
                if not _unauthenticated_local_dev_allowed():
                    auth_error = _error_response(
                        request, 503, "api_auth_not_configured",
                        "API access is not configured. Set API_ACCESS_TOKEN before accepting requests.",
                    )
            elif not supplied_token or not hmac.compare_digest(configured_token, supplied_token):
                auth_error = _error_response(request, 401, "unauthorized", "Valid API credentials are required.")

        if auth_error is not None:
            response = auth_error
        else:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("Unhandled application error", extra={"request_id": request.state.request_id})
                response = _error_response(request, 500, "internal_error", "The request could not be processed.")
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        with metrics_lock:
            metrics[f"http_{response.status_code // 100}xx"] += 1
        return response

    @api.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        logger.warning("Request validation failed on %s", request.url.path, extra={"request_id": request.state.request_id})
        safe_details = [
            {"loc": error.get("loc"), "msg": error.get("msg"), "type": error.get("type")}
            for error in exc.errors()
        ]
        return _error_response(request, 422, "validation_error", "Invalid request", safe_details)

    @api.get("/health/live")
    def health_live(request: Request):
        return {"status": "alive", "request_id": request.state.request_id}

    @api.get("/health")
    @api.get("/health/ready")
    def health(request: Request):
        if request.app.state.graph is None or request.app.state.patient_session_factory is None:
            return _error_response(request, 503, "service_unavailable", "Service dependencies are unavailable.")
        if not os.getenv("API_ACCESS_TOKEN", "").strip() and not _unauthenticated_local_dev_allowed():
            return _error_response(request, 503, "api_auth_not_configured", "API access is not configured.")
        return {
            "status": "ok",
            "api_auth": "enabled" if os.getenv("API_ACCESS_TOKEN", "").strip() else "local-dev-only",
            "request_id": request.state.request_id,
        }

    def _db_session(request: Request):
        factory = request.app.state.patient_session_factory
        if factory is None:
            return None
        return factory()

    def _bearer_token(request: Request) -> str:
        value = request.headers.get("Authorization", "")
        scheme, _, token = value.partition(" ")
        return token.strip() if scheme.lower() == "bearer" else ""

    def _safe_account(account):
        return {"status": account.status, "patient_id": account.patient_id, "full_name": account.full_name}

    @api.post("/patients/register", status_code=201)
    def register_patient(payload: PatientRegistration, request: Request):
        with _db_session(request) as db:
            try:
                account = create_pending_account(
                    db, full_name=payload.full_name, email=payload.email, phone=payload.phone, password=payload.password
                )
                # Product decision: self-registration does not require identity verification or staff approval.
                account = approve_account(db, account.id)
                account, token = authenticate_and_create_session(db, email=payload.email, password=payload.password)
                if account is None or token is None:
                    raise RuntimeError("Newly registered account could not establish a session")
                logger.info("Patient self-registration completed", extra={"request_id": request.state.request_id})
            except ValueError:
                return _error_response(request, 409, "registration_conflict", "An account with this email already exists.")
        return {"status": "approved", "access_token": token, "token_type": "bearer", "expires_in": 43200, "patient": _safe_account(account), "request_id": request.state.request_id}

    @api.post("/patients/login")
    def login_patient(payload: PatientLogin, request: Request):
        security_factory = request.app.state.security_session_factory
        if security_factory is None:
            return _error_response(request, 503, "security_store_unavailable", "Authentication security controls are unavailable.")
        with security_factory() as security_db:
            if login_is_locked(security_db, payload.email):
                write_audit_event(security_db, event_type="login_throttled", request_id=request.state.request_id)
                return _error_response(request, 429, "login_temporarily_locked", "Too many failed attempts. Try again in 15 minutes.")
        with _db_session(request) as db:
            account, token = authenticate_and_create_session(db, email=payload.email, password=payload.password)
        with security_factory() as security_db:
            if account is None:
                record_login_failure(security_db, payload.email)
                write_audit_event(security_db, event_type="login_failed", request_id=request.state.request_id)
            elif account.status == "approved" and token:
                clear_login_failures(security_db, payload.email)
                write_audit_event(security_db, event_type="login_succeeded", request_id=request.state.request_id, target_account_id=account.id)
            else:
                write_audit_event(security_db, event_type="login_not_approved", request_id=request.state.request_id, target_account_id=account.id)
        if account is None:
            return _error_response(request, 401, "invalid_credentials", "Email or password is incorrect.")
        if account.status != "approved" or token is None:
            return _error_response(request, 403, "account_not_approved", "Your account is awaiting clinic staff approval.")
        return {"access_token": token, "token_type": "bearer", "expires_in": 43200, "patient": _safe_account(account), "request_id": request.state.request_id}

    @api.get("/patients/me")
    def patient_me(request: Request):
        token = _bearer_token(request)
        with _db_session(request) as db:
            account = account_for_token(db, token)
        if account is None:
            return _error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        return {"patient": _safe_account(account), "request_id": request.state.request_id}

    @api.get("/patients/me/export")
    def export_my_data(request: Request):
        token = _bearer_token(request)
        with _db_session(request) as db:
            account = account_for_token(db, token)
            if account is None:
                return _error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
            data = export_patient_data(db, account)
        security_factory = request.app.state.security_session_factory
        if security_factory is not None:
            with security_factory() as security_db:
                write_audit_event(
                    security_db,
                    event_type="patient_data_exported",
                    request_id=request.state.request_id,
                    target_account_id=account.id,
                )
        return {**data, "request_id": request.state.request_id}

    @api.delete("/patients/me")
    def delete_my_account(request: Request):
        token = _bearer_token(request)
        with _db_session(request) as db:
            account = account_for_token(db, token)
            if account is None:
                return _error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
            deleted = delete_patient_data(db, account.id)
        security_factory = request.app.state.security_session_factory
        if security_factory is not None and deleted is not None:
            with security_factory() as security_db:
                write_audit_event(
                    security_db,
                    event_type="patient_data_deleted",
                    request_id=request.state.request_id,
                    target_account_id=deleted.id,
                )
        return {"status": "deleted", "request_id": request.state.request_id}

    @api.post("/patients/logout")
    def logout_patient(request: Request):
        token = _bearer_token(request)
        with _db_session(request) as db:
            revoked = revoke_token(db, token)
        if not revoked:
            return _error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        return {"status": "logged_out", "request_id": request.state.request_id}

    @api.post("/patients/password-reset/request", status_code=202)
    def request_password_reset(payload: PasswordResetRequest, request: Request):
        security_factory = request.app.state.security_session_factory
        if security_factory is None:
            return _error_response(request, 503, "security_store_unavailable", "Authentication security controls are unavailable.")
        notifier = getattr(request.app.state, "password_reset_notifier", None)
        if notifier is None:
            return _error_response(
                request, 503, "recovery_delivery_not_configured",
                "Account recovery delivery is not configured.",
            )
        throttle_key = f"pwdreset:req:{payload.email}"
        with security_factory() as security_db:
            if not check_and_record_rate_limit(security_db, throttle_key, max_attempts=3, window_minutes=15, lock_minutes=15):
                write_audit_event(security_db, event_type="password_reset_throttled", request_id=request.state.request_id)
                return _error_response(
                    request, 429, "password_reset_temporarily_locked",
                    "Too many recovery requests. Try again in 15 minutes.",
                )
        with _db_session(request) as db:
            account, raw_token, expires_in = create_password_reset_token(db, email=payload.email)
        if account is not None and raw_token is not None:
            try:
                notifier(account.email, raw_token, expires_in)
                with security_factory() as security_db:
                    write_audit_event(
                        security_db,
                        event_type="password_reset_requested",
                        request_id=request.state.request_id,
                        target_account_id=account.id,
                    )
            except Exception:
                # Never expose delivery failures for an existing account (prevents account enumeration).
                logger.error("Password reset delivery failed", extra={"request_id": request.state.request_id})
                with security_factory() as security_db:
                    write_audit_event(
                        security_db,
                        event_type="password_reset_delivery_failed",
                        request_id=request.state.request_id,
                        target_account_id=account.id,
                    )
        else:
            with security_factory() as security_db:
                write_audit_event(
                    security_db,
                    event_type="password_reset_requested_unknown",
                    request_id=request.state.request_id,
                )
        return {
            "status": "accepted",
            "message": "If an eligible account exists for this email, recovery instructions have been queued for delivery.",
            "request_id": request.state.request_id,
        }

    @api.post("/patients/password-reset/confirm")
    def confirm_password_reset_route(payload: PasswordResetConfirm, request: Request):
        security_factory = request.app.state.security_session_factory
        if security_factory is None:
            return _error_response(request, 503, "security_store_unavailable", "Authentication security controls are unavailable.")
        throttle_key = f"pwdreset:confirm:{payload.token[:24]}"
        with security_factory() as security_db:
            if login_is_locked(security_db, throttle_key):
                write_audit_event(security_db, event_type="password_reset_confirm_throttled", request_id=request.state.request_id)
                return _error_response(
                    request, 429, "password_reset_temporarily_locked",
                    "Too many failed recovery attempts. Try again in 15 minutes.",
                )
        with _db_session(request) as db:
            account = confirm_password_reset(db, raw_token=payload.token, new_password=payload.new_password)
        with security_factory() as security_db:
            if account is None:
                record_login_failure(security_db, throttle_key, max_attempts=5, window_minutes=15, lock_minutes=15)
                write_audit_event(security_db, event_type="password_reset_confirm_failed", request_id=request.state.request_id)
                return _error_response(request, 400, "invalid_reset_token", "The recovery token is invalid or has expired.")
            clear_login_failures(security_db, throttle_key)
            clear_login_failures(security_db, account.email)
            write_audit_event(
                security_db,
                event_type="password_reset_completed",
                request_id=request.state.request_id,
                target_account_id=account.id,
            )
        return {"status": "password_reset", "request_id": request.state.request_id}

    def _staff_mode():
        return os.getenv("STAFF_AUTH_MODE", "legacy").strip().lower()

    def _authorize_staff(request: Request, permission="patient:manage"):
        mode = _staff_mode()
        if mode == "named":
            factory = request.app.state.security_session_factory
            if factory is None:
                return _error_response(request, 503, "security_store_unavailable", "Staff authentication is unavailable.")
            with factory() as db:
                account = staff_auth.identify(db, _bearer_token(request))
                if account is None:
                    return _error_response(request, 401, "unauthorized_staff", "Valid staff credentials are required.")
                if permission not in staff_auth.ROLES[account.role]:
                    return _error_response(request, 403, "staff_forbidden", "Insufficient staff permissions.")
                request.state.staff_id = account.id
            return None
        configured = os.getenv("STAFF_REVIEW_TOKEN", "").strip()
        supplied = request.headers.get("X-Staff-Review-Key", "")
        if mode != "legacy" or not configured:
            return _error_response(request, 503, "staff_review_not_configured", "Staff review access is not configured.")
        if not supplied or not hmac.compare_digest(configured, supplied):
            return _error_response(request, 401, "unauthorized_staff", "Valid staff review credentials are required.")
        return None

    def _staff_audit(db, request, action):
        if request.state.staff_id is not None:
            staff_auth.audit(db, request.state.staff_id, action, request.state.request_id)

    @api.get("/staff/auth-mode")
    def staff_auth_mode(request: Request):
        mode = _staff_mode()
        if mode == "named":
            return {"mode": "named"}
        if mode == "legacy" and os.getenv("STAFF_REVIEW_TOKEN", "").strip():
            return {"mode": "legacy"}
        return _error_response(request, 503, "staff_review_not_configured", "Staff access is not configured.")

    @api.post("/staff/login")
    def staff_login(payload: StaffLogin, request: Request):
        factory = request.app.state.security_session_factory
        if _staff_mode() != "named" or factory is None:
            return _error_response(request, 503, "staff_review_not_configured", "Named staff access is not configured.")
        identifier = "staff:" + payload.username.strip().lower()
        with factory() as db:
            if login_is_locked(db, identifier):
                return _error_response(request, 429, "login_throttled", "Too many failed attempts.")
            account, token = staff_auth.authenticate(db, payload.username, payload.password)
            if account is None:
                record_login_failure(db, identifier)
                return _error_response(request, 401, "unauthorized_staff", "Invalid staff credentials.")
            clear_login_failures(db, identifier)
            staff_auth.audit(db, account.id, "login", request.state.request_id)
            return {"access_token": token, "role": account.role, "expires_in": 28800}

    @api.post("/staff/logout")
    def staff_logout(request: Request):
        denied = _authorize_staff(request, "handoff:read")
        if denied is not None:
            return denied
        if _staff_mode() != "named":
            return _error_response(request, 503, "staff_review_not_configured", "Named staff access is not configured.")
        with request.app.state.security_session_factory() as db:
            staff_auth.revoke(db, _bearer_token(request))
            _staff_audit(db, request, "logout")
        return {"status": "logged_out"}

    @api.get("/staff/ops/metrics")
    def staff_metrics(request: Request):
        if _staff_mode() != "named":
            return _error_response(request, 503, "staff_review_not_configured", "Named staff access is required.")
        denied = _authorize_staff(request, "ops:read")
        if denied is not None:
            return denied
        with metrics_lock:
            counts = dict(metrics)
        return {"scope": "current_process", "uptime_seconds": int(time.monotonic() - started_at),
                "responses": counts, "graph_ready": request.app.state.graph is not None,
                "patient_database_ready": request.app.state.patient_session_factory is not None,
                "support_policy": support_policy()}

    @api.get("/staff/ops/metrics/prometheus")
    def staff_metrics_prometheus(request: Request):
        if _staff_mode() != "named":
            return _error_response(request, 503, "staff_review_not_configured", "Named staff access is required.")
        denied = _authorize_staff(request, "ops:read")
        if denied is not None:
            return denied
        with metrics_lock:
            counts = dict(metrics)
        uptime = int(time.monotonic() - started_at)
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

    @api.post("/staff/ops/retention-purge")
    def staff_retention_purge(request: Request):
        denied = _authorize_staff(request, "ops:read")
        if denied is not None:
            return denied
        security_factory = request.app.state.security_session_factory
        if security_factory is None:
            return _error_response(request, 503, "security_store_unavailable", "Security database is unavailable.")
        with security_factory() as security_db:
            deleted = run_retention_purge(security_db=security_db)
            write_audit_event(security_db, event_type="retention_purge_executed", request_id=request.state.request_id)
            _staff_audit(security_db, request, "ops:retention_purge")
        return {"status": "purged", "policy_days": retention_policy(), "deleted": deleted, "request_id": request.state.request_id}

    @api.get("/staff/pending-registrations")
    def pending_registrations(request: Request):
        denied = _authorize_staff(request)
        if denied is not None:
            return denied
        from sqlalchemy import select
        from patient_accounts import PatientAccount
        with _db_session(request) as db:
            accounts = db.scalars(select(PatientAccount).where(PatientAccount.status == "pending_review").order_by(PatientAccount.created_at)).all()
            return {"items": [{"account_id": row.id, "full_name": row.full_name, "email": row.email, "phone": row.phone, "created_at": row.created_at.isoformat()} for row in accounts], "request_id": request.state.request_id}

    @api.post("/staff/registrations/{account_id}/approve")
    def approve_registration(account_id: int, request: Request):
        denied = _authorize_staff(request)
        if denied is not None:
            return denied
        with _db_session(request) as db:
            try:
                account = approve_account(db, account_id)
            except ValueError:
                return _error_response(request, 409, "registration_state_conflict", "The registration is not awaiting review.")
        if account is None:
            return _error_response(request, 404, "registration_not_found", "Registration was not found.")
        with request.app.state.security_session_factory() as security_db:
            write_audit_event(security_db, event_type="staff_account_approved", request_id=request.state.request_id, target_account_id=account.id)
            _staff_audit(security_db, request, "patient:approve")
        return {"status": "approved", "patient": _safe_account(account), "request_id": request.state.request_id}

    @api.post("/staff/accounts/{account_id}/deactivate")
    def deactivate_patient_account(account_id: int, request: Request):
        denied = _authorize_staff(request)
        if denied is not None:
            return denied
        with _db_session(request) as db:
            account = deactivate_account(db, account_id)
        if account is None:
            return _error_response(request, 404, "account_not_found", "Patient account was not found.")
        with request.app.state.security_session_factory() as security_db:
            write_audit_event(security_db, event_type="staff_account_deactivated", request_id=request.state.request_id, target_account_id=account.id)
            _staff_audit(security_db, request, "patient:deactivate")
        logger.info("Patient account deactivated by staff", extra={"request_id": request.state.request_id})
        return {"status": "deactivated", "patient": _safe_account(account), "request_id": request.state.request_id}

    # The console shell contains no credentials or patient data. All data requests
    # still require staff authentication. The patient proxy does not expose it.
    @api.get("/staff/console", include_in_schema=False)
    @api.get("/staff/console/{asset}", include_in_schema=False)
    def staff_console(request: Request, asset: str = "index.html"):
        if _staff_mode() != "named" and (_staff_mode() != "legacy" or not os.getenv("STAFF_REVIEW_TOKEN", "").strip()):
            return _error_response(request, 503, "staff_review_not_configured", "Staff review access is not configured.")
        assets = {"index.html": ("staff_console.html", "text/html"), "console.js": ("staff_console.js", "text/javascript"), "console.css": ("staff_console.css", "text/css")}
        if asset not in assets:
            return _error_response(request, 404, "asset_not_found", "Asset not found.")
        filename, media_type = assets[asset]
        return FileResponse(Path(__file__).resolve().parent / "support" / filename, media_type=media_type, headers={
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
        })

    # Internal staff queue: not exposed through the patient frontend proxy.
    @api.get("/staff/handoffs")
    def staff_handoffs(request: Request):
        denied = _authorize_staff(request, "handoff:read")
        if denied is not None:
            return denied
        items = list_pending_handoffs()
        return {"items": [{k: v for k, v in item.items() if k != "thread_ref"} for item in items]}

    @api.get("/staff/handoffs/{case_id}")
    def staff_handoff(case_id: str, request: Request):
        denied = _authorize_staff(request, "handoff:read")
        if denied is not None:
            return denied
        item = get_handoff_case(case_id)
        if item is None:
            return _error_response(request, 404, "handoff_not_found", "Support case was not found.")
        return {"case": {k: v for k, v in item.items() if k != "thread_ref"}}

    @api.patch("/staff/handoffs/{case_id}")
    def staff_update_handoff(case_id: str, payload: HandoffStatusUpdate, request: Request):
        denied = _authorize_staff(request, "handoff:write")
        if denied is not None:
            return denied
        factory = request.app.state.security_session_factory
        if factory is None:
            return _error_response(request, 503, "security_store_unavailable", "Staff audit storage is unavailable.")
        try:
            updated = update_handoff_status(case_id, payload.status)
        except ValueError:
            return _error_response(request, 409, "handoff_state_conflict", "Invalid support case transition.")
        if not updated:
            return _error_response(request, 404, "handoff_not_found", "Support case was not found.")
        with factory() as audit_db:
            write_audit_event(audit_db, event_type="staff_handoff_" + payload.status, request_id=request.state.request_id)
            _staff_audit(audit_db, request, "handoff:" + payload.status)
        return {"case_id": case_id, "status": payload.status}

    # Public browser entry point: patient bearer authentication is mandatory here.
    # The legacy /execute route remains protected by the service API key middleware.
    @api.post("/patient/execute")
    @api.post("/execute")
    def execute_agent(user_input: UserQuery, request: Request):
        graph = request.app.state.graph
        authenticated_patient = None
        requires_patient_auth = (
            request.url.path == "/patient/execute"
            or os.getenv("PATIENT_AUTH_REQUIRED", "true").strip().lower() == "true"
        )
        if requires_patient_auth:
            with _db_session(request) as db:
                authenticated_patient = account_for_token(db, _bearer_token(request))
            if authenticated_patient is None:
                return _error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
            if str(user_input.id_number) != str(authenticated_patient.patient_id):
                return _error_response(request, 403, "patient_identity_mismatch", "The requested patient does not match the authenticated account.")
        session_id = user_input.session_id or str(uuid4())
        thread_id = make_thread_id(user_input.id_number, session_id)
        config = {"recursion_limit": 20, "configurable": {"thread_id": thread_id}}

        try:
            with request.app.state.invoke_lock:
                pending = get_pending_action(thread_id)
                decision = classify_confirmation(user_input.messages)
                arabic = _is_arabic(user_input.messages)
                sensitive = detect_escalation_trigger(user_input.messages) == "sensitive_medical_request"
                if sensitive:
                    if pending is not None:
                        cancel_pending_action(thread_id, "Sensitive medical request interrupted confirmation")
                    case, support = _escalate([HumanMessage(content=user_input.messages)], "sensitive_medical_request", thread_id, user_input.messages)
                    advice = ("لو عندك صعوبة في التنفس أو نزيف شديد، اطلب الطوارئ فورًا ولا تنتظر رد الدعم. " if arabic
                              else "If you have trouble breathing or severe bleeding, seek emergency care now. Do not wait for support. ")
                    answer = advice + support
                    response = _record_pending_turn(graph, config, user_input.messages, answer) if graph is not None else {
                        "messages": [AIMessage(content=answer)]}
                    response.update({"escalation_status": case["status"] if case else "failed",
                                     "escalation_case_id": case["case_id"] if case else "",
                                     "escalation_trigger": "sensitive_medical_request"})
                elif graph is None:
                    return _error_response(request, 503, "service_unavailable", "Service dependencies are unavailable.")
                elif pending is not None:
                    if decision == "affirmative":
                        claimed = claim_pending_action(thread_id)
                        if claimed is None:
                            answer = ("لا يوجد إجراء معلق للتأكيد. لم يتم تغيير أي موعد." if arabic else "No pending appointment action is available to confirm. No appointment change was made.")
                        else:
                            try:
                                outcome = _perform_pending_action(claimed, user_input.id_number)
                                success = outcome == _SUCCESS_RESULTS[claimed["operation"]]
                                finish_pending_action(
                                    claimed["action_id"],
                                    "executed" if success else "failed",
                                    outcome,
                                )
                                if success:
                                    answer = (f"تم التأكيد والتنفيذ: {format_pending_action(claimed, True)}." if arabic else f"Confirmed and completed: {format_pending_action(claimed)}.")
                                else:
                                    answer = ("وصل التأكيد، لكن تعذر إتمام الإجراء. لم يتم الإبلاغ عن نجاح أي تغيير." if arabic else
                                              "Your confirmation was received, but the appointment action could not be completed. No appointment change was reported as successful.")
                            except Exception:
                                logger.error("Pending appointment action failed", extra={"request_id": request.state.request_id})
                                finish_pending_action(claimed["action_id"], "failed", "Internal action failure")
                                answer = ("وصل التأكيد، لكن تعذر التحقق من تنفيذ الإجراء. تحقق من الموعد قبل المحاولة مرة أخرى." if arabic else "Your confirmation was received, but execution could not be verified. Check the appointment before trying again. No success is being claimed.")
                    elif decision == "negative":
                        cancelled = cancel_pending_action(thread_id)
                        if arabic:
                            answer = ("تم رفض الإجراء المعلق. لم يتم تغيير أي موعد." if cancelled else "تعذر رفض الإجراء المعلق. لم يتم تأكيد أي تغيير.")
                        else:
                            answer = (
                                "The pending appointment action was cancelled. No appointment change was made."
                                if cancelled else
                                "The pending appointment action could not be cancelled. No appointment change was made."
                            )
                    else:
                        answer = (f"الإجراء المعلق: {format_pending_action(pending, True)}. لم يتم تغيير أي موعد. أرسل نعم للتأكيد أو لا للرفض." if arabic else
                                  f"A pending action is awaiting confirmation: {format_pending_action(pending)}. "
                                  "No appointment change has been made. Reply with the exact message YES to confirm, "
                                  "or NO to decline. Other messages do not approve this action.")
                    response = _record_pending_turn(graph, config, user_input.messages, answer)
                elif decision in {"affirmative", "negative"}:
                    answer = ("لا يوجد إجراء معلق. لم يتم تغيير أي موعد." if arabic else "No pending appointment action is available. No appointment change was made.")
                    response = _record_pending_turn(graph, config, user_input.messages, answer)
                else:
                    try:
                        response = graph.invoke(
                            {
                                "messages": [HumanMessage(content=user_input.messages)],
                                "id_number": user_input.id_number,
                                "thread_ref": thread_id,
                                "next": "",
                                "query": "",
                                "current_reasoning": "",
                                "escalation_case_id": "",
                                "escalation_status": "",
                                "escalation_trigger": "",
                            },
                            config=config,
                        )
                    except Exception:
                        # A failed generation must not leave an unseen proposal confirmable.
                        cancel_pending_action(thread_id, "Proposal generation failed before response")
                        raise
            messages = [
                {"type": getattr(message, "type", "message"), "content": message.content}
                for message in response.get("messages", [])
            ]
        except Exception:
            logger.error("Agent execution failed", extra={"request_id": request.state.request_id})
            return _error_response(request, 500, "agent_execution_failed", "The request could not be processed.")
        logger.info("Agent request completed", extra={"request_id": request.state.request_id})
        result_body = {"session_id": session_id, "messages": messages, "request_id": request.state.request_id}
        escalation_status = response.get("escalation_status")
        if escalation_status:
            result_body["escalation"] = {
                "status": escalation_status,
                "case_id": response.get("escalation_case_id") or "",
                "trigger": response.get("escalation_trigger") or "",
            }
        return result_body

    return api


app = create_app()
