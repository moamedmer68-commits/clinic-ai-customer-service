# Feature 014 session handoff

**2026-12-29** · `feature/014-ground-clinic-reception` · base `chore/integrate-011-012` @ `59b972c` (worktree `wt-014`; `main` untouched)

## Status summary

- **Tasks:** **18 of 19 complete** (`T001`–`T018`). **`T019` (Risk Register `D03`/`D04`/`D05`/`D06`, qualified clinical safety sign-off on static emergency/refusal wording, 1,200-dialogue 3x sealed live-provider evaluation, native Egyptian Arabic `>= 4.3` language ratings across 4 tracks, 10-case/branch staffed handoff rehearsal, two independent human reviewer walkthroughs `SC-004`, and read-only pilot launch approval) remains explicitly OPEN** in [review.md](review.md).
- **Entry authorization:** Isolated local default-off development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0.
- **Default-off boundary:** Backend mounts only when `AI_RECEPTIONIST_ENABLED=true` (layered on `PATIENT_PORTAL_ENABLED=true`) in `main.py` with `AssistantAccessFilter` log redaction. Frontend lazy bundle (`GroundedReception-*.js`, `GroundedReception-*.css`) mounts only when `VITE_AI_RECEPTIONIST_ENABLED=1` and is 100% excluded (`0` chunks) from default-off production builds.

## Parallel Migration Coordination with Feature 013 (Zero Future Multiple Heads)

Feature 013 (`011_govern_support_cases`) is being developed concurrently in `wt-013` off `010_run_clinic_shift`. Feature 014 (`012_ground_clinic_reception`) is engineered to merge cleanly with **zero multiple Alembic heads** and **zero shared CHECK constraint clobbering**:

1. **Dynamic single-head linearization (`migrations/versions/012_ground_clinic_reception.py`)**:
   ```python
   revision = "012_ground_clinic_reception"
   down_revision = (
       "011_govern_support_cases"
       if Path(__file__).with_name("011_govern_support_cases.py").exists()
       else "010_run_clinic_shift"
   )
   ```
   - In standalone `wt-014`: single head `012_ground_clinic_reception` (`010 -> 012`).
   - Upon integrating `feature/013-govern-support-cases` + `feature/014-ground-clinic-reception`: automatically linearizes `010 -> 011_govern_support_cases -> 012_ground_clinic_reception` with a single head (and can then be deterministically pinned to `"011_govern_support_cases"` in the integration commit, matching the verified `011+012` integration pattern).
2. **Collision-free shared CHECK constraints (`012_ground_clinic_reception.sql` & `012_ground_clinic_reception_downgrade.sql`)**:
   - Both upgrade and downgrade inspect `to_regclass('@schema@.support_grants') IS NOT NULL OR to_regclass('support_grants') IS NOT NULL`.
   - When `support_grants` exists, upgrade preserves ALL 010 literals + ALL pre-agreed 013 literals:
     - `idempotency_keys.operation`: `'support_case_create'`, `'support_case_update'`, `'support_case_reply'`, `'support_case_escalate'`, `'support_grant_create'`, `'support_grant_revoke'`, `'support_alert_ack'`, `'support_flag_update'`
     - `audit_logs.action`: `'support_case_create'`, `'support_case_read'`, `'support_case_update'`, `'support_case_reply'`, `'support_case_escalate'`, `'support_grant_create'`, `'support_grant_read'`, `'support_grant_revoke'`, `'support_activity_read'`, `'support_inbox_read'`, `'support_inbox_ack'`, `'support_overview_read'`, `'support_flag_update'`, `'support_health_read'`
     - `audit_logs.resource_type`: `'support_grant'`, `'notification'`, `'feature_flag'`, `'operational_alert'`
     - PLUS all Feature 014 literals (`assistant_*`, `receptionist_config`, `knowledge_base`, `knowledge_document`, `conversation`, `pending_action`).
   - Downgrade restores `010 + 013` when `support_grants` exists, else restores `010`.
3. **Table, RLS & function namespace isolation**:
   - All 8 new tables (`receptionist_configs`, `knowledge_bases`, `knowledge_documents`, `knowledge_chunks`, `conversations`, `messages`, `pending_actions`, `ai_usage`) enforce forced PostgreSQL 16 RLS (`assistant_owner` policy, zero direct runtime `SELECT` privileges).
   - Vanilla PostgreSQL 16 compatibility: `knowledge_chunks.embedding` uses nullable `double precision[]` alongside a generated `search_tsv tsvector` GIN index (zero dependency on `pgvector`).
   - All 28 SQL functions are `assistant_`-prefixed (zero collision with Feature 013's `support_gov_` functions).
   - Guarded downgrade refuses execution with `RuntimeError` whenever any 014 table, 014 idempotency receipt, or 014 audit log contains rows.

## Delivered artefacts

- **Migration (`012_ground_clinic_reception`):** `migrations/versions/012_ground_clinic_reception.{py,sql}` and `migrations/versions/012_ground_clinic_reception_downgrade.sql`.
- **Backend LangGraph & RAG service (`clinic_platform/assistant/`):** `__init__.py`, `corpus.py` (reusing `knowledge_base.py`), `extractor.py` (reusing `utils/llms.py`, `support/appointment_parser.py`, `support/handoff.py`, `support/pending_actions.py`), `orchestrator.py` (compiled `langgraph.graph.StateGraph` deterministic supervisor adapter), `service.py` (real Feature 009 `BookingService` delegation + durable `support_tickets` handoff), and `routes.py` (`AssistantAccessFilter`), wired default-off in `main.py`.
- **Bilingual CareDesk UI (`C07`, `C08`, `P09`, `P10`, `R05`):** `frontend/src/features/assistant/{GroundedReception.tsx,PatientAssistant.tsx,ConversationHistory.tsx,ReceptionistSettings.tsx,KnowledgeManager.tsx,HandoffQueue.tsx,api.ts,messages.ts,assistant.css}`, wired lazily behind `VITE_AI_RECEPTIONIST_ENABLED=1` in `frontend/src/App.tsx` and proxied in `frontend/vite.config.ts`.
- **Tests, CI & Spec Kit docs:** `tests/ground_clinic_reception/{__init__.py,conftest.py,test_migrations.py,test_grounded_answers.py,test_pending_decisions.py,test_safety_isolation_handoff.py,test_evaluation_gates.py}`, `frontend/playwright.assistant.config.ts`, `frontend/assistant-tests/grounded-reception.spec.ts`, `.github/workflows/ci.yml`, `docs/CI_CD.md`, and `specs/014-ground-clinic-reception/{entry.md,tasks.md,contracts/grounded-reception.openapi.yml,evidence.md,review.md,SESSION_HANDOFF.md}`.

## Verified evidence snapshot

- **PostgreSQL 16 backend:** **49 passed, 0 failed, 0 skipped** — Feature 014 (`13/13`), Feature 009–012 regressions (`36/36`), `compileall`, YAML validation, and linear Alembic head `012_ground_clinic_reception`.
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `GroundedReception-*` chunks), enabled build (`GroundedReception-BWk0ogiw.js` 18.73 kB gzip, `GroundedReception-_CpUOnmn.css` 4.14 kB gzip), 12-suite disjoint Playwright discovery, Feature 014 Playwright on Edge (`3/3`, `0` WCAG 2.2 AA `axe-core` violations, 4 visually inspected bilingual screenshots across `320px`, `768px`, and `1280px`).

## Local rollback procedure

1. Unset `AI_RECEPTIONIST_ENABLED` on the API process and rebuild frontend without `VITE_AI_RECEPTIONIST_ENABLED=1` (all 014 routes return `404`, `GroundedReception-*` chunks omitted, manual discovery/booking/visits/support remain 100% operational).
2. Preserve all committed appointments, support tickets, knowledge revisions, usage aggregates, and audit logs. Guarded downgrade `alembic downgrade 010_run_clinic_shift` is verified on empty disposable databases and refuses execution when 014 evidence exists.

## Integrated follow-up

On `chore/integrate-013-014`, migration 012 has the fixed parent `011_govern_support_cases`. The local integration handoff records the verified regression totals, rollback with preservation of Feature 013 evidence, and the live Edge journey from published clinic selection through staff acknowledgment. The Feature 014 human acceptance checklist remains open. [Integration handoff](../../SESSION_HANDOFF.md)
