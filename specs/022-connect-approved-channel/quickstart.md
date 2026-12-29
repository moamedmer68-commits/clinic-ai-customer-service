# Validation guide · 022 · Connect one approved channel

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/022-connect-approved-channel'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/connect_approved_channel
```

## Exercise

1. Prepare an owner choosing one independently reviewed connection. When they inspect the proposed fields and consent to a limited trial, verify that only the approved purpose and scope are connected and the clinic retains a manual path.
2. Prepare a partner resending the same event. When a second copy arrives with conflicting content, verify that the original effect remains unique and the conflict goes to review.
3. Prepare a clinic disconnecting during a queued transfer. When the former connection tries to synchronise again, verify that no further write succeeds and revocation and deletion evidence remain available.
4. Use one sandbox fixture, resend an identical and altered event, disconnect during a paused worker and attempt a cross-clinic replay. Verify revocation in the vault, deletion receipts, field allowlist and unaffected manual workflows. Apply the selected portfolio row as an additional gate.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

In a single selected sandbox, 100 replayed events cause no duplicate effect, 20 withdrawals allow zero later writes and the unrelated clinic remains available. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T24 | Sustain forecast peak, spike 2×, disable a connector and disconnect a practice. | Core latency and error gates pass at target, unrelated tenants remain functional, no further sync after disconnect. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
