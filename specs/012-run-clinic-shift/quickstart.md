# Validation guide · 012 · Run a clinic shift

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/012-run-clinic-shift'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/run_clinic_shift
```

## Exercise

1. Prepare a receptionist handling a call and a walk-in with the same phone. When they search within the branch and record the new arrival, verify that the two people stay distinct and check-in issues one queue number.
2. Prepare a checked-in patient and an assigned doctor. When the doctor starts and finishes the visit, verify that the agenda updates and the receptionist cannot complete care or mark that patient absent.
3. Prepare a collector repeating a cash submission and a closer finding a discrepancy. When they inspect the drawer and request close, verify that one receipt exists and the difference needs a reason and independent approval.
4. Use two desks for one check-in, race a no-show, attempt completion as receptionist and retry a lost cash receipt. Compare interim and final close, then revoke one desk and repeat a patient search.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

For 10 arrivals median check-in is at most 20 seconds, duplicate collection yields one receipt and the close has zero unexplained minor units. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T03 | Synchronise two patient transactions at one slot, repeat with 100 contenders via API, desk and confirmed assistant. | Exactly one committed visit, history and outbox effect for winner. Others receive generic conflict. |
| T08 | Doctor closes branch for emergency with existing visits, held slots and waitlist. | Stop new bookings immediately. Count affected visits, record owner, outreach and explicit cancel or move. No silent reassignment, release or duplicate refunds. |
| T11 | Payment fails, succeeds late after hold, arrives twice and out of order. Request partial then excessive refund. | Failed payment never confirms. Late charge reconciled or refunded, no reopened capacity, captured balance never over-refunded. |
| T22 | Use mobile keyboard, screen reader and desktop-only shortcuts from search to cancellation and shift close. | No focus trap or clipped CTA. ≥9/10 per language book unaided within three minutes and median check-in ≤20s. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
