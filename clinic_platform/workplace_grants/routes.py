"""Versioned TEAM commands backed by the existing staff session."""

from __future__ import annotations

import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _error, _locale, _parse_if_match
from clinic_platform.identity.sessions import IdentityError, SESSION_COOKIE
from support.api_common import error_response

router = APIRouter(prefix="/api/v1")
Role = Literal["clinic_owner", "clinic_manager", "doctor", "receptionist", "accountant"]
COMMANDS_WITH_KEY = {"create", "accept", "approve", "update"}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InvitationRequest(StrictBody):
    recipient_email: str = Field(min_length=3, max_length=254)
    role: Role
    branch_id: UUID | None
    resend: bool = False


class ProofRequest(StrictBody):
    proof: str = Field(min_length=32, max_length=256, pattern=r"^[A-Za-z0-9_-]+$")


class GrantUpdate(StrictBody):
    grant_id: UUID
    action: Literal["suspend", "revoke", "replace"]
    role: Role | None = None
    branch_id: UUID | None = None


def _run(request: Request, operation: str, *, success_status: int = 200, **params):
    locale = _locale(request.headers.get("Accept-Language", ""))
    try:
        service = getattr(request.app.state, "workplace_grants", None)
        if service is None:
            raise IdentityError("unavailable")
        if any(header in request.headers for header in OVERRIDE_HEADERS):
            raise IdentityError("validation_error")
        if operation in COMMANDS_WITH_KEY:
            key = request.headers.get("Idempotency-Key", "")
            if not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", key):
                raise IdentityError("validation_error")
            params["idempotency_key"] = key
        if operation == "update":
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
        messages = {
            "conflict": ("The change conflicts with the current invitation or grant", "يتعارض التغيير مع حالة الدعوة أو الصلاحية الحالية"),
            "expired": ("The invitation has expired", "انتهت صلاحية الدعوة"),
            "stale_revision": ("The membership changed. Reload and try again", "تغيّرت العضوية. أعد تحميل الصفحة وحاول مجددًا"),
        }
        if exc.code in messages:
            return error_response(request, exc.status, exc.code, messages[exc.code][locale == "ar-EG"])
        return _error(request, exc.code, retry_after=exc.retry_after)

    if success_status == 204:
        return Response(status_code=204)
    return JSONResponse(result, status_code=success_status)


@router.post("/clinics/{clinic_id}/invitations", status_code=201)
def create_invitation(request: Request, clinic_id: UUID, body: InvitationRequest):
    return _run(request, "create", success_status=201, clinic_id=clinic_id, **body.model_dump())


@router.get("/clinics/{clinic_id}/invitations")
def list_invitations(request: Request, clinic_id: UUID, branch_id: UUID | None = None):
    return _run(request, "list_invitations", clinic_id=clinic_id, branch_id=branch_id)


@router.delete("/clinics/{clinic_id}/invitations/{invitation_id}", status_code=204)
def revoke_invitation(request: Request, clinic_id: UUID, invitation_id: UUID):
    return _run(request, "revoke", success_status=204, clinic_id=clinic_id, invitation_id=invitation_id)


@router.post("/clinics/{clinic_id}/invitations/{invitation_id}/approve")
def approve_invitation(request: Request, clinic_id: UUID, invitation_id: UUID):
    return _run(request, "approve", clinic_id=clinic_id, invitation_id=invitation_id)


@router.post("/invitations/preview")
def preview_invitation(request: Request, body: ProofRequest):
    return _run(request, "preview", proof=body.proof)


@router.post("/invitations/accept")
def accept_invitation(request: Request, body: ProofRequest):
    return _run(request, "accept", proof=body.proof)


@router.post("/invitations/decline")
def decline_invitation(request: Request, body: ProofRequest):
    return _run(request, "decline", proof=body.proof)


@router.get("/clinics/{clinic_id}/members")
def list_members(request: Request, clinic_id: UUID, branch_id: UUID | None = None):
    return _run(request, "members", clinic_id=clinic_id, branch_id=branch_id)


@router.patch("/clinics/{clinic_id}/members/{member_id}")
def update_member(request: Request, clinic_id: UUID, member_id: UUID, body: GrantUpdate):
    return _run(request, "update", clinic_id=clinic_id, member_id=member_id, **body.model_dump())


class GrantAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if re.match(r"^/api/v1/(invitations/|clinics/[^/]+/(invitations|members)(?:/|$))", path):
                cleaned = path
                if path.startswith("/api/v1/clinics/"):
                    cleaned = re.sub(r"/clinics/[^/]+", "/clinics/{id}", path)
                    cleaned = re.sub(r"/(invitations|members)/[^/]+", r"/\1/{id}", cleaned)
                record.args = (*args[:2], cleaned, *args[3:])
        return True


def redact_grant_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, GrantAccessFilter) for item in access_log.filters):
        access_log.addFilter(GrantAccessFilter())
