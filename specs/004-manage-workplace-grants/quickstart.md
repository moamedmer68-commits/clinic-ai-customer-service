# Validation guide · 004 · Manage workplace grants

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/004-manage-workplace-grants'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/manage_workplace_grants
```

## Exercise

1. Prepare an owner inviting a receptionist to East. When the exact verified recipient accepts twice, verify that only one East assignment exists and the invitation cannot be reused.
2. Prepare a manager restricted to East. When they try to invite another manager or add West, verify that neither change takes effect and the attempt is recorded.
3. Prepare a sole owner and an active receptionist in two clinics. When the owner tries to leave and withdraws the receptionist here, verify that ownership stays covered and only the withdrawn workplace disappears on next access.
4. Race two acceptances and revoke the inviter between issue and first use. Try peer-manager escalation, competing owner removals and a stale member page. Verify actor, reason and revision in audit after denial.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across 20 invitation races exactly one matching grant per valid invite survives, with zero orphaned clinics or successful cross-branch escalations. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T09 | Revoke receptionist during open desk, stream and pending export. Reuse active link on second replica. | Next request denied, no later stream events, export denied, attempts audited. Other workplace unaffected. |
| T14 | Run every [role and scope](../../docs/master/AUTHORIZATION_MATRIX.md) pairing against list, detail, write, nested file, background job and audit. | All applicable grants pass, every other attempt denied including missing context, stale grants, aggregate leakage and connection reuse. |
| T21 | Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports. | Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
