# Feature 011 session handoff

**2026-12-29** · `feature/011-fulfil-privacy-rights` · base `7fb13b0` (on verified `chore/integrate-009-010`; `main` untouched pending explicit merge approval)

## Status summary

- **Tasks:** **16 of 18 complete** (`T001`–`T016`). **`T017` (bilingual `ar-EG`/`en-EG` human usability acceptance & `D02`/`D04`/`D05` governance approvals) and `T018` (`SC-003` two independent authorised human reviewers explaining Scenario 3 erasure/hold/restore without exposing foreign data) remain explicitly OPEN** in [review.md](review.md).
- **Entry authorization:** Provisional local isolated development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0. Production `D02`/`D04`/`D05` decisions, live automated retention expiry execution (`d04_production_purge_blocked = true`), and rollout approvals remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `PRIVACY_RIGHTS_ENABLED=true` in `main.py` (layered on `ACCOUNT_LIFECYCLE_ENABLED=true`). Frontend lazy bundle (`PrivacyRights-*.js`, `PrivacyRights-*.css`) mounts only when `VITE_PRIVACY_RIGHTS_ENABLED=1` and is 100% excluded (`0` chunks) from the default-off production build. Legacy `/patients/me/export` and `DELETE /patients/me` rights remain available during transition.

## Coordinated Alembic Migration Contract (Feature 011 ↔ Feature 012)

Feature 011 adheres strictly to the shared parallel migration contract so Feature 012 (`010_run_clinic_shift`) chains cleanly onto `009_fulfil_privacy_rights` with zero multiple heads and zero symbol collisions:

- **Revision files:**
  - `migrations/versions/009_fulfil_privacy_rights.py` (`revision = "009_fulfil_privacy_rights"`, `down_revision = "008_manage_patient_visits"`)
  - `migrations/versions/009_fulfil_privacy_rights.sql`
  - `migrations/versions/009_fulfil_privacy_rights_downgrade.sql`
- **Forced-RLS tables (policy `privacy_owner`, zero direct runtime `SELECT`):**
  `privacy_requests`, `legal_holds`, `retention_rules`, `privacy_tombstones`, `privacy_erasure_ledger`
- **SQL function namespace:** All 27 Feature 011 SQL functions are prefixed `privacy_` (zero collision with Feature 012 `shift_` functions).
- **Additive constraint extensions (all `008` values preserved):**
  - `ck_consents_purpose`: added `'reminders', 'clinic_updates', 'feedback'`
  - `files_purpose_check`: added `'privacy_export', 'privacy_attachment'`
  - `idempotency_keys_operation_check`: added `'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct', 'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release', 'privacy_retention_create', 'privacy_export_reissue'`
  - `ck_audit_logs_action`: added `'privacy_request_create', 'privacy_request_read', 'privacy_export_download', 'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct', 'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release', 'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay', 'privacy_audit_read'`
  - `ck_audit_logs_resource_type`: added `'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone'`
- **Guarded downgrade:** Refuses downgrade with `RuntimeError` if any 011 table, 011 optional consent, 011 privacy file, 011 idempotency receipt, or 011 audit log has rows; on empty tables cleanly downgrades `009 -> 008` and restores `008` constraints.
- **Verified integration compatibility:** Both `tests/manage_patient_visits/test_migrations.py` and `tests/fulfil_privacy_rights/test_migrations.py` assert a single linear Alembic head (`len(script.get_heads()) == 1`) plus `009_fulfil_privacy_rights` chaining off `008_manage_patient_visits`, so merging `010_run_clinic_shift` on top requires zero edits to 011's migration tests. Verified live on PG16 (`001 -> 009 -> 010 -> 009 -> 010` with single head `['010_run_clinic_shift']` and all 011 & 012 constraints preserved).

## Delivered artefacts

- **Database migration (`009_fulfil_privacy_rights`):** `migrations/versions/009_fulfil_privacy_rights.{py,sql}` and `migrations/versions/009_fulfil_privacy_rights_downgrade.sql`.
- **Backend service & routes:** `clinic_platform/privacy/{__init__.py,service.py,routes.py}` wired default-off in `main.py` with `PrivacyAccessFilter` log redaction, atomic single-use `download_consumed_at` claim (`<= 24h`), separated bilingual consents & `check_send_permitted`, attributable contact correction, designated `platform_super_admin` + fresh MFA (`<= 15m`) review decisions, active-visit care continuity, 7-path `privacy_erasure_ledger`, scoped `legal_holds` with mandatory future `review_at`, non-overlapping `retention_rules` (D04 boundary), T17 backup-restore tombstone replay, and PII-free `AUD` privacy audit trail.
- **Bilingual Privacy UI (`P12` `/me/privacy` & `A13` `/admin/privacy`):** `frontend/src/features/privacy/{PrivacyRights.tsx,PatientPrivacy.tsx,AdminPrivacy.tsx,api.ts,messages.ts,privacy.css}` wired lazily behind `VITE_PRIVACY_RIGHTS_ENABLED=1` in `frontend/src/App.tsx` and proxied in `frontend/vite.config.ts`.
- **Verification & CI:** `tests/fulfil_privacy_rights/{conftest.py,test_migrations.py,test_export_race.py,test_consents_correction.py,test_erasure_holds_restore.py}`, `frontend/playwright.privacy.config.ts` (port `5211`), `frontend/privacy-tests/privacy-rights.spec.ts`, `.github/workflows/ci.yml` (12 Python/PG suites + 10 disjoint Playwright suites), `docs/CI_CD.md`, and Spec Kit docs (`entry.md`, `tasks.md`, `contracts/privacy-rights.openapi.yml`, `evidence.md`, `review.md`).

## Verified evidence snapshot

- **Backend PostgreSQL 16 (Docker `caredesk-003-tests`):** **27 passed, 0 failed, 0 skipped** — Feature 011 (`7/7`), Feature 009 regression (`12/12`), Feature 010 regression (`8/8`), plus `compileall`, YAML validation, and linear Alembic head `009_fulfil_privacy_rights`.
- **Frontend & Real Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `PrivacyRights-*` chunks), enabled build (`PrivacyRights-eJg1bZfw.js` 17.26 kB gzip, `PrivacyRights-0aDTP1lx.css` 3.87 kB gzip), 10-suite disjoint Playwright discovery (`privacy: 1`), and Playwright Edge suite (`3/3` passed, 0 `axe-core` WCAG 2.2 AA violations, visually inspected `320px` `ar-EG` RTL P12, `1280px` `en-EG` LTR P12/A13, and `768px` `ar-EG` RTL A13 hold/erasure screenshots).

## Local rollback procedure

1. Unset `PRIVACY_RIGHTS_ENABLED` on the API process and rebuild frontend without `VITE_PRIVACY_RIGHTS_ENABLED=1` (routes return `404` and lazy `PrivacyRights-*` chunks are omitted; legacy `/patients/me/export` and `DELETE /patients/me` stay intact).
2. Preserve all committed privacy requests, legal holds, retention rules, tombstones, erasure ledger rows, idempotency receipts and audit logs; guarded `alembic downgrade 008_manage_patient_visits` is verified only on empty disposable synthetic tables.
