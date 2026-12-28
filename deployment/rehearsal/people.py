"""Scope synthetic account and patient projections to reviewed identities."""

import re
from uuid import UUID, uuid5

from deployment.rehearsal.manifest import digest_document


REHEARSAL_NAMESPACE = UUID("a29b2bcb-2f0e-46dc-97db-98d91892e5da")
SYNTHETIC_EMAIL = re.compile(r"[a-z0-9][a-z0-9._+\-]{0,63}@[a-z0-9.-]{1,185}\.invalid")
E164_PHONE = re.compile(r"\+[1-9][0-9]{7,14}")


def stable_id(relation: str, *keys) -> UUID:
    return uuid5(REHEARSAL_NAMESPACE, digest_document([relation, *[str(key) for key in keys]]))


def patient_number(value) -> int | None:
    if value in (None, ""):
        return None
    if type(value) is int and 1_000_000 <= value <= 99_999_999:
        return value
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{6,7}", value):
        return int(value)
    raise ValueError("invalid_patient_number")


def validate_phone(value) -> str | None:
    """Validate optional E.164 phone without treating phone numbers as unique keys."""
    if value in (None, ""):
        return None
    if not isinstance(value, str) or not E164_PHONE.fullmatch(value):
        raise ValueError("invalid_contact")
    return value


def scope_values(source, batch_id) -> dict:
    return {"batch_id": batch_id, "clinic_id": source.clinic, "branch_id": source.branch}


def account_record(row, batch_id) -> dict:
    values = row.values
    email = values.get("email")
    status = values.get("status")
    if not isinstance(email, str) or not SYNTHETIC_EMAIL.fullmatch(email.strip().lower()):
        raise ValueError("invalid_contact")
    validate_phone(values.get("phone"))
    number = patient_number(values.get("patient_id"))
    if status not in {"pending_review", "approved", "disabled"} or (
        (status == "pending_review" and number is not None) or (status == "approved" and number is None)
    ):
        raise ValueError("invalid_account_state")
    return {
        **scope_values(row.source, batch_id),
        "id": stable_id("account_projection", row.source.installation, row.key),
        "status": status, "legacy_number": number, "email_digest": digest_document(email.strip().lower()),
    }


def patient_record(source, batch_id, number: int, linked_account: dict | None) -> dict:
    return {
        **scope_values(source, batch_id),
        "id": stable_id("patient_projection", source.clinic, source.branch, number),
        "assigned_number": number, "account_id": linked_account["id"] if linked_account else None,
    }
