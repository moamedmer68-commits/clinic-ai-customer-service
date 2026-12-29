"""Versioned ORG, ADM and CAT routes for Feature 006 (Verify the clinic directory)."""

from __future__ import annotations

from datetime import date, datetime
import logging
import re
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _error, _locale, _parse_if_match
from clinic_platform.identity.sessions import IdentityError, SESSION_COOKIE
from support.api_common import error_response

router = APIRouter(prefix="/api/v1")

COMMANDS_WITH_KEY = frozenset({
    "apply",
    "doctor_profile",
    "file_register",
    "verify_submit",
    "verify_decide",
    "clinic_control",
    "branch_create",
    "assignment_create",
    "service_create",
    "price_create",
})
COMMANDS_WITH_REVISION = frozenset({"verify_decide", "branch_update"})


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BranchPayload(StrictBody):
    code: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name_ar: str = Field(min_length=1, max_length=160)
    name_en: str = Field(min_length=1, max_length=160)
    area_code: str = Field(min_length=1, max_length=64)
    public_phone: str = Field(min_length=5, max_length=32)
    tz: str = Field(default="Africa/Cairo", min_length=1, max_length=64)
    lat: float | None = None
    lon: float | None = None
    address: dict[str, Any] = Field(default_factory=dict)


class BranchUpdatePayload(StrictBody):
    name_ar: str | None = Field(default=None, min_length=1, max_length=160)
    name_en: str | None = Field(default=None, min_length=1, max_length=160)
    public_phone: str | None = Field(default=None, min_length=5, max_length=32)
    tz: str | None = Field(default=None, min_length=1, max_length=64)
    lat: float | None = None
    lon: float | None = None
    address: dict[str, Any] | None = None
    status: Literal["active", "suspended", "archived"] | None = None


class ClinicApplicationPayload(StrictBody):
    clinic_id: UUID | None = None
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    legal_name: str = Field(min_length=2, max_length=200)
    name_ar: str = Field(min_length=2, max_length=160)
    name_en: str = Field(min_length=2, max_length=160)
    public_profile: dict[str, Any] = Field(default_factory=dict)
    booking_policy: dict[str, Any] = Field(default_factory=dict)
    branch: BranchPayload


class DoctorSpecializationItem(StrictBody):
    code: str = Field(min_length=1, max_length=64)
    is_primary: bool = False


class DoctorQualificationItem(StrictBody):
    title: str = Field(min_length=1, max_length=160)
    institution: str = Field(min_length=1, max_length=160)
    year: int = Field(ge=1950, le=2100)
    file_id: UUID | None = None


class DoctorProfilePayload(StrictBody):
    name_ar: str = Field(min_length=2, max_length=160)
    name_en: str = Field(min_length=2, max_length=160)
    aliases: list[str] = Field(default_factory=list)
    issuer: str = Field(min_length=2, max_length=120)
    license_number: str = Field(min_length=3, max_length=120)
    photo_id: UUID | None = None
    gender: Literal["female", "male"] | None = None
    profile: dict[str, Any] = Field(default_factory=dict)
    specializations: list[DoctorSpecializationItem] = Field(default_factory=list)
    qualifications: list[DoctorQualificationItem] = Field(default_factory=list)


class FileRegisterPayload(StrictBody):
    clinic_id: UUID | None = None
    object_key: str = Field(min_length=3, max_length=256)
    purpose: Literal["clinic_license", "founder_id", "doctor_license", "qualification_proof", "doctor_portrait"]
    mime: str = Field(min_length=3, max_length=120)
    bytes: int = Field(ge=1, le=50_000_000)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: datetime | None = None


class FileScanPayload(StrictBody):
    scan_state: Literal["scanned", "accepted", "rejected"]


class VerificationSubmitPayload(StrictBody):
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    doctor_id: UUID | None = None
    file_id: UUID
    expires_at: datetime | None = None


class VerificationDecisionPayload(StrictBody):
    decision: Literal["approved", "declined", "renewal_required"]
    reason_code: str = Field(min_length=2, max_length=64)
    expires_at: datetime | None = None


class ClinicControlPayload(StrictBody):
    action: Literal["suspend", "reopen", "disable_publish", "enable_publish"]
    reason_code: str = Field(min_length=2, max_length=64)
    expires_at: datetime | None = None


class AssignmentPayload(StrictBody):
    doctor_id: UUID
    active_from: date
    active_until: date | None = None
    pricing_delegated: bool = False
    photo_id: UUID | None = None


class ServiceLabels(StrictBody):
    ar: str = Field(min_length=1, max_length=160)
    en: str = Field(min_length=1, max_length=160)


class ServicePayload(StrictBody):
    doctor_branch_id: UUID
    consultation_type_code: str = Field(min_length=1, max_length=64)
    labels: ServiceLabels
    minutes: int = Field(ge=1, le=1440)
    buffer_before: int = Field(default=0, ge=0, le=240)
    buffer_after: int = Field(default=0, ge=0, le=240)
    window_start: str | None = None
    window_end: str | None = None
    practice_photo_id: UUID | None = None


class PricePayload(StrictBody):
    service_id: UUID
    amount_minor: int = Field(ge=0)
    currency: Literal["EGP"] = "EGP"
    valid_from: datetime
    valid_until: datetime | None = None


class ScheduleImportPreviewPayload(StrictBody):
    rows: list[dict[str, Any]] = Field(min_length=1, max_length=200)


def _error_reply(request: Request, exc: IdentityError, locale: str):
    messages = {
        "conflict": ("The directory record conflicts with current state or schedule", "يتعارض سجل الدليل مع الحالة أو الجدول الحالي"),
        "stale_revision": ("The record changed. Reload and try again", "تغيّر السجل. أعد التحميل وحاول مجددًا"),
        "not_found": ("The requested directory record is unavailable", "سجل الدليل المطلوب غير متاح"),
    }
    if exc.code in messages:
        return error_response(request, exc.status, exc.code, messages[exc.code][locale == "ar-EG"])
    return _error(request, exc.code, retry_after=exc.retry_after)


def _run(request: Request, operation: str, *, success_status: int = 200, **params):
    locale = _locale(request.headers.get("Accept-Language", ""))
    try:
        service = getattr(request.app.state, "clinic_directory", None)
        if service is None:
            raise IdentityError("unavailable")
        if any(header in request.headers for header in OVERRIDE_HEADERS):
            raise IdentityError("validation_error")
        if operation in COMMANDS_WITH_KEY:
            key = request.headers.get("Idempotency-Key", "")
            if not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", key):
                raise IdentityError("validation_error")
            params["idempotency_key"] = key
        if operation in COMMANDS_WITH_REVISION:
            params["revision"] = _parse_if_match(request.headers.get("If-Match"))
        result = service.execute(
            operation,
            raw_token=None if "authorization" in request.headers else request.cookies.get(SESSION_COOKIE),
            csrf_header=request.headers.get("X-CSRF-Token"),
            origin_header=request.headers.get("Origin"),
            request_id=request.state.request_id,
            locale=locale,
            **params,
        )
    except IdentityError as exc:
        return _error_reply(request, exc, locale)

    return JSONResponse(result, status_code=success_status)


@router.post("/applications", status_code=201)
def submit_application(request: Request, body: ClinicApplicationPayload):
    return _run(request, "apply", success_status=201, **body.model_dump(mode="json"))


@router.get("/applications")
def list_applications(request: Request):
    return _run(request, "applications_read")


@router.post("/doctor-profiles", status_code=201)
def upsert_doctor_profile(request: Request, body: DoctorProfilePayload):
    return _run(request, "doctor_profile", success_status=201, **body.model_dump(mode="json"))


@router.post("/files", status_code=201)
def register_file(request: Request, body: FileRegisterPayload):
    return _run(request, "file_register", success_status=201, **body.model_dump(mode="json"))


@router.post("/files/{file_id}/scan")
def transition_file_scan(request: Request, file_id: UUID, body: FileScanPayload):
    return _run(request, "file_scan", file_id=str(file_id), **body.model_dump(mode="json"))


@router.post("/verifications", status_code=201)
def submit_verification(request: Request, body: VerificationSubmitPayload):
    return _run(request, "verify_submit", success_status=201, **body.model_dump(mode="json"))


@router.get("/admin/verifications")
def list_verification_queue(request: Request):
    return _run(request, "queue_read")


@router.post("/admin/verifications/{verification_id}/decision")
def decide_verification(request: Request, verification_id: UUID, body: VerificationDecisionPayload):
    return _run(request, "verify_decide", verification_id=str(verification_id), **body.model_dump(mode="json"))


@router.post("/admin/clinics/{clinic_id}/status")
def control_clinic(request: Request, clinic_id: UUID, body: ClinicControlPayload):
    return _run(request, "clinic_control", clinic_id=str(clinic_id), **body.model_dump(mode="json"))


@router.post("/clinics/{clinic_id}/branches", status_code=201)
def create_branch(request: Request, clinic_id: UUID, body: BranchPayload):
    return _run(request, "branch_create", success_status=201, clinic_id=str(clinic_id), **body.model_dump(mode="json"))


@router.patch("/clinics/{clinic_id}/branches/{branch_id}")
def update_branch(request: Request, clinic_id: UUID, branch_id: UUID, body: BranchUpdatePayload):
    return _run(
        request,
        "branch_update",
        clinic_id=str(clinic_id),
        branch_id=str(branch_id),
        **body.model_dump(mode="json", exclude_unset=True),
    )


@router.post("/clinics/{clinic_id}/branches/{branch_id}/assignments", status_code=201)
def create_assignment(request: Request, clinic_id: UUID, branch_id: UUID, body: AssignmentPayload):
    return _run(
        request,
        "assignment_create",
        success_status=201,
        clinic_id=str(clinic_id),
        branch_id=str(branch_id),
        **body.model_dump(mode="json"),
    )


@router.post("/clinics/{clinic_id}/branches/{branch_id}/services", status_code=201)
def create_service(request: Request, clinic_id: UUID, branch_id: UUID, body: ServicePayload):
    return _run(
        request,
        "service_create",
        success_status=201,
        clinic_id=str(clinic_id),
        branch_id=str(branch_id),
        **body.model_dump(mode="json"),
    )


@router.post("/clinics/{clinic_id}/branches/{branch_id}/prices", status_code=201)
def create_price(request: Request, clinic_id: UUID, branch_id: UUID, body: PricePayload):
    return _run(
        request,
        "price_create",
        success_status=201,
        clinic_id=str(clinic_id),
        branch_id=str(branch_id),
        **body.model_dump(mode="json"),
    )


@router.post("/clinics/{clinic_id}/branches/{branch_id}/schedule-imports/preview")
def preview_schedule_import(
    request: Request, clinic_id: UUID, branch_id: UUID, body: ScheduleImportPreviewPayload
):
    return _run(
        request,
        "import_preview",
        clinic_id=str(clinic_id),
        branch_id=str(branch_id),
        **body.model_dump(mode="json"),
    )


@router.get("/clinics/{clinic_id}/continuity")
def read_continuity_list(request: Request, clinic_id: UUID):
    return _run(request, "continuity_read", clinic_id=str(clinic_id))


@router.get("/clinics/{clinic_id}/preview")
def public_clinic_preview(request: Request, clinic_id: UUID):
    locale = _locale(request.headers.get("Accept-Language", ""))
    try:
        service = getattr(request.app.state, "clinic_directory", None)
        if service is None:
            raise IdentityError("unavailable")
        result = service.public_preview(clinic_id, locale=locale)
    except IdentityError as exc:
        return _error_reply(request, exc, locale)
    return JSONResponse(result, status_code=200)


class ClinicDirectoryAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if re.match(
                r"^/api/v1/(applications|doctor-profiles|files|verifications|admin/(verifications|clinics)|clinics/[^/]+/(branches|preview|continuity))",
                path,
            ):
                cleaned = re.sub(r"/(clinics|branches|files|verifications)/[^/]+", r"/\1/{id}", path)
                record.args = (*args[:2], cleaned, *args[3:])
        return True


def redact_clinic_directory_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, ClinicDirectoryAccessFilter) for item in access_log.filters):
        access_log.addFilter(ClinicDirectoryAccessFilter())
