# Validation guide · 006 · Verify the clinic directory

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/006-verify-clinic-directory'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/verify_clinic_directory
```

## Exercise

1. Prepare a founder with two branches and two doctors sharing a name. When an independent reviewer approves only one complete file, verify that only the verified professional and approved location can appear publicly.
2. Prepare a doctor working at two practices. When a manager edits a service, follow-up fee or photo, verify that preview shows the effective revision in the chosen practice only.
3. Prepare an expiring licence and booked patients. When the licence lapses or the clinic is suspended, verify that new bookings stop immediately and staff retain an authorised continuity list.
4. Attempt self-review, replace a branch after review, preview identical names and expire one licence while cached. Verify affected bookings enter staffed follow-up. Test X31 quarantine and X32 against a second active clinic.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across two branches, two namesakes and a shared doctor, zero pending or expired listings appear and disabling one clinic preserves every unaffected listing. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T01 | Seed two verified doctors with identical Arabic and English names. Search and select second. | Different references, practice and specialty displayed. Only selected doctor receives visit. Assistant asks when ambiguous. |
| T02 | One doctor works in A and B. Publish intersecting buffered hours, then race overlapping service variants. | Conflicting publication refused or withheld, at most one overlapping commitment even across tenants, no foreign details. Adjacent intervals without buffers allowed. |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |
| T21 | Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports. | Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
