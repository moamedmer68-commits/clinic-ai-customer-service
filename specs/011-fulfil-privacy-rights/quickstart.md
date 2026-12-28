# Validation guide · 011 · Fulfil privacy rights

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/011-fulfil-privacy-rights'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/fulfil_privacy_rights
```

## Exercise

1. Prepare a verified patient requesting their records. When they download the prepared archive twice, verify that the first use returns only their permitted data and the second fails.
2. Prepare a patient disputing a contact and withdrawing reminders. When they correct the contact without accepting other purposes, verify that the correction is attributable and later sends respect withdrawal.
3. Prepare an erasure request with an active visit and a partial hold. When a reviewer processes it and later restores a backup, verify that care continues through staff, retained fields are explained and erased content stays inaccessible.
4. Race two downloads and try a third after withdrawal. Put only an invoice under hold, restore a pre-deletion copy and verify the old archive, attachment and retrieval entry are denied. Release the hold and repeat the policy check.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across two tenants and one restored backup, zero erased or foreign items reappear, no expired or second downloads work and every retained item has a recorded reason. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T15 | Reuse a reset and an invitation, try shared phone account claim and withdrawn family delegation. | Second use rejected, no implicit account merge. Verified grant only, with operations constrained by purpose. |
| T17 | Restore after approved deletion, then request export and retrieve old attachment and index entry. | Tombstones reapplied, no accessible copies, holds restricted and explained. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
