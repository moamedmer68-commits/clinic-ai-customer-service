"""Compare a scoped target against the independently compiled plan."""

from collections import Counter
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select

from deployment.rehearsal.ledger import row_record
from deployment.rehearsal.manifest import digest_document
from deployment.rehearsal.schema import account, crosswalk, disposition, doctor, history, patient, slot, visit


PROJECTION = {table.name: table for table in (account, patient, doctor, slot, visit, history)}


def canonical_record(record) -> dict:
    return {
        key: value.astimezone(UTC).isoformat() if isinstance(value, datetime)
        else value.isoformat() if isinstance(value, date) else str(value) if isinstance(value, UUID) else value
        for key, value in record.items()
    }


def scoped_report(connection, plan, clinic: UUID, branch: UUID, *, require_match: bool = True) -> dict:
    """Return only counts, opaque scope and a verified ledger digest."""
    batch_id = plan.manifest.batch_id
    scoped = [outcome for outcome in plan.outcomes if (outcome.row.source.clinic, outcome.row.source.branch) == (clinic, branch)]
    projected = {name: {} for name in PROJECTION}
    expected_rows = {}
    expected_links = {}
    for outcome in scoped:
        row = row_record(outcome, plan.manifest)
        expected_rows[row["id"]] = row
        for name, entry in outcome.records.items():
            projected[name][entry["id"]] = entry
            expected_links[row["id"], name] = entry["id"]
    query = select(disposition).where(disposition.c.batch_id == batch_id, disposition.c.clinic_id == clinic, disposition.c.branch_id == branch)
    actual = {row["id"]: dict(row) for row in connection.execute(query).mappings()}
    link_query = select(crosswalk).where(crosswalk.c.batch_id == batch_id, crosswalk.c.clinic_id == clinic, crosswalk.c.branch_id == branch)
    actual_links = {(row.row_id, row.target_relation): row.target_id for row in connection.execute(link_query)}
    comparison = actual == expected_rows and actual_links == expected_links
    payload = []
    totals = Counter(row["disposition"] for row in actual.values())
    days = Counter()
    for name, table in PROJECTION.items():
        selection = select(table).where(table.c.batch_id == batch_id, table.c.clinic_id == clinic, table.c.branch_id == branch)
        observed = {row["id"]: dict(row) for row in connection.execute(selection).mappings()}
        comparison &= observed == projected[name]
        totals[name] = len(observed)
        payload.append([name, [canonical_record(entry) for _, entry in sorted(observed.items())]])
        if table is slot:
            for record in observed.values():
                days[record["starts_at"].astimezone(ZoneInfo(record["zone"])).date().isoformat()] += 1
    if require_match and not comparison:
        raise ValueError("reconciliation_mismatch")
    return {
        "clinic": str(clinic), "branch": str(branch), "counts": dict(totals), "days": dict(days),
        "matched": comparison, "digest": digest_document([
            [canonical_record(row) for _, row in sorted(actual.items())], payload,
        ]),
    }
