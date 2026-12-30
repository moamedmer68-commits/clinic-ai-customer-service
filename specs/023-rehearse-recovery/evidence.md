# Feature 023 · Local Synthetic Rehearsal Evidence

- **Branch:** `feature/023-rehearse-recovery` (base `1c8aae5` / Pair `021–022`)
- **Harness:** `deployment/release_rehearsal.py` + `deployment/runbooks/release-recovery.md`
- **Tests:** `tests/rehearse_recovery/test_release_manifest.py` and `tests/rehearse_recovery/test_release_canary.py`

## Verified Locally (PostgreSQL 16 Docker Harness)

- `pytest -q -p no:cacheprovider tests/rehearse_recovery`: **4 passed, 0 failed, 0 skipped**.
  - Verified backup corruption & non-empty restore guard (`verify_staging_recovery`).
  - Verified fail-closed release manifest decision (`decision = "hold"` on missing scope, over-budget RPO > 5 min / RTO > 60 min, unresolved high findings, or invalid commit SHA; retains `retained_revision`).
  - Verified JUnit probe parser retains counts and drops private failure payloads.
  - Verified `T10`/`T14` outage canary (AI `graph = None`): bilingual `ar-EG`/`en-EG` discovery, slot lookup, booking, receipt read, cross-patient `404` non-disclosure, cross-tenant cancel denial, and local synthetic p95 latency budgets (`search <= 500 ms`, `slot <= 350 ms`, `read <= 300 ms`, `write <= 750 ms`).

## Explicitly OPEN Gates

- `D01–D09`, `SC-003`, native Egyptian Arabic review, full staging 5-min RPO / 60-min RTO timed failover, forecast peak / 2x surge / 8h soak load runs, full `T01–T24` signed scope rulings, and Feature `024` pilot sign-off remain **OPEN**.
