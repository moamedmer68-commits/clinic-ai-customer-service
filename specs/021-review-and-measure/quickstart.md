# Validation guide · 021 · Review and measure outcomes

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/021-review-and-measure'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/review_and_measure
```

## Exercise

1. Prepare a patient with one completed visit. When they submit a rating and attempt another, verify that one review enters moderation and unverified feedback never changes a public score.
2. Prepare a doctor contesting a published review. When a reviewer handles the report and an appeal follows, verify that the decision and reason are recorded and the doctor cannot delete criticism.
3. Prepare a manager requesting a tiny filtered group. When they compare a total, drill-down and export, verify that small and inferable groups remain suppressed on every surface.
4. Submit twice, report a sensitive passage, appeal through support and compare before and after publication. Reconcile a mixed refund period. Subtract adjacent totals to test inference, try alternate date slices and compare visible cells with exports.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across 30 completed, cancelled and absent visits zero ineligible or duplicated ratings publish, no protected group is reconstructable and totals match the reconciled ledger to the minor unit. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T11 | Payment fails, succeeds late after hold, arrives twice and out of order. Request partial then excessive refund. | Failed payment never confirms. Late charge reconciled or refunded, no reopened capacity, captured balance never over-refunded. |
| T14 | Run every [role and scope](../../docs/master/AUTHORIZATION_MATRIX.md) pairing against list, detail, write, nested file, background job and audit. | All applicable grants pass, every other attempt denied including missing context, stale grants, aggregate leakage and connection reuse. |
| T21 | Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports. | Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
