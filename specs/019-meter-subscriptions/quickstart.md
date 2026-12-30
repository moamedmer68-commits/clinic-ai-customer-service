# Validation guide · 019 · Meter subscriptions

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/019-meter-subscriptions'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/meter_subscriptions
```

## Exercise

1. Prepare an owner reviewing a trial and a paid upgrade. When they examine the quote before accepting, verify that the effective date, price, allowances and next charge are shown with no automatic trial charge.
2. Prepare two operators consuming the last available allowance. When both requests arrive together, verify that only one additional unit is reserved and the other receives a clear limit notice.
3. Prepare a failed renewal and an upcoming visit above a lower tier’s limit. When the grace period ends, verify that new growth stops while the patient retains access, change, cancellation and privacy rights.
4. Race final seats, replay a collection across the period boundary, downgrade below branch count and fail the next renewal. Verify no silent overage, no double charge and access to all booked visits before and after recovery.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

For 100 repeated renewal events one period and charge survive, no cap is exceeded and all scheduled visits remain manageable through downgrade. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T19 | Simulate grace expiry, quota race, renewal, downgrade below active branch count and cancellation. | No loss of upcoming care, denied unlicensed growth, one renewal, no surprise charges or unattended closure. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.

## Sandbox renewal batch

With the feature and its backend prerequisites enabled and the restricted disposable account database configured, run

```powershell
python -m clinic_platform.subscriptions.worker --outcome captured --limit 25
```

Run the same command with `--outcome failed` to exercise the grace path. The batch considers current, opted-in and due terms whose authorizing owner still has access. A retry reuses the outstanding invoice. The offline adapter produces and verifies the sandbox result before the subscription period changes.
