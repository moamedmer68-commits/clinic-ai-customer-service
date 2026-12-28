"""Resolve a global doctor identity through effective scope evidence."""

from datetime import date
from uuid import UUID

from deployment.rehearsal.manifest import digest_document, token
from deployment.rehearsal.people import scope_values, stable_id


def assignment_record(mapping: dict, source, values: dict, on_day: date, batch_id) -> dict:
    claim = values.get("doctor_name")
    matches = []
    for profile in mapping["doctors"]:
        doctor_id = UUID(profile["id"])
        proof = token(profile["proof"])
        for assignment in profile["assignments"]:
            if (assignment["clinic"], assignment["branch"], assignment["legacy_label"]) != (str(source.clinic), str(source.branch), claim):
                continue
            start = date.fromisoformat(assignment["active_from"])
            end = date.fromisoformat(assignment["active_until"]) if assignment.get("active_until") else None
            if end is not None and end <= start:
                continue
            if start <= on_day and (end is None or on_day < end):
                matches.append((doctor_id, proof))
    if len(matches) != 1:
        raise ValueError("unproven_doctor")
    doctor_id, proof = matches[0]
    return {
        **scope_values(source, batch_id),
        "id": stable_id("doctor_assignment", source.clinic, source.branch, doctor_id),
        "doctor_id": doctor_id, "proof_digest": digest_document(proof),
    }
