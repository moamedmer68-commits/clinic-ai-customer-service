# Feature 024 · Local Synthetic Pilot Validation Evidence

- **Branch:** `feature/024-validate-pilot` (base `1c8aae5` / Pair `021–022`)
- **Harness:** `deployment/pilot_scorecard.py` + `deployment/runbooks/pilot.md`
- **Tests:** `tests/validate_pilot/test_scorecard.py` and `tests/validate_pilot/test_pilot_cohort.py`

## Verified Locally (PostgreSQL 16 Docker Harness)

- `pytest -q -p no:cacheprovider tests/validate_pilot`: **5 passed, 0 failed, 0 skipped**.
  - Verified independent duration & volume gates (`6 days / 60` -> `hold`, `7 days / 49` -> `hold`, `7 days / 50` -> `eligible_for_owner_review` with `owner_signoff = "OPEN"` and `approval_to_expand = false`).
  - Verified strict `1 -> 3 -> 10` cohort progression caps, separate raw/eligible/lost-slot/interrupted denominators, small-group suppression (`< 5`), and per-language `>= 90%` unaided completion gates.
  - Verified false/duplicate receipt and isolation/overlap incidents force `status = "stop"`, `freeze_new_exposure = true`, and `reopen_requires_reconciliation = true`, retaining `retained_revision`.
  - Verified two branches of Clinic A + shared doctor at Clinic B with AI assistance OFF: manual `ar-EG` and `en-EG` booking, clinic cash collection, named-owner support case intake, strict cross-branch/cross-clinic isolation, and existing visit continuity during simulated wave freeze.
  - Verified `python -m deployment.pilot_scorecard` CLI writes evidence, refuses overwrite, and exits non-zero on `stop`.

## Explicitly OPEN Gates

- `D01`, `D03`, `D04`, `D05`, `D07`, `D08`, `SC-003`, native Egyptian Arabic review, legal clearance, and actual clinic/owner pilot sign-off remain **OPEN**.
