"""Signed keyset continuation tokens with a private request binding."""

import base64
import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from uuid import UUID


def sign(key: bytes, purpose: bytes, data: bytes) -> str:
    return hmac.new(key, purpose + b"\x00" + data, hashlib.sha256).hexdigest()


def binding_tag(key: bytes, *values: object) -> str:
    return sign(key, b"workplace-binding-v1", json.dumps(values, default=str).encode("utf-8"))


@dataclass(frozen=True)
class Cursor:
    binding: str
    after: tuple[UUID, ...]


def encode(key: bytes, binding: str, after: tuple[UUID, ...]) -> str:
    data = json.dumps([binding, [str(value) for value in after]], separators=(",", ":")).encode("ascii")
    body = base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")
    return body + "." + sign(key, b"workplace-cursor-v1", body.encode("ascii"))


def decode(key: bytes, value: str) -> Cursor:
    if len(value) > 1024 or not re.fullmatch(r"[A-Za-z0-9_-]+\.[0-9a-f]{64}", value):
        raise ValueError("Invalid directory cursor")
    body, signature = value.split(".")
    if not hmac.compare_digest(signature, sign(key, b"workplace-cursor-v1", body.encode("ascii"))):
        raise ValueError("Invalid directory cursor signature")
    binding, keys = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    if not isinstance(binding, str) or not isinstance(keys, list) or len(keys) not in {1, 2}:
        raise ValueError("Invalid directory cursor payload")
    return Cursor(binding, tuple(UUID(value) for value in keys))
