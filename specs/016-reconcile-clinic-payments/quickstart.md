# Validation guide · 016 · Reconcile clinic payments

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/016-reconcile-clinic-payments'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/reconcile_clinic_payments
```

## Exercise

1. Prepare a patient with an accepted quote and a valid hold. When they return from hosted deposit checkout, verify that a pending result stays pending until verified payment and booking evidence agree.
2. Prepare a capture arriving twice after expiry. When the finance team reconciles the day, verify that one charge is recorded for review and the lost time is never reclaimed.
3. Prepare a partial refund followed by a larger request. When a second authorised person reviews the balance, verify that the excess is refused and the original receipt remains traceable.
4. Replay failed, valid and late callbacks, change a duplicate amount, race partial refunds and close a drawer with cash and electronic entries. Compare provider statements, invoices, refunds, charges and receipts separately. Pause checkout on any unexplained difference.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

For 100 duplicated and reordered payment events, zero duplicate credits or over-refunds and zero unexplained minor units at daily settlement. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T11 | Payment fails, succeeds late after hold, arrives twice and out of order. Request partial then excessive refund. | Failed payment never confirms. Late charge reconciled or refunded, no reopened capacity, captured balance never over-refunded. |
| T19 | Simulate grace expiry, quota race, renewal, downgrade below active branch count and cancellation. | No loss of upcoming care, denied unlicensed growth, one renewal, no surprise charges or unattended closure. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
