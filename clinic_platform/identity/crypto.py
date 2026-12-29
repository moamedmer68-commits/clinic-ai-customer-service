"""Cryptographic, normalization, TOTP, recovery code, and redaction helpers for Feature 003."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import struct
import time

PBKDF2_ITERATIONS = 310_000
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_E164_RE = re.compile(r"^\+[1-9][0-9]{7,14}$")
_SENSITIVE_KV_RE = re.compile(r"(?i)(token|password|secret|code|email|authorization)\s*[=:]\s*\S+")
_EMAIL_IN_TEXT_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def normalize_email(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("invalid_email")
    normalized = raw.strip().lower()
    if not normalized or len(normalized) > 254 or not _EMAIL_RE.fullmatch(normalized):
        raise ValueError("invalid_email")
    return normalized


def normalize_e164_phone(raw: str | None) -> str | None:
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError("invalid_phone")
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not _E164_RE.fullmatch(cleaned):
        raise ValueError("invalid_phone")
    return cleaned


def validate_password_policy(password: str) -> str:
    if not isinstance(password, str) or not (12 <= len(password) <= 128):
        raise ValueError("invalid_password")
    return password


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS) -> str:
    validate_password_policy(password)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str | None) -> bool:
    if not password or not encoded:
        return False
    parts = encoded.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    if iterations < 100_000:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def verify_legacy_pbkdf2(password: str, salt_hex: str, digest_hex: str) -> bool:
    if not password or not salt_hex or not digest_hex:
        return False
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return hmac.compare_digest(actual, expected)


def new_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def token_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_code(secret_b32: str, *, timestamp: int | None = None, step: int = 30, digits: int = 6) -> str:
    padded = secret_b32.upper() + "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int((time.time() if timestamp is None else timestamp) // step)
    msg = struct.pack(">Q", counter)
    mac = hmac.new(key, msg, hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    code_int = (struct.unpack(">I", mac[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return f"{code_int:0{digits}d}"


def verify_totp(secret_b32: str, code: str, *, timestamp: int | None = None, window: int = 1) -> bool:
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code.strip()):
        return False
    cleaned = code.strip()
    now = int(time.time() if timestamp is None else timestamp)
    for drift in range(-window, window + 1):
        candidate = totp_code(secret_b32, timestamp=now + drift * 30)
        if hmac.compare_digest(candidate, cleaned):
            return True
    return False


def generate_recovery_codes(count: int = 6) -> list[str]:
    codes: list[str] = []
    for _ in range(count):
        raw = secrets.token_hex(5).upper()
        codes.append(f"{raw[:5]}-{raw[5:]}")
    return codes


def redact_sensitive_text(value: str) -> str:
    redacted = _SENSITIVE_KV_RE.sub(lambda m: f"{m.group(1)}=[REDACTED]", value)
    return _EMAIL_IN_TEXT_RE.sub("[REDACTED_EMAIL]", redacted)
