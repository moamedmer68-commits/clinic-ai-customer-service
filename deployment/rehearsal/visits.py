"""Create an initial provenance record with every synthetic legacy visit."""

from deployment.rehearsal.people import scope_values, stable_id


def visit_records(row, manifest, slot, patient, fee: dict | None) -> tuple[dict, dict]:
    amount, currency = (None, None) if fee is None else (fee["amount_minor"], fee["currency"])
    if fee is not None and (
        type(amount) is not int or not 0 <= amount < 2**63
        or not isinstance(currency, str) or len(currency) != 3 or not currency.isascii() or not currency.isalpha() or not currency.isupper()
    ):
        raise ValueError("invalid_price")
    scope = scope_values(row.source, manifest.batch_id)
    visit_id = stable_id("visit_projection", slot["id"])
    return (
        {**scope, "id": visit_id, "slot_id": slot["id"], "patient_id": patient["id"], "amount_minor": amount, "currency": currency},
        {**scope, "id": stable_id("visit_history", visit_id, 1), "visit_id": visit_id, "sequence": 1, "to_status": "imported",
         "actor_id": manifest.actor, "request_id": manifest.batch_id, "reason_code": "legacy_occupancy"},
    )
