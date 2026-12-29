# Verification evidence · 016 · Reconcile clinic payments

**Date** 2026-12-29 · **Branch** `feature/016-reconcile-clinic-payments` · **Base** `chore/integrate-013-014` (`848c4d1`) · **Scope** Local default-off sandbox payment reconciliation (`FIN-01`)

## 1. Backend PostgreSQL 16 Verification (Non-Owner `NOBYPASSRLS` Runtime Role)

All backend tests ran inside `caredesk-001-test-runner:latest` (Python 3.12) against isolated per-test schemas on `caredesk-003-pg` (PostgreSQL 16, `caredesk-003-tests` internal Docker network):

| Suite | Command | Result |
| --- | --- | --- |
| Feature 016 (`tests/reconcile_clinic_payments`) | `python -m pytest -q -p no:cacheprovider tests/reconcile_clinic_payments` | **13 passed, 0 failed, 0 skipped** (91.09s) |
| Regressions (`009` + `012` + `013`) | `python -m pytest -q -p no:cacheprovider tests/reserve_and_move_visits tests/run_clinic_shift tests/govern_support_cases` | **32 passed, 0 failed, 0 skipped** (146.58s) |
| Bytecode compilation | `python -m compileall -q clinic_platform` | **0 errors** |
| CI workflow YAML | `yaml.safe_load('.github/workflows/ci.yml')` | **YAML_OK** (`test`, `frontend`, `bilingual-shell`, `staging`) |

### Key Verified Invariants (Feature 016 — 13 tests)

- **Migration, RLS & Default-Off (`test_migration.py` — 4 tests)**:
  - Linear single Alembic head `014_reconcile_clinic_payments` chaining dynamically onto `013_deliver_queue_updates` when present, otherwise `012_ground_clinic_reception`.
  - Forced PostgreSQL 16 RLS (`relrowsecurity = true`, `relforcerowsecurity = true`) and zero runtime direct `SELECT` access on all 4 new tables (`checkout_sessions`, `billing_inbox_events`, `billing_refunds`, `billing_audit`).
  - Clean empty round-trip `014 -> 012 -> 014`.
  - Guarded downgrade raises `RuntimeError("Preserve sandbox payment and audit evidence before downgrading")` when any 016 table contains rows.
  - Default-off mounting: `/api/v1/me/payments`, `/api/v1/callbacks/payments/sandbox`, and `/api/v1/admin/payments` return `404` when `SANDBOX_PAYMENTS_ENABLED` is unset.
- **Hosted Deposit, Signed Callbacks, 100-Event Replay & Daily Settlement (`test_journey.py` — 5 tests)**:
  - Scope-bound quote & checkout remain `pending` on browser return until verified capture and explicit Feature 009 confirmation agree; single canonical booking receipt; foreign patient gets indistinguishable `404`.
  - Allowlisted signed HMAC-SHA256 callback verification refuses wrong signature (`401`), stale timestamp >300s (`401`), non-sandbox environment (`401`), non-EGP currency (`401`), unallowlisted provider `/callbacks/payments/stripe` (`404`), and mismatched duplicate `event_key` digest/amount (`409`).
  - Failed payment attempts are preserved without confirming the appointment; late captures after hold expiry transition to `review` (`hold_expired`) without reopening slot capacity.
  - **SC-002**: 100 duplicated and reordered signed callback events (`failed` before `captured`, repeated & distinct keys) produce zero duplicate credits, zero over-refunds, and `0` unexplained minor units at daily settlement.
  - Amount-mismatch callback (`409 amount_mismatch`) surfaces non-zero `unexplained_minor`, pauses new branch checkouts (`503 unavailable`), and exposes only masked reason counts on `GET /admin/payments` (`masked: true`, non-admin `403`).
  - Daily EGP settlement separates electronic sandbox captures/credits/refunds from Feature 012 cash receipts and posted cash expenses (`cash_expenses_minor`), while Feature 012 `GET /close` sees exclusively cash receipts minus cash expenses (zero electronic pollution, zero duplicated close journal).
- **Refund Balance Lock & Independent Fresh-MFA Approval (`test_refunds.py` — 4 tests)**:
  - Trigger guard prevents Feature 012 cash refund route from refunding a sandbox electronic payment (`409`).
  - Self-approval denied (`403 self_approval_forbidden`), stale/missing MFA denied (`403 mfa_required`), receptionist approval denied (`403`), independent eligible reviewer with fresh MFA succeeds and traces the original receipt number.
  - Exact compensation lock proof: `10,000` minor units captured − `3,000` settled − `2,000` reserved = `5,000` available; competing `5,001` request refused (`409 over_refund`), `5,000` accepted, subsequent `1` minor unit refused (`409`).
  - Concurrent refund race (`ThreadPoolExecutor` with 2 actors requesting 75% each) yields exact `[201, 409]`.
  - Settling a full refund on a late-capture `review` exception clears the exception from the active review queue.

## 2. Frontend Builds, Disjoint Suite Discovery & Browser Verification

| Check | Command | Result |
| --- | --- | --- |
| TypeScript check | `npm run typecheck` | **0 errors** |
| Default-off production build | `npm run build` (no `VITE_SANDBOX_PAYMENTS_ENABLED`) | **0 `Finance-*` chunks** (`index-qjpOlcYE.js` 59.52 kB gzip, `index-BDsVT3HI.css` 5.25 kB gzip) |
| Enabled production build | `VITE_SANDBOX_PAYMENTS_ENABLED=1 npm run build` | **Built cleanly** (`Finance-Buati7fi.js` 12.66 kB gzip, `Finance-Df6GOesP.css` 3.60 kB gzip) |
| Pairwise-disjoint Playwright discovery | 14 Playwright configs (`ui`..`assistant` + `finance`) | **DISJOINT_OK** (`finance: 1`, 0 overlaps, 0 empty suites) |
| Microsoft Edge Playwright suite | `CAREDESK_SHELL_EDGE=1 npx playwright test --config=playwright.finance.config.ts --forbid-only` | **3 passed, 0 failed, 0 skipped** (`0` WCAG 2.2 AA `axe-core` violations) |

### Visually Inspected Browser Screenshots (Microsoft Edge)

All 5 screenshots under ignored `frontend/test-results/sandbox-finance/` were visually inspected:

1. `frontend/test-results/sandbox-finance/sandbox-finance-English-ho-3ea0a-apture-and-booking-evidence/01-quote-en-320.png` — `en-EG` LTR `320px`: deposit vs clinic balance, cancellation/refund terms, explicit `Africa/Cairo` hold expiry, keyboard focus indicator, zero overflow.
2. `frontend/test-results/sandbox-finance/sandbox-finance-English-ho-3ea0a-apture-and-booking-evidence/02-pending-ar-320.png` — `ar-EG` RTL `320px`: Arabic-Indic currency, clock icon + `في انتظار التحقق` badge (status never by color alone), explicit `أكّد الزيارة` action.
3. `frontend/test-results/sandbox-finance/sandbox-finance-English-ho-3ea0a-apture-and-booking-evidence/03-receipt-ar-320.png` — `ar-EG` RTL `320px`: checkmark icon + `الزيارة اتأكدت`, `<bdi>`-isolated `RCP-DEMO-016` and `APT-DEMO-016`, verified at `200%` text zoom and `forced-colors: active` (`0` `axe-core` violations).
4. `frontend/test-results/sandbox-finance/sandbox-finance-branch-set-66c5e-partial-refund-for-approval/04-settlement-en-1280.png` — `en-EG` LTR `1280px`: bottom-aligned date filter, separated **Sandbox electronic settlement** vs **Branch cash drawer & expenses** panels, late-capture `Hold expired` review queue with refundable balance, original receipt trace, and independent refund approval queue.
5. `frontend/test-results/sandbox-finance/sandbox-finance-Arabic-RTL-d6af2--alert-and-clean-separation/05-settlement-ar-768.png` — `ar-EG` RTL `768px`: full RTL mirroring, `role="alert"` unexplained-difference checkout-pause banner, distinct electronic vs cash+expenses panels, refundable/refunded/pending breakdown, zero horizontal overflow (`scrollWidth <= 768`).
