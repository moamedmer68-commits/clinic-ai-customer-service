# Validation guide · 003 · Secure account lifecycle

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/003-secure-account-lifecycle'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/secure_account_lifecycle
```

## Exercise

1. Prepare a new patient with a shared family phone. When they register and open their own profile, verify that they enter immediately without staff review or access to relatives.
2. Prepare a patient with two signed-in devices. When they reset once and try the same recovery link again, verify that the link fails and both old sessions lose access.
3. Prepare a privileged operator with only a password. When they request an elevated action, verify that a second factor is required and a patient session cannot substitute.
4. Use the same phone with two accounts, replay a reset concurrently and open the old cookie on a second replica. Compare neutral replies, verify revocation, then exercise password change, factor loss and a missing delivery provider without issuing a bypass.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

All 20 paired recovery trials produce one use at most, no account disclosure and zero successful reads on a revoked device after withdrawal. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T09 | Revoke receptionist during open desk, stream and pending export. Reuse active link on second replica. | Next request denied, no later stream events, export denied, attempts audited. Other workplace unaffected. |
| T15 | Reuse a reset and an invitation, try shared phone account claim and withdrawn family delegation. | Second use rejected, no implicit account merge. Verified grant only, with operations constrained by purpose. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
