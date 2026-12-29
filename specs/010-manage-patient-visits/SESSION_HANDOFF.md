# Feature 010 session handoff

**2026-12-29** · `feature/010-manage-patient-visits` · stacked base `feature/009-reserve-and-move-visits` @ `1840df8` (`main` untouched at `a12de51`)

## Status summary

- **Tasks:** **16 of 17 complete** (`T001`–`T016`). **`T017` (`SC-002` bilingual human usability study & `SC-003` two independent authorised human bilingual reviewers, including native Egyptian Arabic review and Scenario 3 account-switch verification) remains OPEN** until real human execution and sign-offs are recorded in [review.md](review.md).
- **Entry authorization:** Provisional local isolated development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0. Production `D01`/`D03`/`D04`/`D05` decisions, live Feature 013 support desk staff console, Feature 015/016/018 integrations, and rollout approvals remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `PATIENT_PORTAL_ENABLED=true` (layered on `BOOKING_AUTHORITY_ENABLED=true`). Frontend lazy bundle (`PatientPortal-*.js`, `PatientPortal-*.css`) mounts only when `VITE_PATIENT_PORTAL_ENABLED=1` and is completely excluded from the default-off production build.

## Delivered artefacts

- **Database migration (`008_manage_patient_visits`):** `migrations/versions/008_manage_patient_visits.{py,sql}` and `migrations/versions/008_manage_patient_visits_downgrade.sql` (`down_revision = "007_reserve_and_move_visits"`). Adds forced-RLS `support_tickets` and append-only `ticket_replies`, extends `idempotency_keys` and `audit_logs` check constraints, and exposes 7 restricted `SECURITY DEFINER` runtime functions (`patient_portal_list_appointments` strictly joining active self `patients.user_id = actor` to exclude provisional walk-in links, plus patient-scoped `support_tickets` create/list/get/reply/close and denial auditing) with guarded non-empty downgrade refusal.
- **Backend service & routes:** `clinic_platform/patient_portal/{__init__.py,service.py,routes.py}` wired default-off in `main.py` with HMAC subject/filter-bound opaque cursors, `PatientPortalAccessFilter` log redaction, and strict patient-audience enforcement (`403` for staff, `401` unauthenticated, indistinguishable `404` for foreign records).
- **Bilingual Patient Portal UI (`B01`–`B06`, `I01`, `P01`–`P03`, `P13`):** `frontend/src/features/patient-portal/{PatientPortal.tsx,GuestSlotPicker.tsx,PatientAuth.tsx,PatientReview.tsx,PrintableReceipt.tsx,Dashboard.tsx,VisitsList.tsx,Profile.tsx,SupportHelp.tsx,api.ts,state.ts,messages.ts,portal.css}` reusing Feature 003 `/auth/*` & `/me` and Feature 009 booking authority & `VisitDetail`/`MoveVisit`/`CancelVisit`, wired lazily behind `VITE_PATIENT_PORTAL_ENABLED=1` in `frontend/src/App.tsx` and proxied in `frontend/vite.config.ts`.
- **Verification & CI:** `tests/manage_patient_visits/{conftest.py,test_migrations.py,test_patient_visits.py,test_support_tickets.py}`, `frontend/playwright.patient-portal.config.ts`, `frontend/patient-portal-tests/patient-visits.spec.ts`, `.github/workflows/ci.yml` (11 Python/PG matrix suites + 9 disjoint Playwright suites), `docs/CI_CD.md`, and Spec Kit docs (`entry.md`, `tasks.md`, `contracts/patient-visits.openapi.yml`, `evidence.md`, `review.md`).

## Verified evidence snapshot

- **Backend (11 disjoint suites):** **356 passed, 0 failed, 0 skipped** — Feature 010 (`8/8`), Features 001–009 PostgreSQL regressions (`146/146`), and non-PG baseline (`202/202`), plus `compileall`, YAML validation, and linear Alembic head `008_manage_patient_visits`.
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `PatientPortal-*` chunks), enabled build (`PatientPortal-cUjzB1vr.js` 26.51 kB gzip), 9-suite disjoint Playwright discovery (`{ ui: 4, shell: 11, perf: 1, workplace: 1, directory: 1, discovery: 3, schedule: 1, booking: 1, portal: 1 }`), Feature 010 Playwright (`3/3` on Edge and `3/3` on Chromium 1254, 0 `axe-core` WCAG 2.2 AA violations, visually inspected 320 px RTL printable receipt / 1280 px AI-offline support / 768 px Scenario 3 account-switch screenshots), and Feature 009 Booking regression (`3/3`).

## Local rollback procedure

1. Unset `PATIENT_PORTAL_ENABLED` on the API process and rebuild frontend without `VITE_PATIENT_PORTAL_ENABLED=1` (verified: routes return `404` and `PatientPortal-*` chunks are omitted).
2. Preserve all committed appointments, support tickets, replies, idempotency receipts and audit logs. Guarded `alembic downgrade 007_reserve_and_move_visits` is verified on empty disposable synthetic databases and refuses downgrade when support rows exist.

## Next step

- `main` remains untouched at `a12de51` (per repository Git workflow).
- Ready for user decision: merge `feature/009-reserve-and-move-visits` + `feature/010-manage-patient-visits` into local `main` (and clean up branches), or continue stacked to Feature 011 (`011-fulfil-privacy-rights` — COMP-01 privacy rights export/correction/erasure) / Feature 012 (`012-run-clinic-shift`).
