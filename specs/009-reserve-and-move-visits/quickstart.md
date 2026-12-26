# Validation guide · 009 · Reserve, move and cancel visits

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/009-reserve-and-move-visits'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/reserve_and_move_visits
```

## Exercise

1. Prepare an authenticated patient reviewing a specific person, time and fee. When they accept once and lose the response, verify that the same confirmed reference can be retrieved without a second booking.
2. Prepare a confirmed visit and a competing claim for the new time. When a move fails partway, verify that the original remains confirmed with its original price and history.
3. Prepare an expired hold or changed cancellation terms. When the patient attempts confirmation or cancellation, verify that no stale choice takes effect and current terms are offered for fresh review.
4. Race desk and patient, then inject failure between retiring original and creating successor. Revoke a grant under lock, change price and expire at the boundary. Lose a committed response and replay the same and changed selections.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Exactly one winner in 100 concurrent claims, no lost originals in 100 failed moves, one receipt per valid retry and 95% of commands within 750 ms. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T03 | Synchronise two patient transactions at one slot, repeat with 100 contenders via API, desk and confirmed assistant. | Exactly one committed visit, history and outbox effect for winner. Others receive generic conflict. |
| T05 | Confirm immediately before, at and after expiry, and after permission withdrawal while waiting on a lock. | Recheck wall clock and authority under lock. No late or unauthorised mutation. Expired hold reusable. |
| T06 | Lose response after commit, retry same key, then change payload under same key. | Same receipt after re-authorisation, one effect, mismatched reuse 409. Unrelated actor sees nothing. |
| T07 | Compete for target during move, inject failure before successor insert 100 times. | Original still confirmed on each failure, no duplicate history, success links exactly one successor. |
| T10 | Remove provider credentials, force quota, slow response and graph failure. | Core readiness, discovery, direct booking, existing valid decisions and staffed support still operate. No invented success. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
