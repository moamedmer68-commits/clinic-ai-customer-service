# Feature 016 session handoff

**2026-12-29** · `feature/016-reconcile-clinic-payments` · base `chore/integrate-013-014` (`848c4d1`) · worktree `.worktrees/016` (`main` untouched)

## Status summary

- **Tasks:** **16 of 17 complete** (`T001`–`T016`). **`T017` (Risk Register `D03`/`D04`/`D05`/`D07` merchant/accounting/tax/refund approvals, provider sandbox agreement, native Egyptian Arabic review, staffed settlement rehearsal, Feature 024 activation gate, and two independent human reviewer walkthroughs `SC-003`) remains explicitly OPEN** in [review.md](review.md).
- **Entry authorization:** Isolated local default-off sandbox scope recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0. Zero real payment gateways, zero external HTTP calls, zero card collection.
- **Default-off boundary:** Backend mounts only when `SANDBOX_PAYMENTS_ENABLED=true` (layered on `CLINIC_SHIFT_ENABLED=true`) with a >=32-char `SANDBOX_PAYMENTS_SIGNING_SECRET` and `BillingAccessFilter` log redaction in `main.py`. Frontend lazy bundle (`Finance-*.js`, `Finance-*.css`) mounts only when `VITE_SANDBOX_PAYMENTS_ENABLED=1` and is 100% excluded (`0` chunks) from default-off production builds.

## Parallel Migration Coordination with Feature 015 (Zero Future Multiple Heads)

Feature 015 (`013_deliver_queue_updates`) is being developed concurrently off `012_ground_clinic_reception`. Feature 016 (`014_reconcile_clinic_payments`) is engineered to merge cleanly with **zero multiple Alembic heads** and **zero table/constraint collisions**:

1. **Dynamic single-head linearization (`migrations/versions/014_reconcile_clinic_payments.py`)**:
   ```python
   revision = "014_reconcile_clinic_payments"
   down_revision = (
       "013_deliver_queue_updates"
       if Path(__file__).with_name("013_deliver_queue_updates.py").exists()
       else "012_ground_clinic_reception"
   )
   ```
   - In standalone `.worktrees/016`: single linear head `014_reconcile_clinic_payments` (`012 -> 014`).
   - Upon integrating Feature 015 + Feature 016: automatically linearizes `012_ground_clinic_reception -> 013_deliver_queue_updates -> 014_reconcile_clinic_payments` with a single head. **Action on 015+016 integration:** deterministically pin `down_revision = "013_deliver_queue_updates"` in the integration commit (matching the verified 011+012 and 013+014 integration pattern).
2. **Zero shared CHECK constraint or namespace collisions (`014_reconcile_clinic_payments.sql`)**:
   - Does NOT modify shared `idempotency_keys`, `audit_logs`, or `outbox_events` CHECK constraints.
   - Uses dedicated forced-RLS tables (`checkout_sessions`, `billing_inbox_events`, `billing_refunds`, `billing_audit`) and `billing_`-prefixed SQL functions — zero overlap with Feature 015's `waiting_lists`, `notification_preferences`, or `queue_update_*` objects.
   - Adds only `fk_payments_sandbox_checkout` and `billing_require_original_refund_method` trigger on `payments` (protecting electronic captures from cash-route refunds).
   - Guarded downgrade refuses execution with `RuntimeError` whenever any 016 table contains rows; empty round-trip `014 -> 012 -> 014` is verified on PostgreSQL 16.

## Delivered artefacts

- **Migration (`014_reconcile_clinic_payments`):** `migrations/versions/014_reconcile_clinic_payments.{py,sql}`.
- **Backend sandbox billing service (`clinic_platform/billing/`):** `__init__.py`, `sandbox.py` (in-process HMAC-SHA256 adapter, zero external HTTP), `service.py` (scope-bound transactions, fail-closed audit, outside-lock refund dispatch), `routes.py` (`BillingAccessFilter` log redaction), wired default-off in `main.py`.
- **Bilingual CareDesk UI (`P14`, `P15`, sandbox checkout, `F01`/`F02`/`F03`, `A06`):** `frontend/src/features/finance/{Finance.tsx,api.ts,messages.ts,finance.css}`, lazily mounted in `frontend/src/App.tsx`, proxied in `frontend/vite.config.ts`, and linked conditionally behind `VITE_SANDBOX_PAYMENTS_ENABLED=1` from `ClinicShift.tsx`, `PatientPortal.tsx`, and `PatientReview.tsx`.
- **Tests, CI & Spec Kit docs:** `tests/reconcile_clinic_payments/{__init__.py,conftest.py,test_migration.py,test_journey.py,test_refunds.py}`, `frontend/playwright.finance.config.ts`, `frontend/finance-tests/sandbox-finance.spec.ts`, `.github/workflows/ci.yml`, `docs/CI_CD.md`, and `specs/016-reconcile-clinic-payments/{entry.md,tasks.md,evidence.md,review.md,SESSION_HANDOFF.md}`.

## Verified evidence snapshot (full details in [evidence.md](evidence.md))

- **PostgreSQL 16 backend:** **45 passed, 0 failed, 0 skipped** — Feature 016 (`13/13`), Features 009/012/013 regressions (`32/32`), `compileall`, YAML validation, and linear Alembic head `014_reconcile_clinic_payments`.
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `Finance-*` chunks), enabled build (`Finance-Buati7fi.js` 12.66 kB gzip, `Finance-Df6GOesP.css` 3.60 kB gzip), 14-suite disjoint Playwright discovery (`DISJOINT_OK`), Microsoft Edge Playwright suite (`3/3`, `0` WCAG 2.2 AA `axe-core` violations, `320px`/`768px`/`1280px`, `200%` text zoom, `forced-colors: active`, 5 visually inspected screenshots under `frontend/test-results/sandbox-finance/`).

## Local rollback procedure

1. Unset `SANDBOX_PAYMENTS_ENABLED` and `SANDBOX_PAYMENTS_SIGNING_SECRET` on the API process and rebuild the frontend without `VITE_SANDBOX_PAYMENTS_ENABLED=1` (all 016 routes return `404`, `Finance-*` chunks are omitted, and existing booking, visits, cash collection, expenses, and cash close remain 100% operational).
2. Preserve all committed checkout sessions, inbox events, refunds, payments, and audit logs. Run guarded downgrade `alembic downgrade 012_ground_clinic_reception` (or `013_deliver_queue_updates` post-integration) only on an empty disposable database.
