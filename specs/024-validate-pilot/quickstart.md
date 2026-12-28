# Validation guide · 024 · Validate a controlled pilot

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/024-validate-pilot'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/validate_pilot
```

## Exercise

1. Prepare a named pilot owner with one staffed practice and written clearance. When the team rehearses two branches and a doctor shared with a synthetic practice, verify that manual Arabic and English booking, cash, support and rollback are demonstrated before exposure.
2. Prepare a wave with strong conversion but too few confirmed visits. When the owner reviews the next cohort, verify that expansion remains on hold until both duration and volume pass and a new decision is signed.
3. Prepare a suspected leak, duplicate visit or false receipt. When the on-call lead freezes the wave, verify that new exposure stops, staff protect existing visits and reconciliation precedes any restart.
4. Simulate six days with 60 confirmations, then seven days with 49, then a clean seven with 50. Require hold, hold and eligibility for review only. Compare available review conversion against the 70% target, publish raw conversion including lost slots separately and inject a false receipt to force stop.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Each wave has at least seven stable days and 50 distinct confirmed visits, zero isolation or overlap incidents and one explicit owner decision before expansion. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T25 | Conduct staged 1, 3 and 10 clinic cohort reviews with signed release and rollback evidence. | Per wave ≥7 stable days, ≥50 confirmed visits, no isolation or overlap incidents, explicit sign-off before next wave. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
