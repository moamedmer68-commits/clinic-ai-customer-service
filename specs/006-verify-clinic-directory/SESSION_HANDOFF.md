# Feature 006 session handoff

**2026-12-28** · Branch `feature/006-verify-clinic-directory` · Synthetic local implementation and full automated verification complete.

## Implementation status

- Completed and checked **17 of 18 tasks (94.4%)** in [tasks.md](tasks.md): `T001`–`T016` and `T018`.
- **1 task remains explicitly OPEN** for human sign-off:
  - **T017 (`SC-004`)**: Two-reviewer independent bilingual walkthrough protocol is prepared in [review.md](review.md); actual execution and sign-off by two independent human reviewers (including native Arabic review) remain pending.

## Delivered scope and key files

- **Planning & contract (`T001`–`T003`)**: [entry.md](entry.md), [tasks.md](tasks.md), frozen OpenAPI 3.1.0 contract [contracts/clinic-directory.openapi.yml](contracts/clinic-directory.openapi.yml) (16 versioned ORG/ADM/CAT paths).
- **Database migration (`migrations/versions/004_verify_clinic_directory.py` + `.sql` / `_downgrade.sql`)**: Additive revision chained off `003_workplace_grants` (single linear head `004_verify_clinic_directory`; separate from rehearsal head `004_privacy_restore`). Implements all 13 canonical entities from [data-model.md](data-model.md) (`areas`, expanded `clinics` & `branches`, `files`, `doctors`, `doctor_branches`, `verifications`, `doctor_qualifications`, `specializations`, `doctor_specializations`, `consultation_types`, `services`, immutable `pricing` with GiST exclusion, `feature_flags` X32 switch, continuity obligations, X31 quarantine ledger, idempotency receipts) with forced PostgreSQL 16 RLS on all 15 new tables and guarded downgrade.
- **Backend service & routes (`clinic_platform/directory/`, `main.py`)**:
  - `verification.py` & `routes.py`: 16 `/api/v1/*` endpoints strictly gated behind default-off `CLINIC_DIRECTORY_ENABLED`, reusing Feature 003 cookie sessions, CSRF/Origin checks, `If-Match`, `Idempotency-Key`, bilingual error envelopes, synchronous public-preview cache invalidation, access-log redaction and independent-transaction fail-closed auditing.
- **Bilingual frontend (`frontend/src/features/clinics/`, `frontend/src/App.tsx`)**:
  - `Setup.tsx`, `api.ts`, `messages.ts`, `directory.css`: Built on Feature 005 primitives, lazy-loaded behind default-off `VITE_CLINIC_DIRECTORY_ENABLED=1` (excluded from default production bundle). Covers draft clinic applications, independent admin verification dialog with safe denial recovery, public preview with `<bdi dir="ltr">` namesake ID separation and localized EGP fees, X31 quarantine preview, and X32 suspension / staff continuity table.
- **Tests, CI & evidence**:
  - Backend: `tests/verify_clinic_directory/` (4 suites + `conftest.py` + [README.md](../../tests/verify_clinic_directory/README.md)) and updated `tests/manage_workplace_grants/test_migrations.py`.
  - Frontend: Disjoint `frontend/playwright.directory.config.ts` and `frontend/directory-tests/clinic-directory.spec.ts`.
  - CI & docs: Updated `.github/workflows/ci.yml` (7 isolated PG matrix suites + 5 disjoint Playwright suites), `docs/CI_CD.md`, [evidence.md](evidence.md) and [review.md](review.md).

## Verified local results

| Suite | Result | Duration |
| --- | --- | ---: |
| Feature 006 (`tests/verify_clinic_directory`, `caredesk-003-pg`, PG 16) | **6 passed, 0 failed, 0 skipped** | 11.32 s |
| Feature 004 (`tests/manage_workplace_grants` + compat, PG 16) | **19 passed, 0 failed, 0 skipped** | 26.92 s |
| Feature 003 (`tests/secure_account_lifecycle`, `caredesk-003-pg`, PG 16) | **17 passed, 0 failed, 0 skipped** | 32.94 s |
| Feature 002 (`tests/migrate_legacy_stores`, `caredesk-002-pg`, PG 16) | **29 passed, 0 failed, 0 skipped** | 27.23 s |
| Feature 001 (`tests/tenancy`, `caredesk-001-pg`, PG 16) | **38 passed, 0 failed, 0 skipped** | 100.67 s |
| Non-PG backend baseline (`tests/`) | **202 passed, 0 failed, 0 skipped** | 30.90 s |
| Frontend `typecheck` + default-off & enabled `build` + 5-suite disjoint discovery | **Passed** (`ui=4, shell=11, perf=1, workplace=1, directory=1`) | — |
| Frontend Feature 006 Playwright (`playwright.directory.config.ts`) | **3 passed, 0 failed** (Chromium & Edge; 0 WCAG 2.2 AA violations) | 3.0 s / 3.5 s |
| Frontend regressions: Workplace (**5**) + Shell (**49**) + Legacy UI (**19** + 2 opt-in skipped) | **73 passed, 0 failed** | — |

### Classified synthetic screenshots (ignored under `frontend/test-results/clinic-directory/`)

- `frontend/test-results/clinic-directory/clinic-directory-public-pr-1c998-tines-ambiguous-X31-imports/preview-x31-ar-EG-360.png`
- `frontend/test-results/clinic-directory/clinic-directory-applicant-0ad87-afe-denial-and-confirmation/admin-review-en-EG-1280.png`
- `frontend/test-results/clinic-directory/clinic-directory-X32-isola-32429-rving-staff-continuity-list/x32-continuity-en-EG-1280.png`

## Rollback & reproduction

- See [tests/verify_clinic_directory/README.md](../../tests/verify_clinic_directory/README.md) for the exact Docker PostgreSQL 16 verification command.
- **Rollback**: Set `CLINIC_DIRECTORY_ENABLED=false` (and omit `VITE_CLINIC_DIRECTORY_ENABLED`) to immediately disable all Feature 006 routes and UI while preserving committed directory, verification, pricing and audit records. `alembic downgrade 003_workplace_grants` is guarded to run only on empty 006 state.

## Outstanding gates before merge or release

1. **T017 / SC-004 (OPEN)**: Complete the two-reviewer independent bilingual walkthrough in [review.md](review.md) and record actual signed results.
2. **Programme gates**: Risk Register decisions **D01–D05**, production malware scanning / object storage, and downstream Feature 007/008 activation remain separately governed.
3. Keep `feature/006-verify-clinic-directory` local and unmerged until review and owner merge approval.
