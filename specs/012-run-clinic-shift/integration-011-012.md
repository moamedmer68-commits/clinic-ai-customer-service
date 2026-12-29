# Integration 011 + 012 over 001–010

**Date:** 2026-12-29 · **Branch:** `chore/integrate-011-012` (from `chore/integrate-009-010` @ `7fb13b0`, `--no-ff` merges of `feature/011-fulfil-privacy-rights` @ `141ca48` then `feature/012-run-clinic-shift` @ `31fa5b7`; `main` untouched at `a12de51`, no push, no deleted branches).

## Deterministic Alembic migration chain

- Reviewed dynamic `down_revision` handling in `migrations/versions/010_run_clinic_shift.py` and pinned `down_revision = "009_fulfil_privacy_rights"` deterministically.
- Single linear Alembic head verified: `['010_run_clinic_shift']` (`008_manage_patient_visits -> 009_fulfil_privacy_rights -> 010_run_clinic_shift`).
- Verified clean empty rollback and re-upgrade round-trip `010 -> 009 -> 008 -> 010`, forced RLS on all 011 & 012 tables, runtime direct-read denial, guarded non-empty downgrade refusal, and preservation of all 008 + 011 + 012 `idempotency_keys` and `audit_logs` CHECK constraint literals.

## Verification matrix

| Check | Environment | Result |
| --- | --- | --- |
| **New** `tests/integration_011_012` (008–012 E2E shift + cash + real invoice legal hold + erasure continuity) | PG16 `caredesk-003-pg` | 1 passed |
| `tests/integration_009_010` (007–010 E2E patient journey) | PG16 `caredesk-003-pg` | 1 passed |
| `tests/fulfil_privacy_rights` (011) + `tests/run_clinic_shift` (012) | PG16 `caredesk-003-pg` | 16 passed (`7 + 9`) |
| `tests/manage_patient_visits` (010) + `tests/reserve_and_move_visits` (009) | PG16 `caredesk-003-pg` | 20 passed (`8 + 12`) |
| `tests/publish_doctor_inventory` (008) + `tests/discover_providers` (007) + `tests/verify_clinic_directory` (006) | PG16 `caredesk-003-pg` | 31 passed (`13 + 12 + 6`) |
| `tests/manage_workplace_grants` (004 grants, excl. compat) | PG16 `caredesk-003-pg` | 16 passed |
| `tests/secure_account_lifecycle` (003) | PG16 `caredesk-003-pg` | 17 passed |
| `tests/migrate_legacy_stores` (002) | PG16 `caredesk-002-pg` | 29 passed |
| `tests/manage_workplace_grants/test_identity_compatibility.py` (004 compat) + `tests/tenancy` (001 at head `010`) | PG16 `caredesk-001-pg` | 41 passed (`3 + 38`) |
| Python `compileall` + `.github/workflows/ci.yml` YAML validation | Python 3.12 | pass |
| `npm run typecheck`, default-off build (`0` feature chunks), all-enabled build | Node / Vite | pass |
| 11-suite pairwise-disjoint Playwright discovery | Node / Playwright | pass (`ui:21, shell:11, perf:1, workplace:5, directory:3, discovery:7, schedule:3, booking:3, portal:3, privacy:3, shift:3`) |
| Playwright Edge suites (`privacy`, `shift`, `patient-portal`, `booking`) | Edge browser | `3 + 3 + 3 + 3 = 12` passed |

Total PostgreSQL 16 backend tests passed: **172 passed, 0 failed, 0 skipped**.

## Open gates (unchanged)

- All features remain default-off (`PRIVACY_RIGHTS_ENABLED`, `CLINIC_SHIFT_ENABLED`, `PATIENT_PORTAL_ENABLED`, `BOOKING_AUTHORITY_ENABLED`, and corresponding `VITE_*` flags unset by default).
- Outstanding human acceptance tasks remain explicitly OPEN (`011` `T017`/`T018`, `012` `T019`, plus earlier 009/010 human gates and programme decisions `D01`–`D07`).
