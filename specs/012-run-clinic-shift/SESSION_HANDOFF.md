# Feature 012 session handoff

**2026-12-29** · `feature/012-run-clinic-shift` · base `chore/integrate-009-010` @ `7fb13b0` (worktree `wt-012`; `main` untouched)

## Status summary

- **Tasks:** **18 of 19 complete** (`T001`–`T018`). **`T019` (shift supervisor status/cash policy entry sign-off, bilingual staff usability timing trial `SC-002`/`T22`, and two independent authorised human reviewer walkthroughs `SC-003` including native Egyptian Arabic review) remains explicitly OPEN** in [review.md](review.md).
- **Entry authorization:** Provisional local isolated development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0. Risk Register decisions (`D03`, `D04`, `D05`, `D07`), Feature 015 queue wait estimates/notifications, Feature 016 online payment settlement, and production rollout approvals remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `CLINIC_SHIFT_ENABLED=true` (layered on `BOOKING_AUTHORITY_ENABLED=true`) with `ClinicShiftAccessFilter` log redaction. Frontend lazy bundle (`ClinicShift-*.js`, `ClinicShift-*.css`) mounts only when `VITE_CLINIC_SHIFT_ENABLED=1` and is 100% excluded (`0` chunks) from the default-off production build.

## Parallel Migration Coordination with Feature 011 (Zero Multiple Heads)

Feature 011 (`009_fulfil_privacy_rights`) is being developed concurrently in `wt-011` off `008_manage_patient_visits`. Feature 012 (`010_run_clinic_shift`) is engineered to merge cleanly with **zero multiple Alembic heads** and **zero CHECK constraint clobbering**:

1. **Dynamic single-head linearization (`migrations/versions/010_run_clinic_shift.py`)**:
   ```python
   revision = "010_run_clinic_shift"
   down_revision = (
       "009_fulfil_privacy_rights"
       if Path(__file__).with_name("009_fulfil_privacy_rights.py").exists()
       else "008_manage_patient_visits"
   )
   ```
   - In standalone `wt-012`: single head `010_run_clinic_shift` (`008 → 010`).
   - Immediately upon merging `feature/011-fulfil-privacy-rights` + `feature/012-run-clinic-shift`: automatically linearizes `008 → 009_fulfil_privacy_rights → 010_run_clinic_shift` with a single head and zero merge revision needed!
2. **Collision-free shared CHECK constraints (`010_run_clinic_shift.sql` & `010_run_clinic_shift_downgrade.sql`)**:
   - Both upgrade and downgrade inspect `to_regclass('@schema@.privacy_requests') IS NOT NULL OR to_regclass('privacy_requests') IS NOT NULL`.
   - When `privacy_requests` is present, upgrade preserves all 008 literals + all 011 literals (`privacy_request_create`..`privacy_export_reissue`, `privacy_request_read`..`privacy_audit_read`, `privacy_request`..`erasure_tombstone`) + all 012 literals (`shift_*`, `queue_entry`, `invoice`, `payment`, `reconciliation`, `cash_expense`); downgrade restores `008 + 011` cleanly. When absent, upgrade applies `008 + 012` and downgrade restores `008`.
3. **Function & table namespace isolation**:
   - All 5 new tables (`queue_entries`, `invoices`, `payments`, `cash_expenses`, `reconciliations`) carry forced PostgreSQL 16 RLS (`shift_owner` policy, zero direct runtime grants).
   - All 23 SQL functions are `shift_`-prefixed (zero collision with 011's `privacy_`-prefixed functions).
   - Guarded downgrade refuses execution with `RuntimeError` whenever any 012 table, 012 idempotency receipt, or 012 audit log has rows.
4. **Feature 010 migration test compatibility**:
   - Updated `tests/manage_patient_visits/test_migrations.py` line 54 from hardcoded `== ["008_manage_patient_visits"]` to `len(script.get_heads()) == 1` (matching Feature 009's pattern) so stacked revisions `009`/`010` keep 010's regression suite green.

## Delivered artefacts

- **Migration (`010_run_clinic_shift`):** `migrations/versions/010_run_clinic_shift.{py,sql}` and `migrations/versions/010_run_clinic_shift_downgrade.sql`.
- **Backend service & routes:** `clinic_platform/operations/{__init__.py,service.py,routes.py}` wired default-off in `main.py` with `ClinicShiftAccessFilter`.
- **Bilingual Staff Clinic Shift Console (all 9 surfaces `D01, D06, R01, R02, R03, R04, F01, F02, F03`):** `frontend/src/features/desk/{ClinicShift.tsx,Today.tsx,WalkInBook.tsx,PatientDirectory.tsx,WaitingRoom.tsx,DoctorAgenda.tsx,VisitOperations.tsx,CashCollection.tsx,ReceiptDetail.tsx,DailyClose.tsx,StatusBadge.tsx,api.ts,messages.ts,desk.css}` reusing CareDesk `.cd-shell` tokens & `IBM Plex Sans Arabic`, wired lazily behind `VITE_CLINIC_SHIFT_ENABLED=1` in `frontend/src/App.tsx` and proxied in `frontend/vite.config.ts`.
- **Tests, CI & Spec Kit docs:** `tests/run_clinic_shift/{__init__.py,conftest.py,test_migrations.py,test_shift_arrivals.py,test_shift_attendance.py,test_shift_cash_close.py}`, `frontend/playwright.shift.config.ts`, `frontend/shift-tests/clinic-shift.spec.ts`, `.github/workflows/ci.yml`, `docs/CI_CD.md`, and `specs/012-run-clinic-shift/{entry.md,tasks.md,contracts/clinic-shift.openapi.yml,evidence.md,review.md,SESSION_HANDOFF.md}`.

## Verified evidence snapshot

- **PostgreSQL 16 backend:** **29 passed, 0 failed, 0 skipped** — Feature 012 (`9/9`), Feature 009 regression (`12/12`), Feature 010 regression (`8/8`), plus `compileall`, YAML validation, and linear Alembic head `010_run_clinic_shift`.
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `ClinicShift-*` chunks), enabled build (`ClinicShift-C6dYi9lJ.js` 25.46 kB gzip, `ClinicShift-CIPyun9R.css` 4.72 kB gzip), 10-suite disjoint Playwright discovery (`{ ui: 4, shell: 11, perf: 1, workplace: 1, directory: 1, discovery: 3, schedule: 1, booking: 1, portal: 1, shift: 1 }`), Feature 012 Playwright (`3/3` on Edge, `0` WCAG 2.2 AA `axe-core` violations, 6 visually inspected bilingual screenshots across `320px`, `768px`, and `1280px`), and Feature 010 Playwright regression (`3/3`).

## Local rollback procedure

1. Unset `CLINIC_SHIFT_ENABLED` on the API process and rebuild frontend without `VITE_CLINIC_SHIFT_ENABLED=1` (routes disabled, `ClinicShift-*` chunks omitted).
2. Preserve all committed appointments, queue entries, invoices, payments, cash expenses, reconciliations, and audit logs. Guarded downgrade `alembic downgrade 008_manage_patient_visits` is verified on empty disposable databases and refuses execution when 012 evidence exists.
