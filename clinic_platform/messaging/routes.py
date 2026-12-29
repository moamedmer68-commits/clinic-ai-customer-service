"""Versioned patient and branch feature endpoints for queue updates."""

from __future__ import annotations

from datetime import time
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict

from clinic_platform.booking.service import canonical_digest, sha256_hex
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale
from clinic_platform.identity.sessions import SESSION_COOKIE, IdentityError

router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"
_KEY = re.compile(r"[A-Za-z0-9_-]{1,128}")
_REVISION = re.compile(r'"(0|[1-9][0-9]{0,8})"')

_MESSAGES = {
    "unauthorized": ("Sign in to continue.", "سجّل الدخول عشان تكمّل."),
    "forbidden": ("This action is unavailable for your account.", "الإجراء ده مش متاح لحسابك."),
    "not_found": ("This record is unavailable.", "البيانات دي مش متاحة."),
    "expired": ("This offer expired. Refresh your waiting list.", "العرض انتهى. حدّث قائمة الانتظار."),
    "stale_revision": ("This record changed. Refresh and try again.", "البيانات اتغيّرت. حدّث الصفحة وحاول تاني."),
    "conflict": ("This action is unavailable now. Check the latest status.", "الإجراء ده مش متاح دلوقتي. راجع آخر تحديث."),
    "validation_error": ("Check the details and try again.", "راجع البيانات وحاول تاني."),
    "unavailable": ("Updates are temporarily unavailable. Try again shortly.", "التحديثات مش متاحة مؤقتًا. حاول تاني بعد شوية."),
}


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Enrollment(Body):
    service_id: UUID
    earliest: AwareDatetime
    latest: AwareDatetime


class Match(Body):
    slot_id: UUID


class Delay(Body):
    queue_id: UUID


class Preference(Body):
    purpose: Literal["reminders", "clinic_updates"]
    channel: Literal["sms", "email", "web_push"]
    enabled: bool
    locale: Literal["ar-EG", "en-EG"]
    quiet_start: time | None = None
    quiet_end: time | None = None


def _headers(locale: str) -> dict[str, str]:
    return {"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"}


def _response(request: Request, action: str, *, status: int = 200, versioned: bool = False, **params):
    locale = _locale(request.headers.get("accept-language", ""))
    headers = _headers(locale)
    try:
        if any(name in request.headers for name in OVERRIDE_HEADERS):
            raise IdentityError("validation_error")
        if versioned:
            revision = _REVISION.fullmatch(request.headers.get("if-match", ""))
            if revision is None:
                raise IdentityError("validation_error")
            params["version"] = int(revision[1])
        service = request.app.state.queue_updates
        if service is None:
            raise IdentityError("unavailable")
        payload = service.execute(
            action, params, raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"), origin=request.headers.get("origin"),
            write=request.method != "GET", request_id=request.state.request_id,
        )
        if "version" in payload:
            headers["ETag"] = f'"{payload["version"]}"'
        return JSONResponse(payload, status_code=status, headers=headers)
    except IdentityError as exc:
        messages = _MESSAGES.get(exc.code, _MESSAGES["unavailable"])
        return JSONResponse(
            {"error": {"code": exc.code, "message": messages[locale == "ar-EG"]},
             "request_id": request.state.request_id},
            status_code=exc.status, headers=headers,
        )


@router.get(BRANCH + "/waitlist")
def waiting(request: Request, clinic_id: UUID, branch_id: UUID):
    return _response(request, "waiting", clinic=clinic_id, branch=branch_id)


@router.post(BRANCH + "/waitlist")
def join(request: Request, clinic_id: UUID, branch_id: UUID, body: Enrollment):
    key = request.headers.get("idempotency-key", "")
    if not _KEY.fullmatch(key):
        locale = _locale(request.headers.get("accept-language", ""))
        return JSONResponse(
            {"error": {"code": "validation_error", "message": _MESSAGES["validation_error"][locale == "ar-EG"]},
             "request_id": request.state.request_id}, status_code=422, headers=_headers(locale),
        )
    digest = canonical_digest({
        **body.model_dump(mode="json"), "clinic_id": str(clinic_id), "branch_id": str(branch_id),
    })
    return _response(request, "join", status=201, clinic=clinic_id, branch=branch_id, service=body.service_id,
                     earliest=body.earliest, latest=body.latest, key=sha256_hex(key), digest=digest)


@router.post(BRANCH + "/waitlist/match")
def match(request: Request, clinic_id: UUID, branch_id: UUID, body: Match):
    return _response(request, "match", clinic=clinic_id, branch=branch_id, slot=body.slot_id)


@router.post(BRANCH + "/waitlist/{entry_id}/{decision}")
def decide(request: Request, clinic_id: UUID, branch_id: UUID, entry_id: UUID, decision: Literal["accept", "decline", "leave"]):
    return _response(request, "decide", versioned=True, clinic=clinic_id, branch=branch_id,
                     entry=entry_id, decision=decision)


@router.get("/me/queue/{visit}")
def turn(request: Request, visit: str):
    return _response(request, "turn", visit=visit)


@router.get(BRANCH + "/queue/events")
def branch(request: Request, clinic_id: UUID, branch_id: UUID, cursor: str | None = None):
    return _response(request, "branch", clinic=clinic_id, branch=branch_id, cursor=cursor)


@router.get("/me/notification-preferences")
def preferences(request: Request):
    return _response(request, "preferences")


@router.put("/me/notification-preferences")
def set_preference(request: Request, body: Preference):
    return _response(request, "set_preference", versioned=True, purpose=body.purpose,
                     channel=body.channel, enabled=body.enabled, locale=body.locale,
                     start=body.quiet_start, end=body.quiet_end)


@router.get("/me/notifications")
def inbox(request: Request):
    return _response(request, "inbox")


@router.post("/me/notifications/{notice_id}/read")
def read_notice(request: Request, notice_id: UUID):
    return _response(request, "read_notice", versioned=True, notice=notice_id)


@router.post(BRANCH + "/delay-notices")
def delay(request: Request, clinic_id: UUID, branch_id: UUID, body: Delay):
    return _response(request, "delay", status=202, versioned=True, clinic=clinic_id,
                     branch=branch_id, entry=body.queue_id)


@router.post(BRANCH + "/queue-reminders")
def reminders(request: Request, clinic_id: UUID, branch_id: UUID):
    return _response(request, "reminders", status=202, clinic=clinic_id, branch=branch_id)


@router.get(BRANCH + "/queue-notifications")
def delivery_status(request: Request, clinic_id: UUID, branch_id: UUID):
    return _response(request, "delivery", clinic=clinic_id, branch=branch_id, notice=None)


@router.post(BRANCH + "/queue-notifications/{notice_id}/simulate")
def simulate_delivery(request: Request, clinic_id: UUID, branch_id: UUID, notice_id: UUID):
    return _response(request, "delivery", clinic=clinic_id, branch=branch_id, notice=notice_id)


@router.post(BRANCH + "/queue-outbox/{event_id}/replay")
def replay_outbox_event(request: Request, clinic_id: UUID, branch_id: UUID, event_id: UUID):
    return _response(request, "outbox_replay", status=202, clinic=clinic_id, branch=branch_id, event_id=event_id)


class QueueUpdatesAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if record.name != "uvicorn.access" or not isinstance(record.args, tuple) or len(record.args) != 5:
            return True
        peer, method, target, protocol, status = record.args
        if isinstance(target, str) and re.search(
            r"/(?:waitlist|me/queue|queue/events|me/notification-preferences|me/notifications|delay-notices|queue-reminders|queue-notifications|queue-outbox)(?:[/?]|$)",
            target,
        ):
            record.args = (peer, method, "/api/v1/[queue-update]", protocol, status)
        return True


def redact_queue_updates_access_logs() -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, QueueUpdatesAccessFilter) for item in access.filters):
        access.addFilter(QueueUpdatesAccessFilter())
