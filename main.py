from __future__ import annotations

import hmac
import logging
import os
import re
import sqlite3  # Retained for direct test/tool compatibility with main.sqlite3.
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError

from patient_accounts import account_for_token, initialize_database, make_engine, session_factory
from security_controls import initialize_security_tables, security_session_factory

load_dotenv()

from agent import DoctorAppointmentAgent
from data_models.models import DateTimeModel, IdentificationNumberModel
from support.api_common import (
    HandoffStatusUpdate,
    PasswordResetConfirm,
    PasswordResetRequest,
    PatientLogin,
    PatientRegistration,
    StaffLogin,
    UserQuery,
    bearer_token,
    db_session,
    error_response,
    safe_account,
)
from support.chat_execution import GraphUnavailableError, execute_chat_turn, record_pending_turn
from support.chat_history import save_turn
from support.chat_routes import router as chat_router
from support.checkpointer import build_checkpointer
from support.patient_routes import router as patient_router
from support.recovery_delivery import build_recovery_notifier
from support.staff_routes import router as staff_router
from toolkit.toolkits import cancel_appointment, reschedule_appointment, set_appointment
from utils.session import make_thread_id

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s",
)
logger = logging.getLogger(__name__)

_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,64}")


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


def _error_response(request: Request, status_code: int, code: str, message: str, details: Any = None):
    return error_response(request, status_code, code, message, details)


def _build_graph() -> tuple[Any, Any]:
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is not configured")
    checkpointer, close_fn = build_checkpointer()
    try:
        return DoctorAppointmentAgent().workflow(checkpointer=checkpointer), close_fn
    except Exception:
        close_fn()
        raise


def _perform_pending_action(action: dict[str, Any], patient_id: int) -> str:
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


_record_pending_turn = record_pending_turn


def create_app(*, workplace_invite_notifier=None, provider_availability=None) -> FastAPI:
    workplace_enabled = os.getenv("WORKPLACE_DIRECTORY_ENABLED", "").strip().lower() == "true"
    account_lifecycle_enabled = os.getenv("ACCOUNT_LIFECYCLE_ENABLED", "").strip().lower() == "true"
    platform_admin_enabled = account_lifecycle_enabled and (
        os.getenv("PLATFORM_ADMIN_ENABLED", "").strip().lower() == "true"
    )
    approved_channel_enabled = platform_admin_enabled and (
        os.getenv("APPROVED_CHANNEL_ENABLED", "").strip().lower() == "true"
    )
    calendar_secret = os.getenv("APPROVED_CHANNEL_SIGNING_SECRET", "").strip() if approved_channel_enabled else ""
    workplace_grants_enabled = account_lifecycle_enabled and (
        os.getenv("WORKPLACE_GRANTS_ENABLED", "").strip().lower() == "true"
    )
    clinic_directory_enabled = account_lifecycle_enabled and (
        os.getenv("CLINIC_DIRECTORY_ENABLED", "").strip().lower() == "true"
    )
    provider_discovery_enabled = os.getenv("PROVIDER_DISCOVERY_ENABLED", "").strip().lower() == "true"
    local_discovery_enabled = provider_discovery_enabled and (
        os.getenv("LOCAL_DISCOVERY_ENABLED", "").strip().lower() == "true"
    )
    doctor_inventory_enabled = clinic_directory_enabled and (
        os.getenv("DOCTOR_INVENTORY_ENABLED", "").strip().lower() == "true"
    )
    booking_authority_enabled = doctor_inventory_enabled and (
        os.getenv("BOOKING_AUTHORITY_ENABLED", "").strip().lower() == "true"
    )
    patient_portal_enabled = booking_authority_enabled and (
        os.getenv("PATIENT_PORTAL_ENABLED", "").strip().lower() == "true"
    )
    privacy_rights_enabled = account_lifecycle_enabled and (
        os.getenv("PRIVACY_RIGHTS_ENABLED", "").strip().lower() == "true"
    )
    clinic_shift_enabled = booking_authority_enabled and (
        os.getenv("CLINIC_SHIFT_ENABLED", "").strip().lower() == "true"
    )
    outcomes_enabled = patient_portal_enabled and clinic_shift_enabled and (
        os.getenv("OUTCOMES_ENABLED", "").strip().lower() == "true"
    )
    sandbox_payments_enabled = clinic_shift_enabled and (
        os.getenv("SANDBOX_PAYMENTS_ENABLED", "").strip().lower() == "true"
    )
    sandbox_signing_secret = os.getenv("SANDBOX_PAYMENTS_SIGNING_SECRET", "").strip() if sandbox_payments_enabled else ""
    subscriptions_enabled = sandbox_payments_enabled and (
        os.getenv("SUBSCRIPTIONS_ENABLED", "").strip().lower() == "true"
    )
    support_governance_enabled = booking_authority_enabled and (
        os.getenv("SUPPORT_GOVERNANCE_ENABLED", "").strip().lower() == "true"
    )
    ai_receptionist_enabled = patient_portal_enabled and (
        os.getenv("AI_RECEPTIONIST_ENABLED", "").strip().lower() == "true"
    )
    queue_updates_enabled = clinic_shift_enabled and patient_portal_enabled and (
        os.getenv("QUEUE_UPDATES_ENABLED", "").strip().lower() == "true"
    )
    delegated_access_enabled = (
        patient_portal_enabled
        and privacy_rights_enabled
        and os.getenv("DELEGATED_ACCESS_ENABLED", "").strip().lower() == "true"
    )
    _favorites_flag = os.getenv("PATIENT_FAVORITES_ENABLED", "").strip().lower()
    patient_favorites_enabled = patient_portal_enabled and (
        _favorites_flag == "true" or (delegated_access_enabled and _favorites_flag != "false")
    )
    if workplace_enabled:
        from clinic_platform.tenancy.routes import redact_directory_access_logs, router as workplace_router, start_directory

        redact_directory_access_logs()
    if account_lifecycle_enabled:
        from clinic_platform.identity.routes import (
            redact_identity_access_logs,
            router as account_lifecycle_router,
            start_account_lifecycle,
        )

        redact_identity_access_logs()
    if workplace_grants_enabled:
        from clinic_platform.workplace_grants.routes import redact_grant_access_logs, router as grants_router
        from clinic_platform.workplace_grants.service import WorkplaceGrantService

        redact_grant_access_logs()
    if clinic_directory_enabled:
        from clinic_platform.directory.routes import (
            redact_clinic_directory_access_logs,
            router as clinic_directory_router,
        )
        from clinic_platform.directory.verification import ClinicDirectoryService

        redact_clinic_directory_access_logs()
    if provider_discovery_enabled:
        from clinic_platform.catalog.availability import LiveScheduleAvailability
        from clinic_platform.catalog.projection import DirectoryProjection, approved_aliases
        from clinic_platform.catalog.routes import redact_catalog_access_logs, router as catalog_router
        from clinic_platform.catalog.search import Catalog

        redact_catalog_access_logs()
    if local_discovery_enabled:
        from clinic_platform.local_discovery.routes import (
            redact_local_discovery_access_logs,
            router as local_discovery_router,
        )
        from clinic_platform.local_discovery.service import LocalDiscoveryService

        redact_local_discovery_access_logs()
    if doctor_inventory_enabled:
        from clinic_platform.scheduling.routes import redact_schedule_access_logs, router as schedule_router
        from clinic_platform.scheduling.service import InventoryService

        redact_schedule_access_logs()
    if booking_authority_enabled:
        from clinic_platform.booking.routes import redact_booking_access_logs, router as booking_router
        from clinic_platform.booking.service import BookingService

        redact_booking_access_logs()
    if patient_portal_enabled:
        from clinic_platform.patient_portal.routes import (
            redact_patient_portal_access_logs,
            router as patient_portal_router,
        )
        from clinic_platform.patient_portal.service import PatientPortalService

        redact_patient_portal_access_logs()
    if privacy_rights_enabled:
        from clinic_platform.privacy.routes import (
            redact_privacy_access_logs,
            router as privacy_rights_router,
        )
        from clinic_platform.privacy.service import PrivacyService

        redact_privacy_access_logs()
    if clinic_shift_enabled:
        from clinic_platform.operations.routes import (
            redact_clinic_shift_access_logs,
            router as clinic_shift_router,
        )
        from clinic_platform.operations.service import ClinicShiftService

        redact_clinic_shift_access_logs()
    if sandbox_payments_enabled:
        from clinic_platform.billing.routes import redact_billing_access_logs, router as billing_router
        from clinic_platform.billing.sandbox import SandboxAdapter
        from clinic_platform.billing.service import BillingService

        redact_billing_access_logs()
    if subscriptions_enabled:
        from clinic_platform.subscriptions.routes import redact_subscription_access_logs, router as subscriptions_router
        from clinic_platform.subscriptions.service import SubscriptionService

        redact_subscription_access_logs()
    if support_governance_enabled:
        from clinic_platform.support_governance.routes import (
            redact_support_governance_access_logs,
            router as support_governance_router,
        )
        from clinic_platform.support_governance.service import SupportGovernanceService

        redact_support_governance_access_logs()
    if ai_receptionist_enabled:
        from clinic_platform.assistant.routes import (
            redact_assistant_access_logs,
            router as assistant_router,
        )
        from clinic_platform.assistant.service import AssistantService

        redact_assistant_access_logs()
    if queue_updates_enabled:
        from clinic_platform.messaging.routes import redact_queue_updates_access_logs, router as queue_updates_router
        from clinic_platform.messaging.service import QueueUpdatesService

        redact_queue_updates_access_logs()
    if delegated_access_enabled or patient_favorites_enabled:
        from clinic_platform.delegation.routes import (
            delegation_router,
            favorites_router,
            redact_delegation_access_logs,
        )
        from clinic_platform.delegation.service import DelegationService

        redact_delegation_access_logs()

    if platform_admin_enabled:
        from clinic_platform.platform_admin.routes import redact_platform_admin_access_logs, router as platform_admin_router
        from clinic_platform.platform_admin.service import PlatformAdminService

        redact_platform_admin_access_logs()

    if outcomes_enabled:
        from clinic_platform.outcomes.routes import redact_outcomes_access_logs, router as outcomes_router
        from clinic_platform.outcomes.service import OutcomesService

        redact_outcomes_access_logs()
    if approved_channel_enabled:
        from clinic_platform.approved_channel.routes import redact_approved_channel_access_logs, router as approved_channel_router
        from clinic_platform.approved_channel.sandbox import OfflineCalendar
        from clinic_platform.approved_channel.service import ChannelService

        redact_approved_channel_access_logs()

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
        app.state.workplace_directory = (
            start_directory(app.state.security_session_factory, staff_cookie_enabled=workplace_grants_enabled)
            if workplace_enabled else None
        )
        app.state.account_lifecycle = (
            start_account_lifecycle(app.state.patient_session_factory, app.state.password_reset_notifier)
            if account_lifecycle_enabled
            else None
        )
        account = app.state.account_lifecycle
        app.state.workplace_grants = (
            WorkplaceGrantService(account.engine, account.trusted_origins, workplace_invite_notifier,
                                  subscription_metering=subscriptions_enabled)
            if workplace_grants_enabled and account is not None else None
        )
        app.state.clinic_directory = (
            ClinicDirectoryService(account.engine, account.trusted_origins, subscription_metering=subscriptions_enabled,
                                   reviewed_clinic_control=platform_admin_enabled)
            if clinic_directory_enabled and account is not None else None
        )
        app.state.doctor_inventory = (
            InventoryService(account.engine, account.trusted_origins)
            if doctor_inventory_enabled and account is not None else None
        )
        app.state.platform_admin = (
            PlatformAdminService(account.engine, account.trusted_origins)
            if platform_admin_enabled and account is not None else None
        )
        app.state.approved_channel = (
            ChannelService(account.engine, account.trusted_origins, OfflineCalendar(calendar_secret))
            if approved_channel_enabled and account is not None and len(calendar_secret) >= 32 else None
        )
        app.state.booking_authority = (
            BookingService(account.engine, account.trusted_origins)
            if booking_authority_enabled and account is not None else None
        )
        app.state.patient_portal = (
            PatientPortalService(account.engine, account.trusted_origins)
            if patient_portal_enabled and account is not None else None
        )
        app.state.privacy_rights = (
            PrivacyService(account.engine, account.trusted_origins)
            if privacy_rights_enabled and account is not None else None
        )
        app.state.clinic_shift = (
            ClinicShiftService(account.engine, account.trusted_origins)
            if clinic_shift_enabled and account is not None else None
        )
        app.state.sandbox_billing = (
            BillingService(account.engine, account.trusted_origins, SandboxAdapter(sandbox_signing_secret))
            if sandbox_payments_enabled and account is not None and len(sandbox_signing_secret) >= 32 else None
        )
        app.state.subscriptions = (
            SubscriptionService(account.engine, account.trusted_origins, app.state.sandbox_billing.sandbox)
            if subscriptions_enabled and app.state.sandbox_billing is not None else None
        )
        app.state.support_governance = (
            SupportGovernanceService(account.engine, account.trusted_origins)
            if support_governance_enabled and account is not None else None
        )
        app.state.grounded_reception = (
            AssistantService(
                account.engine,
                account.trusted_origins,
                booking_service=app.state.booking_authority,
                support_service=getattr(app.state, "support_governance", None),
                subscription_metering=subscriptions_enabled,
            )
            if ai_receptionist_enabled and account is not None else None
        )
        app.state.queue_updates = (
            QueueUpdatesService(account.engine, account.trusted_origins)
            if queue_updates_enabled and account is not None else None
        )
        app.state.local_discovery = (
            LocalDiscoveryService(account.engine, account.trusted_origins, outcomes_enabled=outcomes_enabled)
            if local_discovery_enabled and account is not None else None
        )
        app.state.outcomes = (
            OutcomesService(account.engine, account.trusted_origins) if outcomes_enabled and account is not None else None
        )
        app.state.delegated_access = (
            DelegationService(account.engine, account.trusted_origins)
            if (delegated_access_enabled or patient_favorites_enabled) and account is not None else None
        )
        app.state.provider_catalog = None
        if provider_discovery_enabled and app.state.clinic_directory is not None:
            try:
                aliases = approved_aliases(os.getenv("PROVIDER_DISCOVERY_APPROVED_ALIASES", ""))
                live_availability = provider_availability
                if live_availability is None and app.state.doctor_inventory is not None:
                    live_availability = LiveScheduleAvailability(account.engine)
                app.state.provider_catalog = Catalog(
                    DirectoryProjection(account.engine), approved_aliases=aliases, availability=live_availability,
                )
            except (OSError, ValueError):
                logger.error("Provider discovery started without approved alias configuration")
        yield
        if app.state.checkpoint_connection is not None:
            closer = app.state.checkpoint_connection
            if hasattr(closer, "close"):
                closer.close()
            else:
                closer()
        if app.state.patient_engine is not None:
            app.state.patient_engine.dispose()
        if app.state.workplace_directory is not None:
            app.state.workplace_directory.engine.dispose()
        if app.state.account_lifecycle is not None:
            app.state.account_lifecycle.close()

    api = FastAPI(title="Clinic AI Customer Service", lifespan=lifespan)
    api.state.invoke_lock = threading.Lock()
    api.state.metrics_lock = threading.Lock()
    api.state.metrics = Counter()
    api.state.started_at = time.monotonic()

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
                    auth_error = error_response(
                        request, 503, "api_auth_not_configured",
                        "API access is not configured. Set API_ACCESS_TOKEN before accepting requests.",
                    )
            elif not supplied_token or not hmac.compare_digest(configured_token, supplied_token):
                auth_error = error_response(request, 401, "unauthorized", "Valid API credentials are required.")

        if auth_error is not None:
            response = auth_error
        else:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("Unhandled application error", extra={"request_id": request.state.request_id})
                response = error_response(request, 500, "internal_error", "The request could not be processed.")
        response.headers["X-Request-ID"] = request.state.request_id
        if request.url.path in ("/robots.txt", "/sitemap.xml", "/llms.txt") and response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=300"
        else:
            response.headers["Cache-Control"] = "no-store"
        with api.state.metrics_lock:
            api.state.metrics[f"http_{response.status_code // 100}xx"] += 1
        return response

    @api.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        logger.warning("Request validation failed on %s", request.url.path, extra={"request_id": request.state.request_id})
        safe_details = [
            {"loc": error.get("loc"), "msg": error.get("msg"), "type": error.get("type")}
            for error in exc.errors()
        ]
        return error_response(request, 422, "validation_error", "Invalid request", safe_details)

    @api.get("/health/live")
    def health_live(request: Request):
        return {"status": "alive", "request_id": request.state.request_id}

    @api.get("/health")
    @api.get("/health/ready")
    def health(request: Request):
        if request.app.state.graph is None or request.app.state.patient_session_factory is None:
            return error_response(request, 503, "service_unavailable", "Service dependencies are unavailable.")
        if not os.getenv("API_ACCESS_TOKEN", "").strip() and not _unauthenticated_local_dev_allowed():
            return error_response(request, 503, "api_auth_not_configured", "API access is not configured.")
        return {
            "status": "ok",
            "api_auth": "enabled" if os.getenv("API_ACCESS_TOKEN", "").strip() else "local-dev-only",
            "request_id": request.state.request_id,
        }

    from clinic_platform.geo_seo.routes import router as geo_seo_router

    api.include_router(patient_router)
    api.include_router(chat_router)
    api.include_router(staff_router)
    api.include_router(geo_seo_router)
    if workplace_enabled:
        api.include_router(workplace_router)
    if account_lifecycle_enabled:
        api.include_router(account_lifecycle_router)
    if workplace_grants_enabled:
        api.include_router(grants_router)
    if clinic_directory_enabled:
        api.include_router(clinic_directory_router)
    if provider_discovery_enabled:
        api.include_router(catalog_router)
    if local_discovery_enabled:
        api.include_router(local_discovery_router)
    if doctor_inventory_enabled:
        api.include_router(schedule_router)
    if booking_authority_enabled:
        api.include_router(booking_router)
    if patient_portal_enabled:
        api.include_router(patient_portal_router)
    if privacy_rights_enabled:
        api.include_router(privacy_rights_router)
    if clinic_shift_enabled:
        api.include_router(clinic_shift_router)
    if sandbox_payments_enabled:
        api.include_router(billing_router)
    if subscriptions_enabled:
        api.include_router(subscriptions_router)
    if support_governance_enabled:
        api.include_router(support_governance_router)
    if ai_receptionist_enabled:
        api.include_router(assistant_router)
    if queue_updates_enabled:
        api.include_router(queue_updates_router)
    if patient_favorites_enabled:
        api.include_router(favorites_router)
    if delegated_access_enabled:
        api.include_router(delegation_router)
    if platform_admin_enabled:
        api.include_router(platform_admin_router)
    if outcomes_enabled:
        api.include_router(outcomes_router)
    if approved_channel_enabled:
        api.include_router(approved_channel_router)

    # Public browser entry point: patient bearer authentication is mandatory here.
    # The legacy /execute route remains protected by the service API key middleware.
    @api.post("/patient/execute")
    @api.post("/execute")
    def execute_agent(user_input: UserQuery, request: Request):
        requires_patient_auth = (
            request.url.path == "/patient/execute"
            or os.getenv("PATIENT_AUTH_REQUIRED", "true").strip().lower() == "true"
        )
        if requires_patient_auth:
            with db_session(request) as db:
                authenticated_patient = account_for_token(db, bearer_token(request))
            if authenticated_patient is None:
                return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
            if str(user_input.id_number) != str(authenticated_patient.patient_id):
                return error_response(request, 403, "patient_identity_mismatch", "The requested patient does not match the authenticated account.")

        session_id = user_input.session_id or str(uuid4())
        thread_id = make_thread_id(user_input.id_number, session_id)
        config = {"recursion_limit": 20, "configurable": {"thread_id": thread_id}}

        try:
            with request.app.state.invoke_lock, (db_session(request) if requires_patient_auth else nullcontext()) as db:
                # Recheck after waiting for an in-flight turn or account deletion.
                if db is not None:
                    account = account_for_token(db, bearer_token(request), lock=True)
                    if account is None or account.id != authenticated_patient.id:
                        return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
                response = execute_chat_turn(
                    graph=request.app.state.graph,
                    config=config,
                    thread_id=thread_id,
                    patient_id=user_input.id_number,
                    user_text=user_input.messages,
                    request_id=request.state.request_id,
                    perform_action=_perform_pending_action,
                )
                messages = [
                    {"type": getattr(message, "type", "message"), "content": message.content}
                    for message in response.get("messages", [])
                ]
                if db is not None:
                    save_turn(db, account.id, session_id, user_input.messages, messages)
        except GraphUnavailableError:
            return error_response(request, 503, "service_unavailable", "Service dependencies are unavailable.")
        except Exception:
            logger.error("Agent execution failed", extra={"request_id": request.state.request_id})
            return error_response(request, 500, "agent_execution_failed", "The request could not be processed.")

        logger.info("Agent request completed", extra={"request_id": request.state.request_id})
        result_body: dict[str, Any] = {
            "session_id": session_id,
            "messages": messages,
            "request_id": request.state.request_id,
        }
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
