# Validation guide · 018 · Delegate patient access

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/018-delegate-patient-access'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/delegate_patient_access
```

## Exercise

1. Prepare a patient with two favorite doctors. When they remove a saved doctor, verify that the change affects only their own list and leaves visits untouched.
2. Prepare a verified delegate with booking rights for one person. When they select the beneficiary and review a visit, verify that the correct name and permitted actions remain visible through confirmation.
3. Prepare a grant withdrawn while review is open. When the former delegate tries to confirm or read the visit, verify that both requests fail immediately without changing the beneficiary’s appointment.
4. Use two unrelated people sharing a phone, independently remove a favorite and revoke a verified grant while confirmation waits. Repeat from another device, try an export, then show the beneficiary their unchanged visit.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across 20 revocation races no read or change succeeds after withdrawal and no favorite becomes visible to a delegate. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T15 | Reuse a reset and an invitation, try shared phone account claim and withdrawn family delegation. | Second use rejected, no implicit account merge. Verified grant only, with operations constrained by purpose. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
