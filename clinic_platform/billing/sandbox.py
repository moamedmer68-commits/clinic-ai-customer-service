"""In-process provider emulator. It has no network or payment credentials."""

from dataclasses import dataclass
import hashlib
import hmac
import json
import time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class SandboxError(Exception):
    """Unverified sandbox event."""


class PaymentEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    environment: Literal["sandbox"]
    event_key: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,128}$")
    reference: UUID
    outcome: Literal["captured", "failed"]
    amount_minor: int = Field(strict=True, ge=1, le=10**12)
    currency: Literal["EGP"]


@dataclass(frozen=True)
class SandboxAdapter:
    signing_secret: str

    def signature(self, raw: bytes, timestamp: str) -> str:
        return hmac.new(self.signing_secret.encode(), timestamp.encode() + b"." + raw, "sha256").hexdigest()

    def verify(self, raw: bytes, timestamp: str, signature: str) -> dict:
        if len(timestamp) != 10 or not timestamp.isascii() or not timestamp.isdecimal():
            raise SandboxError
        if abs(time.time() - int(timestamp)) > 300:
            raise SandboxError
        if len(signature) != 64 or not signature.isascii() or not hmac.compare_digest(
            self.signature(raw, timestamp), signature
        ):
            raise SandboxError
        try:
            event = PaymentEvent.model_validate_json(raw)
        except ValidationError:
            raise SandboxError from None
        clean = event.model_dump(mode="json")
        canonical = json.dumps(clean, sort_keys=True, separators=(",", ":"))
        return {**clean, "digest": hashlib.sha256(canonical.encode()).hexdigest()}

    def simulate(self, checkout: dict, outcome: str) -> dict:
        raw = json.dumps({
            "environment": "sandbox",
            "event_key": f'{checkout["provider_reference"]}-{outcome}',
            "reference": checkout["provider_reference"],
            "outcome": outcome,
            "amount_minor": checkout["amount_minor"],
            "currency": checkout["currency"],
        }).encode()
        timestamp = str(int(time.time()))
        return self.verify(raw, timestamp, self.signature(raw, timestamp))

    def refund(self, reference: str) -> str:
        # A stable outcome per approved reference is sufficient for this local emulator.
        return str(UUID(reference))
