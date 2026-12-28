# Validation guide · 023 · Rehearse release and recovery

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/023-rehearse-recovery'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/rehearse_recovery
```

## Exercise

1. Prepare a release reviewer with a frozen candidate and a synthetic two-clinic workload. When an optional provider fails during peak traffic, verify that patients can still discover, book and recover a receipt while staff can accept help requests.
2. Prepare a recovery team facing loss of the primary store. When they restore an isolated copy and reconcile lost responses, verify that receipts and revocations agree with evidence and no delivery or charge repeats.
3. Prepare an unresolved high finding or an untested control. When an operator requests promotion, verify that the evidence records a hold and the previous compatible release stays in place.
4. Warm 10 min, sustain 45 min, spike 2× for 10 min and soak 8 h at 70% with ≥1,000 samples per class. Require p95 reads/search/slots/writes ≤300/500/350/750 ms, unexpected 5xx below 0.1% at forecast. Repeat denial and positive paths after failover. Exercise keyboard, screen readers and Arabic on constrained mobile.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Recovery loses at most five minutes of data and restores service within 60 minutes, with zero unexplained missing receipts, unresolved high or critical findings or repeated side effects. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T01 | Seed two verified doctors with identical Arabic and English names. Search and select second. | Different references, practice and specialty displayed. Only selected doctor receives visit. Assistant asks when ambiguous. |
| T02 | One doctor works in A and B. Publish intersecting buffered hours, then race overlapping service variants. | Conflicting publication refused or withheld, at most one overlapping commitment even across tenants, no foreign details. Adjacent intervals without buffers allowed. |
| T03 | Synchronise two patient transactions at one slot, repeat with 100 contenders via API, desk and confirmed assistant. | Exactly one committed visit, history and outbox effect for winner. Others receive generic conflict. |
| T04 | Switch clinic mid-conversation then deliver old answer, proposal, cursor, index hit and notification. | New context shows none of the old data. Confirmation fails. Jobs cannot address wrong tenant. |
| T05 | Confirm immediately before, at and after expiry, and after permission withdrawal while waiting on a lock. | Recheck wall clock and authority under lock. No late or unauthorised mutation. Expired hold reusable. |
| T06 | Lose response after commit, retry same key, then change payload under same key. | Same receipt after re-authorisation, one effect, mismatched reuse 409. Unrelated actor sees nothing. |
| T07 | Compete for target during move, inject failure before successor insert 100 times. | Original still confirmed on each failure, no duplicate history, success links exactly one successor. |
| T08 | Doctor closes branch for emergency with existing visits, held slots and waitlist. | Stop new bookings immediately. Count affected visits, record owner, outreach and explicit cancel or move. No silent reassignment, release or duplicate refunds. |
| T09 | Revoke receptionist during open desk, stream and pending export. Reuse active link on second replica. | Next request denied, no later stream events, export denied, attempts audited. Other workplace unaffected. |
| T10 | Remove provider credentials, force quota, slow response and graph failure. | Core readiness, discovery, direct booking, existing valid decisions and staffed support still operate. No invented success. |
| T11 | Payment fails, succeeds late after hold, arrives twice and out of order. Request partial then excessive refund. | Failed payment never confirms. Late charge reconciled or refunded, no reopened capacity, captured balance never over-refunded. |
| T12 | Delivery fails before and after provider acceptance. Opt out before retry and cancel visit. | No false delivered state. Confirmed visit retained. Retry resolves prior status and consent, then suppresses obsolete delivery. Flag exhausted work. |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |
| T14 | Run every [role and scope](../../docs/master/AUTHORIZATION_MATRIX.md) pairing against list, detail, write, nested file, background job and audit. | All applicable grants pass, every other attempt denied including missing context, stale grants, aggregate leakage and connection reuse. |
| T15 | Reuse a reset and an invitation, try shared phone account claim and withdrawn family delegation. | Second use rejected, no implicit account merge. Verified grant only, with operations constrained by purpose. |
| T16 | Migrate mixed duplicate names, unknown time zones, invalid contacts and orphan visits twice. Restore prior state. | Every input accounted once or quarantined, no duplicate imports. Zero unresolved active visit mismatch at cutover. |
| T17 | Restore after approved deletion, then request export and retrieve old attachment and index entry. | Tombstones reapplied, no accessible copies, holds restricted and explained. |
| T18 | Two desks simultaneously claim one waiting position or same offer. Reconnect with outdated stream cursor. | One transition, correct current position, no private waiting list. An offer cannot bypass booking constraints. |
| T19 | Simulate grace expiry, quota race, renewal, downgrade below active branch count and cancellation. | No loss of upcoming care, denied unlicensed growth, one renewal, no surprise charges or unattended closure. |
| T20 | Freeze writer, lose primary, replay outbox and reconcile provider events during recovery. | RPO ≤5 min, RTO ≤60 min, no double side effects and no reinstated permissions. |
| T21 | Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports. | Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report. |
| T22 | Use mobile keyboard, screen reader and desktop-only shortcuts from search to cancellation and shift close. | No focus trap or clipped CTA. ≥9/10 per language book unaided within three minutes and median check-in ≤20s. |
| T23 | Import conflicting knowledge, withdraw a source, request medical advice and ask for human support during worker outage. | No unapproved facts or clinical advice. Durable case ID only after persistence. Retry never duplicates it. |
| T24 | Sustain forecast peak, spike 2×, disable a connector and disconnect a practice. | Core latency and error gates pass at target, unrelated tenants remain functional, no further sync after disconnect. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
