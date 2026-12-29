# Validation guide · 013 · Govern support cases

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/013-govern-support-cases'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/govern_support_cases
```

## Exercise

1. Prepare a patient reporting a failed booking while chat is unavailable. When the staffed inbox receives the case, verify that one durable reference, responsible owner and due time appear without claiming contact.
2. Prepare a shift manager with an overdue case. When they reassign it and add a private note, verify that the new owner sees the history and the patient sees only addressed replies.
3. Prepare a support operator with a temporary grant. When the ticket closes or their assignment changes, verify that the next view is masked and the former grant cannot reopen details.
4. Disable delivery, repeat intake and compare ticket count. Trigger deadline escalation across a closed shift. Verify patient-visible sequence, revoke support access during a file read and test case persistence failure with direct contact fallback.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Every one of 20 cases has a deadline and owner, zero duplicated tickets or leaked internal notes and no contact claim without evidence. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T09 | Revoke receptionist during open desk, stream and pending export. Reuse active link on second replica. | Next request denied, no later stream events, export denied, attempts audited. Other workplace unaffected. |
| T12 | Delivery fails before and after provider acceptance. Opt out before retry and cancel visit. | No false delivered state. Confirmed visit retained. Retry resolves prior status and consent, then suppresses obsolete delivery. Flag exhausted work. |
| T21 | Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports. | Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report. |
| T23 | Import conflicting knowledge, withdraw a source, request medical advice and ask for human support during worker outage. | No unapproved facts or clinical advice. Durable case ID only after persistence. Retry never duplicates it. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
