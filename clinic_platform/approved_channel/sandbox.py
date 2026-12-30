"""Authenticate simulated calendar callbacks without reaching an external provider."""

from dataclasses import dataclass
from datetime import timezone
import hashlib
import hmac
import re
import time
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from clinic_platform.booking.service import canonical_digest


class CalendarEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["sandbox_calendar"]
    schema_revision: Literal[1]
    link_id: UUID
    link_revision: int = Field(strict=True, ge=1, le=2147483647)
    event_key: UUID
    busy: Literal[True]
    starts_at: AwareDatetime
    ends_at: AwareDatetime


@dataclass(frozen=True)
class OfflineCalendar:
    secret: str

    def sign(self, body: bytes, timestamp: str) -> str:
        message = b"caredesk:sandbox-calendar:v1:" + timestamp.encode("ascii") + b"." + body
        return hmac.new(self.secret.encode(), message, hashlib.sha256).hexdigest()

    def verify(self, body: bytes, timestamp: str, signature: str) -> dict:
        if not re.fullmatch(r"[0-9]{10}", timestamp) or not re.fullmatch(r"[a-f0-9]{64}", signature):
            raise ValueError("invalid_calendar_signature")
        if abs(time.time() - int(timestamp)) > 300 or not hmac.compare_digest(self.sign(body, timestamp), signature):
            raise ValueError("invalid_calendar_signature")
        try:
            parsed = CalendarEvent.model_validate_json(body)
        except ValidationError:
            raise ValueError("invalid_calendar_event") from None
        event = parsed.model_dump(mode="json")
        event["starts_at"] = parsed.starts_at.astimezone(timezone.utc).isoformat()
        event["ends_at"] = parsed.ends_at.astimezone(timezone.utc).isoformat()
        return {**event, "digest": canonical_digest(event)}
