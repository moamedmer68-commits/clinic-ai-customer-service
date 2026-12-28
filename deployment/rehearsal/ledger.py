"""Record scoped source dispositions and target lineage."""

from deployment.rehearsal.manifest import digest_document
from deployment.rehearsal.people import scope_values, stable_id


def row_record(outcome, manifest) -> dict:
    row, source = outcome.row, outcome.row.source
    return {
        **scope_values(source, manifest.batch_id),
        "id": stable_id("row_disposition", source.installation, source.domain, source.relation, row.key),
        "installation": source.installation, "domain": source.domain, "source_relation": source.relation,
        "source_key_digest": digest_document(row.key), "row_digest": row.digest,
        "disposition": outcome.disposition, "reason_code": outcome.reason,
        "exception_owner": manifest.reviewer if outcome.disposition == "rejected" else None,
        "blocks_handover": outcome.blocks_handover,
    }
