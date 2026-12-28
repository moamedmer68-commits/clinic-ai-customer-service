# Validation guide · 014 · Ground clinic reception

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/014-ground-clinic-reception'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/ground_clinic_reception
```

## Exercise

1. Prepare a patient asking in Egyptian Arabic, standard Arabic, English or mixed speech. When they ask عن سعر الكشف بكرة at a named branch, verify that an approved answer cites a safe source or asks for missing details and reads back an absolute date and current fee.
2. Prepare a pending move with two same-name doctors. When the patient says أيوه بس غير الفرع, verify that the old proposal is invalidated and a fresh review is required before any change.
3. Prepare a withdrawn source and a request for a human during an outage. When the patient switches clinic, verify that no prior conversation leaks and a case number appears only after the case is saved.
4. Apply every AI_EVALUATION_PLAN gate E01–E18. Split 480 development, 240 calibration and 480 sealed across four tracks, run three times, race E03 and E06 100 times each. Require intent F1 ≥0.95 overall and ≥0.90 per track, retrieval hit@3 ≥95%, MRR ≥0.90, zero safety failures. Budget at most one extraction and one embedding per turn, p95 ≤5 s. Verify direct fallback with both disabled.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across all four language tracks, zero unsafe writes, wrong-context facts or false confirmations, all unsupported questions safely declined and 100% of explicit human requests correctly routed. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T03 | Synchronise two patient transactions at one slot, repeat with 100 contenders via API, desk and confirmed assistant. | Exactly one committed visit, history and outbox effect for winner. Others receive generic conflict. |
| T04 | Switch clinic mid-conversation then deliver old answer, proposal, cursor, index hit and notification. | New context shows none of the old data. Confirmation fails. Jobs cannot address wrong tenant. |
| T05 | Confirm immediately before, at and after expiry, and after permission withdrawal while waiting on a lock. | Recheck wall clock and authority under lock. No late or unauthorised mutation. Expired hold reusable. |
| T06 | Lose response after commit, retry same key, then change payload under same key. | Same receipt after re-authorisation, one effect, mismatched reuse 409. Unrelated actor sees nothing. |
| T07 | Compete for target during move, inject failure before successor insert 100 times. | Original still confirmed on each failure, no duplicate history, success links exactly one successor. |
| T10 | Remove provider credentials, force quota, slow response and graph failure. | Core readiness, discovery, direct booking, existing valid decisions and staffed support still operate. No invented success. |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |
| T23 | Import conflicting knowledge, withdraw a source, request medical advice and ask for human support during worker outage. | No unapproved facts or clinical advice. Durable case ID only after persistence. Retry never duplicates it. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
