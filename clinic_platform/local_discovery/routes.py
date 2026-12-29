"""Versioned API routes and access log redaction for Feature 017 (Extend local discovery)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import logging
import re
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import IdentityError, SESSION_COOKIE
from .service import Caller, LocalDiscoveryError, LocalDiscoveryService


router = APIRouter(prefix="/api/v1")

_CODE_RE = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
_MESSAGES = {
    "unauthorized": ("Sign in to manage branch discovery settings.", "سجّل دخولك علشان تدير إعدادات الفرع."),
    "forbidden": ("You do not have permission for this action.", "مش مسموح لك تعمل الإجراء ده."),
    "not_found": ("This directory record is unavailable.", "السجل ده مش متاح في الدليل."),
    "conflict": ("An active agreement already covers part of these dates. End the current period first.",
                 "فيه اتفاق تأمين ساري بالفعل في الفترة دي. انهي الفترة الحالية الأول."),
    "stale_revision": ("The record changed. Reload and try again.", "السجل اتغيّر. حدّث الصفحة وحاول تاني."),
    "consent_required": ("Explicit location consent is required before sending coordinates.",
                         "لازم توافق على مشاركة الموقع الأول قبل إرسال الإحداثيات."),
    "ratings_unavailable": ("Verified published ratings are not available for filtering yet.",
                            "التقييمات الموثّقة مش متاحة للفلترة حاليًا."),
    "validation_error": ("Check the discovery filters or details and try again.",
                         "راجع اختيارات البحث أو البيانات وحاول تاني."),
    "unavailable": ("Local discovery is unavailable right now. Try again shortly.",
                    "البحث المحلي مش متاح دلوقتي. حاول تاني بعد شوية."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NearbyRequest(StrictBody):
    location_consent: bool = False
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    radius_km: float = Field(default=10.0, ge=0.5, le=100.0)
    governorate: str = Field(default="", max_length=64, pattern=r"^[a-z0-9_-]*$")
    area: str = Field(default="", max_length=64, pattern=r"^[a-z0-9_-]*$")
    insurance_code: str = Field(default="", max_length=64, pattern=r"^[a-z0-9-]*$")
    visit_date: date | None = None
    min_rating: float | None = Field(default=None, ge=1.0, le=5.0)

    @model_validator(mode="after")
    def paired_coords(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Provide both lat and lon or omit both")
        return self


class BranchInsuranceBody(StrictBody):
    branch_insurance_id: UUID | None = None
    provider_code: str | None = Field(default=None, max_length=64, pattern=_CODE_RE)
    valid_from: date | None = None
    valid_until: date | None = None
    terms: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def valid_mode(self):
        if self.branch_insurance_id is not None:
            if self.valid_until is None:
                raise ValueError("valid_until is required when ending an agreement")
            return self
        if not self.provider_code or self.valid_from is None or not self.terms or not self.terms.strip():
            raise ValueError("provider_code, valid_from, and terms are required to create an agreement")
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from")
        return self


class BranchCoordinatesBody(StrictBody):
    lat: Decimal | None = Field(default=None, ge=Decimal("-90"), le=Decimal("90"), max_digits=9, decimal_places=6)
    lon: Decimal | None = Field(default=None, ge=Decimal("-180"), le=Decimal("180"), max_digits=9, decimal_places=6)

    @model_validator(mode="after")
    def paired_coords(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Provide both lat and lon or clear both")
        return self


def _reply(request: Request, payload: dict, status: int = 200) -> JSONResponse:
    locale = _locale(request.headers.get("Accept-Language", ""))
    return JSONResponse(
        payload,
        status_code=status,
        headers={"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"},
    )


def _failure(request: Request, exc: LocalDiscoveryError) -> JSONResponse:
    locale = _locale(request.headers.get("Accept-Language", ""))
    en, ar = _MESSAGES.get(exc.code, _MESSAGES["unavailable"])
    return _reply(
        request,
        {"error": {"code": exc.code, "message": ar if locale == "ar-EG" else en}, "request_id": request.state.request_id},
        exc.status,
    )


def _service(request: Request) -> LocalDiscoveryService:
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise LocalDiscoveryError("validation_error")
    service = getattr(request.app.state, "local_discovery", None)
    if service is None:
        raise LocalDiscoveryError("unavailable")
    return service


def _caller(request: Request) -> Caller:
    return Caller(
        request.cookies.get(SESSION_COOKIE),
        request.headers.get("X-CSRF-Token"),
        request.headers.get("Origin"),
        request.state.request_id,
    )


def _revision(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("If-Match"))
    except IdentityError as exc:
        raise LocalDiscoveryError(exc.code) from None


@router.post("/directory/nearby")
def nearby(request: Request, body: NearbyRequest):
    try:
        service = _service(request)
        locale = _locale(request.headers.get("Accept-Language", ""))
        result = service.nearby(
            location_consent=body.location_consent,
            lat=body.lat,
            lon=body.lon,
            radius_km=body.radius_km,
            governorate=body.governorate,
            area=body.area,
            insurance_code=body.insurance_code,
            visit_date=body.visit_date,
            min_rating=body.min_rating,
            request_id=request.state.request_id,
            locale=locale,
        )
        return _reply(request, result)
    except LocalDiscoveryError as exc:
        return _failure(request, exc)


@router.get("/directory/insurers")
def insurers(request: Request):
    try:
        service = _service(request)
        return _reply(request, service.list_insurers(request.state.request_id))
    except LocalDiscoveryError as exc:
        return _failure(request, exc)


@router.get("/directory/local-doctors")
def local_doctors(
    request: Request,
    governorate: str = Query(default="", max_length=64, pattern=r"^[a-z0-9_-]*$"),
    area: str = Query(default="", max_length=64, pattern=r"^[a-z0-9_-]*$"),
    insurance_code: str = Query(default="", max_length=64, pattern=r"^[a-z0-9-]*$"),
    visit_date: date | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=1.0, le=5.0),
):
    try:
        service = _service(request)
        locale = _locale(request.headers.get("Accept-Language", ""))
        result = service.local_doctors(
            governorate=governorate,
            area=area,
            insurance_code=insurance_code,
            visit_date=visit_date,
            min_rating=min_rating,
            request_id=request.state.request_id,
            locale=locale,
        )
        return _reply(request, result)
    except LocalDiscoveryError as exc:
        return _failure(request, exc)


@router.get("/directory/doctors/{doctor_id}/reviews")
def doctor_reviews(request: Request, doctor_id: UUID):
    try:
        service = _service(request)
        return _reply(request, service.doctor_reviews(doctor_id, request.state.request_id))
    except LocalDiscoveryError as exc:
        return _failure(request, exc)


@router.post("/clinics/{clinic_id}/branches/{branch_id}/insurance")
def manage_branch_insurance(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: BranchInsuranceBody,
):
    try:
        service = _service(request)
        expected_version = _revision(request) if body.branch_insurance_id is not None else None
        result = service.manage_branch_insurance(
            clinic_id,
            branch_id,
            body.model_dump(mode="json", exclude_none=True),
            expected_version,
            _caller(request),
        )
        return _reply(request, result, 201 if result.get("created") else 200)
    except LocalDiscoveryError as exc:
        return _failure(request, exc)


@router.post("/clinics/{clinic_id}/branches/{branch_id}/coordinates")
def update_branch_coordinates(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: BranchCoordinatesBody,
):
    try:
        service = _service(request)
        result = service.update_branch_coordinates(
            clinic_id,
            branch_id,
            body.lat,
            body.lon,
            _revision(request),
            _caller(request),
        )
        return _reply(request, result, 200)
    except LocalDiscoveryError as exc:
        return _failure(request, exc)


class LocalDiscoveryAccessFilter(logging.Filter):
    _path = re.compile(
        r"^(.*/?api/v1)/(?:directory/(?:nearby|insurers|local-doctors|doctors/[^/]+/reviews)"
        r"|clinics/[^/]+/branches/[^/]+/(?:insurance|coordinates))(?:[/?.]|$)"
    )

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, path, version, status = record.args
            if isinstance(path, str) and self._path.match(path):
                record.args = (address, method, "/api/v1/[local-discovery]", version, status)
        return True


def redact_local_discovery_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, LocalDiscoveryAccessFilter) for item in access_log.filters):
        access_log.addFilter(LocalDiscoveryAccessFilter())
