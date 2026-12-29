# Validation guide · 002 · Reconcile legacy stores

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/002-migrate-legacy-stores'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/migrate_legacy_stores
```

## Exercise

1. Prepare a migration reviewer with open and occupied rows from two stores. When the same approved batch is read twice, verify that each input has one disposition and each valid future occupancy has one stable visit.
2. Prepare a shared phone, two same-name clinicians and an ambiguous local hour. When an operator previews the import, verify that unproven matches stay separate and occupied exceptions block handover.
3. Prepare a recovery lead restoring a copy made before erasure. When the new owner of writes is selected, verify that withdrawn rights stay withdrawn and only the reconciled store can accept changes.
4. Restart after the slot stage with a changed row and a repeated name. Compare both fresh restores to the signed source ledger, confirm tombstones and require an empty delivery queue. Attempt a fenced legacy write and require refusal.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Two clean rehearsals and one interrupted replay agree on every disposition, identifier and future occupied interval with zero residual ownership exceptions at cutover. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T16 | Migrate mixed duplicate names, unknown time zones, invalid contacts and orphan visits twice. Restore prior state. | Every input accounted once or quarantined, no duplicate imports. Zero unresolved active visit mismatch at cutover. |
| T17 | Restore after approved deletion, then request export and retrieve old attachment and index entry. | Tombstones reapplied, no accessible copies, holds restricted and explained. |
| T20 | Freeze writer, lose primary, replay outbox and reconcile provider events during recovery. | RPO ≤5 min, RTO ≤60 min, no double side effects and no reinstated permissions. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
