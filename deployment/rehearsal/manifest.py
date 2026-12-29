"""Validate a protected, authenticated inventory for a synthetic batch."""

import copy
import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ManifestError(ValueError):
    def __init__(self) -> None:
        super().__init__("invalid_manifest")


TOKEN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:/-]{0,127}")
HEX_DIGEST = re.compile(r"[0-9a-f]{64}")
SOURCE_FIELDS = {
    "id", "installation", "domain", "relation", "backend", "authority", "clinic", "branch",
    "revision", "zone", "digest", "period_start", "period_end",
}
MANIFEST_FIELDS = {
    "version", "classification", "purpose", "batch_id", "actor", "valid_until",
    "mapping_revision", "reviewer", "sources",
}
SOURCE_RELATIONS = {"schedule", "appointment_slots", "patient_accounts", "pending_actions"}


@dataclass(frozen=True)
class Source:
    id: str
    installation: str
    domain: str
    relation: str
    backend: str
    authority: str
    clinic: UUID
    branch: UUID
    revision: str
    zone: str
    digest: str
    period_start: datetime
    period_end: datetime


@dataclass(frozen=True)
class Manifest:
    batch_id: UUID
    actor: UUID
    reviewer: str
    mapping_revision: str
    valid_until: datetime
    sources: tuple[Source, ...]
    digest: str
    mapping_digest: str | None


def canonical_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest_document(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def sign_manifest(payload: dict, key: bytes) -> dict:
    """Authenticate the synthetic inventory with a separately provisioned key."""
    if len(key) < 32:
        raise ManifestError()
    detached = copy.deepcopy(payload)
    return {"manifest": detached, "tag": hmac.digest(key, canonical_bytes(detached), "sha256").hex()}


def token(value: object) -> str:
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ManifestError()
    return value


def iso_instant(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ManifestError()
    return result.astimezone(UTC)


def checked_digest(value: object) -> str:
    if not isinstance(value, str) or not HEX_DIGEST.fullmatch(value):
        raise ManifestError()
    return value


def source_from_payload(value: dict) -> Source:
    if set(value) != SOURCE_FIELDS:
        raise ManifestError()
    fields = {name: token(value[name]) for name in SOURCE_FIELDS if name not in {"period_start", "period_end"}}
    start, end = (iso_instant(value[name]) for name in ("period_start", "period_end"))
    backend, relation = fields["backend"], fields["relation"]
    if not (
        start < end and relation in SOURCE_RELATIONS and backend in {"csv", "sqlite", "postgresql"}
        and ((backend == "csv") == (relation == "schedule"))
    ):
        raise ManifestError()
    ZoneInfo(fields["zone"])
    checked_digest(fields["digest"])
    return Source(**{
        **fields, "clinic": UUID(fields["clinic"]), "branch": UUID(fields["branch"]),
        "period_start": start, "period_end": end,
    })


def verify_manifest(document: object, key: bytes, *, now: datetime | None = None) -> Manifest:
    try:
        if not isinstance(document, dict) or set(document) != {"manifest", "tag"}:
            raise ManifestError()
        payload = document["manifest"]
        if len(key) < 32 or not isinstance(payload, dict) or not hmac.compare_digest(
            hmac.digest(key, canonical_bytes(payload), "sha256").hex(), checked_digest(document["tag"]),
        ):
            raise ManifestError()
        if set(payload) - {"mapping_digest"} != MANIFEST_FIELDS or (
            type(payload["version"]) is not int or payload["version"] != 1
            or payload["classification"] != "synthetic" or payload["purpose"] != "legacy-rehearsal"
        ):
            raise ManifestError()
        end = iso_instant(payload["valid_until"])
        if end <= (now or datetime.now(UTC)):
            raise ManifestError()
        if not isinstance(payload["sources"], list) or not 1 <= len(payload["sources"]) <= 50:
            raise ManifestError()
        sources = tuple(source_from_payload(entry) for entry in payload["sources"])
        if len({source.id for source in sources}) != len(sources):
            raise ManifestError()
        authority = sorted(sources, key=lambda source: (source.installation, source.domain, source.period_start))
        for current, following in zip(authority, authority[1:]):
            if (current.installation, current.domain) == (following.installation, following.domain) and current.period_end > following.period_start:
                raise ManifestError()
        return Manifest(
            batch_id=UUID(payload["batch_id"]), actor=UUID(payload["actor"]), reviewer=token(payload["reviewer"]),
            mapping_revision=token(payload["mapping_revision"]), valid_until=end, sources=sources,
            digest=digest_document(payload),
            mapping_digest=checked_digest(payload["mapping_digest"]) if "mapping_digest" in payload else None,
        )
    except (AttributeError, KeyError, TypeError, ValueError, ZoneInfoNotFoundError) as error:
        raise ManifestError() from error
