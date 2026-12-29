# Validation guide · 008 · Publish doctor inventory

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and the tenant suite's existing marked PostgreSQL 16 Docker network. The [entry record](entry.md) defines provisional local policies. The main worktree supplies the disposable runner and its password file. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/008-publish-doctor-inventory'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
& '../../.venv/Scripts/python.exe' .specify/scripts/python/check_prerequisites.py --require-spec --require-tasks --json
$checkout = (Get-Location).Path
$root = (Resolve-Path ../..).Path
New-Item -ItemType Directory -Force .pytest-tmp-003-db | Out-Null
docker run --rm --network caredesk-003-tests `
  -v "${checkout}:/workspace:ro" -v "${root}/.pytest-tmp-003-db:/workspace/.pytest-tmp-003-db:ro" `
  -w /workspace -e PYTHON_DOTENV_DISABLED=1 -e PYTHONDONTWRITEBYTECODE=1 `
  caredesk-001-test-runner pytest -q -s -p no:cacheprovider tests/publish_doctor_inventory
```

`DOCTOR_INVENTORY_ENABLED` is unset by default and depends on the 003 and 006 backend flags. The test harness enables it inside the isolated app. The frontend scheduling build is gated by `VITE_DOCTOR_INVENTORY_ENABLED=1`.

## Exercise

1. Prepare a shared doctor with weekly local hours and travel buffers. When a second practice publishes overlapping time, verify that the conflict is withheld without revealing the other practice.
2. Prepare a scheduler choosing a holiday or ambiguous clock change. When they preview exceptions before publishing, verify that a missing hour is rejected and a repeated hour requires an explicit offset.
3. Prepare a doctor closing a branch during a shift. When a patient tries to reserve while existing visits are affected, verify that new offers stop and staff receive an accountable resolution list.
4. Race intersecting schedules, then adjacent visits with and without buffers. Preview a fold and a gap. Close with held, checked-in and started visits. Reconcile affected counts, explicit resolutions and reopened future inventory.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

For two practices and 60 local dates, zero conflicting cross-location offers, every closure case has an owner and 95% of slot views complete within 350 ms. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T02 | One doctor works in A and B. Publish intersecting buffered hours, then race overlapping service variants. | Conflicting publication refused or withheld, at most one overlapping commitment even across tenants, no foreign details. Adjacent intervals without buffers allowed. |
| T08 | Doctor closes branch for emergency with existing visits, held slots and waitlist. | Stop new bookings immediately. Count affected visits, record owner, outreach and explicit cancel or move. No silent reassignment, release or duplicate refunds. |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
