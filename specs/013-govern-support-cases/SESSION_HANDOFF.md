# Feature 013 session handoff

**2026-12-29** · `feature/013-govern-support-cases` · base `chore/integrate-011-012` @ `59b972c` (worktree `wt-013`; `main` untouched)

## Status summary

- **Tasks:** **18 of 19 complete** (`T001`–`T018`). **`T019` (shift supervisor status/routing policy entry sign-off, Risk Register decisions `D02`/`D04`/`D05`, bilingual staff usability & native Egyptian Arabic review, and two independent authorised human reviewer walkthroughs `SC-003`) remains explicitly OPEN** in [review.md](review.md).
- **Entry authorization:** Provisional local isolated development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0. Optional grounded clinic reception assistant (`014`), expanded platform dashboards (`020`), live external SMS/WhatsApp providers, and production rollout approvals remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `SUPPORT_GOVERNANCE_ENABLED=true` (layered on `BOOKING_AUTHORITY_ENABLED=true`) with `SupportGovernanceAccessFilter` log redaction. Frontend lazy bundle (`SupportGovernance-*.js`, `SupportGovernance-*.css`) mounts only when `VITE_SUPPORT_GOVERNANCE_ENABLED=1` and is 100% excluded (`0` chunks) from the default-off production build.

## Coordinated Alembic Migration Contract (`013 ↔ 014`)

Feature 014 (`012_ground_clinic_reception`) is being built in parallel in `wt-014` to stack directly on Feature 013 (`011_govern_support_cases`). All coordination guarantees are implemented and verified:

1. **Deterministic linear head (`migrations/versions/011_govern_support_cases.py`)**:
   - `revision = "011_govern_support_cases"`
   - `down_revision = "010_run_clinic_shift"`
   - `tests/govern_support_cases/test_migrations.py` asserts `len(script.get_heads()) == 1` and `"011_govern_support_cases"` in revisions with `down_revision == "010_run_clinic_shift"`, so stacking `012_ground_clinic_reception` requires **zero edits** to Feature 013 tests.
2. **Additive extensions to existing `007`/`008` tables (100% Feature 010 compatible)**:
   - `clinic_patients`: added `uq_clinic_patients_clinic_id_id` (`UNIQUE (clinic_id, id)`) for composite tenant FK on `notifications`.
   - `support_tickets`: added optional `escalated_to`, `escalated_at`, `priority` (`'urgent'|'routine'`), `delivery_status` (`'saved'|'queued'|'delivered'|'failed'|'exhausted'`), `contact_evidence`, `fallback_contact`, plus `AFTER UPDATE OF status, assigned_to` trigger `trg_support_gov_auto_revoke_grants` to revoke active `support_grants` immediately on closure or reassignment (even if closed via Feature 010 `patient_portal_close_ticket`).
   - `ticket_replies`: added `audience` (`'requester'|'internal'`), `visible_sequence` (contiguous `1, 2, 3...` for requester replies, `NULL` for internal notes), `BEFORE INSERT` trigger `trg_support_gov_ticket_replies_seq`, and updated `patient_portal_format_ticket` so Feature 010 patient views exclude internal notes and never expose sequence gaps.
3. **New forced-RLS tables & isolated function namespace**:
   - `support_grants`, `notifications`, and `support_routing_configs` all have `ENABLE ROW LEVEL SECURITY`, `FORCE ROW LEVEL SECURITY`, owner policy `support_gov_owner`, and zero direct grants to the non-owner runtime role.
   - All SQL functions use the `support_gov_` prefix (zero collision with Feature 014's `assistant_` functions).
4. **Shared CHECK constraints & guarded downgrade**:
   - Additively extended `idempotency_keys_operation_check` (all 010 literals + exact 8 `support_*` operations), `ck_audit_logs_action` (all 010 literals + exact 14 `support_*` actions), `ck_audit_logs_resource_type` (all 010 literals + `'support_grant'`, `'notification'`, `'feature_flag'`, `'operational_alert'`), and `outbox_events_kind_check` (all 007 literals + 4 `support_*` events).
   - Guarded downgrade refuses with `RuntimeError` whenever any 013 table, internal reply, 013 outbox event, 013 idempotency receipt, or 013 audit log has rows; cleanly downgrades `011 -> 010` on empty state and restores exact `010` constraints and `008` `patient_portal_format_ticket`.

## Delivered artefacts

- **Migration (`011_govern_support_cases`):** `migrations/versions/011_govern_support_cases.{py,sql}` and `migrations/versions/011_govern_support_cases_downgrade.sql`.
- **Backend service & routes:** `clinic_platform/support_governance/{__init__.py,service.py,routes.py}` wired default-off in `main.py` with `SupportGovernanceAccessFilter`.
- **Bilingual Support & Pilot Governance UI (`R05, R06, R07, S01, A01, A04, A10, A11, A12` + links to `A02, A03, A13`):** `frontend/src/features/support/{SupportGovernance.tsx,HandoffQueue.tsx,BranchActivity.tsx,InternalNotices.tsx,SupportDesk.tsx,AdminOverview.tsx,AdminControls.tsx,StatusBadge.tsx,api.ts,messages.ts,support.css}` wired lazily behind `VITE_SUPPORT_GOVERNANCE_ENABLED=1` in `frontend/src/App.tsx` and proxied in `frontend/vite.config.ts`.
- **Tests, CI & Spec Kit docs:** `tests/govern_support_cases/{__init__.py,conftest.py,test_migrations.py,test_case_intake.py,test_escalation_replies.py,test_grants_oversight.py}`, `frontend/playwright.support.config.ts`, `frontend/support-tests/support-governance.spec.ts`, `.github/workflows/ci.yml`, `docs/CI_CD.md`, and `specs/013-govern-support-cases/{entry.md,tasks.md,contracts/support-governance.openapi.yml,evidence.md,review.md,SESSION_HANDOFF.md}`.

## Verified evidence snapshot

- **PostgreSQL 16 backend:** **35 passed, 0 failed, 0 skipped** — Feature 013 (`11/11`), Feature 010 regression (`8/8`), Feature 011 regression (`7/7`), Feature 012 regression (`9/9`), plus `compileall`, YAML validation, and linear Alembic head `011_govern_support_cases`.
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `SupportGovernance-*` chunks), enabled build (`SupportGovernance-DWTQ2wTV.js` 20.65 kB gzip, `SupportGovernance-CiXgESaO.css` 4.05 kB gzip), 12-suite disjoint Playwright discovery, and Feature 013 Playwright (`3/3` on Edge, `0` WCAG 2.2 AA `axe-core` violations, 5 visually inspected bilingual screenshots across `320px`, `768px`, and `1280px`).

## Local rollback procedure

1. Unset `SUPPORT_GOVERNANCE_ENABLED` on the API process and rebuild frontend without `VITE_SUPPORT_GOVERNANCE_ENABLED=1` (routes disabled `404`, `SupportGovernance-*` chunks omitted).
2. Preserve all committed support cases, replies, grants, notifications, routing configs, feature flags, and audit logs. Guarded downgrade `alembic downgrade 010_run_clinic_shift` is verified on empty disposable databases and refuses execution when 013 evidence exists.
