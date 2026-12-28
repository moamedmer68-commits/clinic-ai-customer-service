# Interface contract · 002 · Reconcile legacy stores

Offline input is a signed source manifest with period, zone, digest and authoritative writer. Output is a restricted row ledger plus counts by clinic, status and day, mismatch reasons and restore digest. Reject overlapping authorities or changed hashes. No public endpoint.

Use only the authorised audience and synthetic evidence. Reject missing scope, obsolete evidence or a mismatched revision. Audit restricted decisions without private content.

## Interaction and acceptance

Offline restricted evidence only.
