"""Compile one immutable preview/import plan from authenticated synthetic inputs."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace

from deployment.rehearsal.doctors import assignment_record
from deployment.rehearsal.manifest import Manifest, ManifestError, digest_document, iso_instant, token
from deployment.rehearsal.people import account_record, patient_number, patient_record
from deployment.rehearsal.schedule import local_start, occupancy, potentially_occupied, slot_record
from deployment.rehearsal.sources import LegacyRow
from deployment.rehearsal.visits import visit_records


@dataclass(frozen=True)
class Outcome:
    row: LegacyRow
    disposition: str
    reason: str | None = None
    blocks_handover: bool = False
    records: dict[str, dict] = field(default_factory=dict)

    def review_entry(self) -> list:
        return [self.row.source.id, self.row.key, self.row.digest, self.disposition, self.reason, self.blocks_handover]


@dataclass(frozen=True)
class Plan:
    manifest: Manifest
    outcomes: tuple[Outcome, ...]
    review_digest: str

    @property
    def blocked(self) -> bool:
        return any(outcome.blocks_handover for outcome in self.outcomes)


def row_identity(row: LegacyRow) -> tuple[str, str]:
    return row.source.id, row.key


def mapping_index(entries: list[dict], *keys: str) -> dict:
    result = {tuple(str(entry[key]) for key in keys): entry for entry in entries}
    if len(result) != len(entries):
        raise ManifestError()
    return result


def authorized_owner(source, number: int, owners: dict) -> bool:
    owner = owners.get((str(source.clinic), str(source.branch), str(number)))
    return owner is not None and bool(token(owner["proof"]))


def checked_accounts(manifest: Manifest, rows: tuple[LegacyRow, ...]) -> tuple[dict, dict]:
    compiled = {}
    for row in rows:
        if row.source.relation != "patient_accounts":
            continue
        try:
            compiled[row_identity(row)] = Outcome(row, "imported", records={"account_projection": account_record(row, manifest.batch_id)})
        except ValueError as error:
            compiled[row_identity(row)] = Outcome(row, "rejected", str(error))
    valid = [outcome for outcome in compiled.values() if outcome.disposition == "imported"]
    mail = Counter((entry.row.source.clinic, entry.records["account_projection"]["email_digest"]) for entry in valid)
    numbers = Counter((entry.row.source.clinic, entry.records["account_projection"]["legacy_number"]) for entry in valid)
    owner_accounts = {}
    for outcome in valid:
        account = outcome.records["account_projection"]
        clinic, branch = outcome.row.source.clinic, outcome.row.source.branch
        number = account["legacy_number"]
        if mail[clinic, account["email_digest"]] > 1 or (number is not None and numbers[clinic, number] > 1):
            compiled[row_identity(outcome.row)] = Outcome(outcome.row, "rejected", "duplicate_account")
        elif account["status"] == "approved":
            owner_accounts[clinic, branch, number] = account
    return compiled, owner_accounts


def classify_slot(row, manifest, reference_time, mapping, services, owners, accounts, offsets, fees) -> Outcome:
    source = row.source
    key = row_identity(row)
    occupied = potentially_occupied(row)
    starts_at = None
    try:
        wall, starts_at, offset = local_start(row, offsets[key]["offset_minutes"] if key in offsets else None)
        number = occupancy(row)
        if not source.period_start <= starts_at < source.period_end:
            raise ValueError("outside_source_period")
        if starts_at < reference_time:
            return Outcome(row, "archived", "attendance_unproven")
        service = services.get((str(source.clinic), str(source.branch), row.values.get("specialization")))
        if service is None:
            raise ValueError("invalid_service")
        assignment = assignment_record(mapping, source, row.values, wall.date(), manifest.batch_id)
        slot = slot_record(row, service, assignment, starts_at, offset, manifest.batch_id)
        records = {"doctor_assignment": assignment, "slot_projection": slot}
        if number is not None:
            if not authorized_owner(source, number, owners):
                raise ValueError("unproven_owner")
            patient = patient_record(source, manifest.batch_id, number, accounts.get((source.clinic, source.branch, number)))
            visit, history = visit_records(row, manifest, slot, patient, fees.get(key))
            records.update(patient_projection=patient, visit_projection=visit, visit_history=history)
        return Outcome(row, "imported", records=records)
    except ValueError as error:
        return Outcome(row, "rejected", str(error), occupied and (starts_at is None or starts_at >= reference_time))


def conflicting_slots(outcomes: dict) -> set:
    doctors = defaultdict(list)
    for key, outcome in outcomes.items():
        slot = outcome.records.get("slot_projection")
        if slot:
            doctors[slot["doctor_id"]].append((slot["busy_from"], slot["busy_until"], key))
    conflicts = set()
    for candidates in doctors.values():
        longest_until = None
        longest_key = None
        for begin, end, key in sorted(candidates):
            if longest_until is not None and begin < longest_until:
                conflicts.update((key, longest_key))
            if longest_until is None or end > longest_until:
                longest_until, longest_key = end, key
    return conflicts


def compile_plan(manifest: Manifest, rows: tuple[LegacyRow, ...], mapping: object) -> Plan:
    try:
        if not isinstance(mapping, dict) or manifest.mapping_digest != digest_document(mapping):
            raise ManifestError()
        reference_time = iso_instant(mapping["reference_time"])
        services = mapping_index(mapping["services"], "clinic", "branch", "specialty")
        owners = mapping_index(mapping["owners"], "clinic", "branch", "patient_number")
        aliases = mapping_index(mapping.get("aliases", []), "source", "key")
        offsets = mapping_index(mapping.get("offsets", []), "source", "key")
        fees = mapping_index(mapping.get("fees", []), "source", "key")
        source_rows = {row_identity(row): row for row in rows}
        if len(source_rows) != len(rows) or any(row.source not in manifest.sources for row in rows):
            raise ManifestError()
        if not (aliases.keys() | offsets.keys() | fees.keys()) <= source_rows.keys():
            raise ManifestError()
        accounts, owner_accounts = checked_accounts(manifest, rows)
        outcomes = dict(accounts)
        for key, row in source_rows.items():
            if row.source.relation in {"schedule", "appointment_slots"} and key not in aliases:
                outcomes[key] = classify_slot(row, manifest, reference_time, mapping, services, owners, owner_accounts, offsets, fees)
            elif row.source.relation == "pending_actions":
                state = row.values.get("status")
                outcomes[key] = Outcome(row, "rejected", "unverified_legacy_claim", True) if state == "processing" else Outcome(row, "intentional_exclusion", "legacy_intent_invalidated")
        for key in conflicting_slots(outcomes):
            outcome = outcomes[key]
            outcomes[key] = replace(outcome, disposition="rejected", reason="doctor_interval_overlap",
                                    blocks_handover=potentially_occupied(outcome.row), records={})
        for key, alias in aliases.items():
            row = source_rows[key]
            canonical = outcomes.get((alias["canonical_source"], str(alias["canonical_key"])))
            approved = (
                canonical is not None and canonical.disposition == "imported" and token(alias["review_ref"])
                and (row.source.clinic, row.source.branch) == (canonical.row.source.clinic, canonical.row.source.branch)
                and row.source.relation in {"schedule", "appointment_slots"} and row.values == canonical.row.values
            )
            outcomes[key] = Outcome(row, "approved_alias", "verified_alias") if approved else Outcome(
                row, "rejected", "unverified_alias", potentially_occupied(row),
            )
        if outcomes.keys() != source_rows.keys():
            raise ManifestError()
        ordered = tuple(outcomes[key] for key in sorted(outcomes))
        return Plan(manifest, ordered, digest_document([manifest.digest, [entry.review_entry() for entry in ordered]]))
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ManifestError() from error
