# Feature 015 session handoff

**2026-12-29** · `feature/015-deliver-queue-updates` · base `chore/integrate-013-014` @ `848c4d1` (`db411c0`; worktree `.worktrees/015`; `main` untouched)

## Status summary

- **Tasks:** **18 of 20 complete.** `T014` remains open for automatic outbox leasing and separate event-inbox replay. The verified local slice initiates matching and delivery through authorized staff commands and uses polling snapshots with a fresh authority check. `T020` remains open for independent human acceptance, native Egyptian Arabic review, D03–D05, Feature 024, external channel approval and release. [Review](review.md)
- **Entry authorization:** Isolated local default-off development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0 with synthetic fixtures and offline simulated delivery ONLY (zero real SMS/email/web-push/WhatsApp messages).
- **Default-off boundary:** Backend mounts only when `QUEUE_UPDATES_ENABLED=true` (layered on `CLINIC_SHIFT_ENABLED=true` and `PATIENT_PORTAL_ENABLED=true`) in `main.py` with `QueueUpdatesAccessFilter` log redaction. Frontend lazy bundle (`QueueUpdates-*.js`, `QueueUpdates-*.css`) mounts only when `VITE_QUEUE_UPDATES_ENABLED=1` and is 100% excluded (`0` chunks) from default-off production builds.

## Migration Handoff (`013_deliver_queue_updates` -> Feature 016 `014_reconcile_clinic_payments`)

Feature 015 is engineered so Feature 016 (`014_reconcile_clinic_payments`) stacks cleanly on top with **zero multiple Alembic heads** and **zero edits to Feature 015 tests**:

1. **Deterministic linear head (`migrations/versions/013_deliver_queue_updates.py`)**:
   - `revision = "013_deliver_queue_updates"`
   - `down_revision = "012_ground_clinic_reception"`
   - Feature 016 simply sets `down_revision = "013_deliver_queue_updates"` when integrating on top of Feature 015.
2. **Forward-compatible migration test (`tests/deliver_queue_updates/test_migrations.py`)**:
   - Asserts `len(script.get_heads()) == 1` (NOT a hardcoded single head ID) and checks `script.get_revision("013_deliver_queue_updates").down_revision == "012_ground_clinic_reception"`, so stacking `014_reconcile_clinic_payments` requires zero changes to Feature 015 tests.
3. **Table, RLS & function namespace isolation**:
   - All 4 new tables (`waiting_lists`, `notification_preferences`, `queue_update_audit`, `queue_update_receipts`) enforce `ENABLE/FORCE ROW LEVEL SECURITY` (`queue_updates_owner` policy, zero direct runtime `SELECT` privileges).
   - All SQL functions are cleanly namespaced `queue_updates_*` (zero collision with Feature 012/013/014/016).
   - Additive `notifications` columns (`queue_purpose`, `queue_revision`) and `web_push` channel literal preserve all existing Feature 013 support rows; WhatsApp remains excluded and separately gated in Feature 022.
   - Guarded downgrade refuses execution with `RuntimeError` whenever any 015 table or `notifications.queue_purpose IS NOT NULL` row exists, and cleanly round-trips `013 -> 012 -> 013` on an empty disposable database.

## Delivered artefacts

- **Migration (`013_deliver_queue_updates`):** `migrations/versions/013_deliver_queue_updates.{py,sql}` and `migrations/versions/013_deliver_queue_updates_downgrade.sql`.
- **Backend messaging & queue updates service (`clinic_platform/messaging/`):** `__init__.py`, `service.py`, `routes.py` (`QueueUpdatesAccessFilter`), and `worker.py` (`SimulatedDelivery` offline adapter), wired default-off in `main.py`.
- **Bilingual CareDesk UI (`P07`, `P08`, `P11`, `R04`, `R07`):** `frontend/src/features/queue/{QueueUpdates.tsx,Waiting.tsx,Live.tsx,Notifications.tsx,Staff.tsx,useSnapshot.ts,api.ts,messages.ts,queue.css}`, wrapped in `.cd-shell` tokens/typography, wired lazily behind `VITE_QUEUE_UPDATES_ENABLED=1` in `frontend/src/App.tsx`, `frontend/vite.config.ts`, `VisitDetail.tsx`, `ClinicShift.tsx`, `PatientPortal.tsx`, and `SupportGovernance.tsx`.
- **Tests, CI & Spec Kit docs:** `tests/deliver_queue_updates/{__init__.py,conftest.py,test_migrations.py,test_waitlist.py,test_live_queue.py,test_delivery.py}`, `frontend/playwright.queue.config.ts` (port `5215`), `frontend/queue-tests/queue.spec.ts`, `.github/workflows/ci.yml`, `docs/CI_CD.md`, and `specs/015-deliver-queue-updates/{entry.md,tasks.md,contracts/queue-updates.openapi.yml,evidence.md,review.md,SESSION_HANDOFF.md}`.

## Verified evidence snapshot

- **PostgreSQL 16 backend:** **41 passed, 0 failed, 0 skipped** — Feature 015 (`8/8`), Feature 012–014 regressions (`33/33`), `compileall` (`COMPILE_OK`), YAML validation (`17` CI suites, `12` OpenAPI paths / `14` operations), and linear Alembic head.
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`DEFAULT_OFF_CHUNKS=0`), enabled build (`QueueUpdates-D_bCgwfY.js` 14.45 kB gzip, `QueueUpdates-Dj_xaTMM.css` 3.84 kB gzip), 14-suite pairwise-disjoint Playwright discovery, Feature 015 Playwright on Edge (`4/4`, `0` WCAG 2.2 AA `axe-core` violations, `200%` text zoom, `forced-colors`, 4 visually inspected RTL/LTR screenshots across `320px`, `768px`, and `1280px`).
- The committed implementation was rechecked with all 8 Feature 015 PostgreSQL tests and all 4 Edge tests passing. The simulator preserves unknown acknowledgment evidence and the Feature 013 retry endpoint rejects Feature 015 notices. The cursor-based stream protocol remains outside the implemented polling slice.

## Local rollback procedure

1. Unset `QUEUE_UPDATES_ENABLED` on the API process and rebuild frontend without `VITE_QUEUE_UPDATES_ENABLED=1` (all 015 routes return `404`, `QueueUpdates-*` chunks omitted, Feature 009 booking, Feature 012 check-in/queue, and Feature 013 support remain 100% operational).
2. Preserve all committed appointments, queue entries, notifications, and audit logs. Guarded downgrade `alembic downgrade 012_ground_clinic_reception` is verified on empty disposable databases and refuses execution when 015 evidence exists.
