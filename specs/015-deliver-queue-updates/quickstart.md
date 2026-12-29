# Validation guide · 015 · Deliver queue updates

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/015-deliver-queue-updates'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/deliver_queue_updates
```

## Exercise

1. Prepare two eligible patients waiting for one released time. When both desks initiate matching, verify that only the oldest eligible entry in the approved priority receives a time-limited invitation to review.
2. Prepare a checked-in patient with a stale connection. When they reconnect after a missed update, verify that only their current number, position and freshness appear or they are asked to refresh.
3. Prepare a recipient withdrawing permission after an uncertain delivery. When the worker checks the next attempt, verify that no repeat is sent and the desk can distinguish failure from delivery.
4. Race workers, accept at expiry, revoke after send and cancel before retry. Disconnect the live feed. Require p95 freshness within 5 seconds streaming or 15 polling, visibly stale by 20. Check credential expiry still unpublishes when notification fails.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Replay 100 events with zero duplicate offers or disclosed names, stop every revoked viewer and expose every exhausted attempt to authorised staff. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T12 | Delivery fails before and after provider acceptance. Opt out before retry and cancel visit. | No false delivered state. Confirmed visit retained. Retry resolves prior status and consent, then suppresses obsolete delivery. Flag exhausted work. |
| T18 | Two desks simultaneously claim one waiting position or same offer. Reconnect with outdated stream cursor. | One transition, correct current position, no private waiting list. An offer cannot bypass booking constraints. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
