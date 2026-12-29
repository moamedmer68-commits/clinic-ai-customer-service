# Verification evidence · 013 · Govern support cases

**Date:** 2026-12-29 · **Branch:** `feature/013-govern-support-cases` · **Base:** `chore/integrate-011-012` @ `59b972c` · **Scope:** Isolated default-off synthetic development (`SUPPORT_GOVERNANCE_ENABLED`, `VITE_SUPPORT_GOVERNANCE_ENABLED`) on disposable PostgreSQL 16 (`caredesk-003-pg`, restricted non-owner runtime role) and Microsoft Edge via Playwright.

## 1. PostgreSQL 16 backend & migration verification

Executed via `docker run --rm --network caredesk-003-tests -v "D:\LLM\doctor-appoitment-multiagent-main\wt-013:/work" -w /work caredesk-001-test-runner:latest python -m pytest -q -p no:cacheprovider tests/govern_support_cases tests/manage_patient_visits tests/fulfil_privacy_rights tests/run_clinic_shift`:

- **Total result:** **35 passed, 0 failed, 0 skipped** (`109.92s`).
  - `tests/govern_support_cases`: **11 passed, 0 failed, 0 skipped**
  - `tests/manage_patient_visits` (Feature 010 regression, verifying `patient_portal_get_ticket` compatibility & internal-note exclusion): **8 passed, 0 failed, 0 skipped**
  - `tests/fulfil_privacy_rights` (Feature 011 regression, verifying optional consent withdrawal & erasure integration): **7 passed, 0 failed, 0 skipped** (note: `tests/fulfil_privacy_rights/test_export_race.py` updated from double `clock_timestamp()` to `statement_timestamp()` to eliminate deterministic microsecond drift against the `<= 24 hours` check constraint).
  - `tests/run_clinic_shift` (Feature 012 regression): **9 passed, 0 failed, 0 skipped**
- **Static checks:** `python -m compileall -q main.py clinic_platform migrations/versions/011_govern_support_cases.py tests/govern_support_cases` passed (`0` errors); YAML validation (`YAML_OK`) passed for `.github/workflows/ci.yml` and `specs/013-govern-support-cases/contracts/support-governance.openapi.yml`.

### Verified scenarios & invariants

| Area | Verification evidence | Outcome |
| --- | --- | --- |
| Migration & `013 ↔ 014` contract (`test_migrations.py`) | Single linear Alembic head `011_govern_support_cases` with `down_revision == "010_run_clinic_shift"`; forced RLS (`relrowsecurity` & `relforcerowsecurity`) on `support_grants`, `notifications`, `support_routing_configs`; non-owner runtime direct `SELECT` denied on all 3 tables; guarded downgrade round-trip `011 -> 010 -> 011` succeeds on empty state and raises `RuntimeError` when 013 audit rows exist; default-off omits all 013 routes; `SupportGovernanceAccessFilter` strips ticket/grant/clinic/branch/alert/user IDs and query strings. | **PASS** |
| US1 & SC-002 (20 cases), delivery failure & `503` fallback (`test_case_intake.py`, `T23`) | AI assistant offline (`app.state.graph is None`); 20 synthetic cases persisted with unique `HD-...` references, named assigned owner (`receptionist_a`), SLA `due_at`, `contact_claimed = False`, zero duplicates on idempotent retry (`replayed = True`), `409 idempotency_mismatch` on key reuse with altered body; disabled delivery leaves case saved (`delivery_status = 'failed'`, alert `error_code = 'delivery_unavailable'`) without claiming contact; unconfigured fallback owner (Branch A2) and simulated DB write failure both return `503` with approved bilingual direct fallback contact and **zero** ticket ID. | **PASS** |
| US2 overdue escalation, reassignment & gap-free replies (`test_escalation_replies.py`) | Overdue case across closed shift escalated via `POST /api/v1/support/cases/escalate-overdue` to named shift manager (`manager_a`); stale `If-Match` rejected `412`; reassignment transfers full staff history (`sequences 1, 2, 3`) without claiming contact; private internal note (`audience = 'internal'`, `visible_sequence = NULL`) stays invisible to patient while BOTH Feature 013 (`GET /api/v1/support/cases/{id}`) and Feature 010 (`GET /api/v1/tickets/{id}`) return contiguous `1, 2` patient replies with zero gaps; patient internal-note attempt denied `403`; explicit `contact_evidence` sets `contact_claimed = True`. | **PASS** |
| US3 temporary scoped grants & immediate masking (`test_grants_oversight.py`, `T21`) | Platform support starts strictly masked (`masked = True`, `patient_display_name = "س***"`, `replies = []`, `GET /admin/audit` denied `403`); platform-only complaint rejects field grant `409 platform_ticket_metadata_only`; TTL > 30 min rejected `422`; stale MFA rejected `403 mfa_required`; self-approval rejected `403`; independent fresh-MFA grant unlocks ONLY allowlisted fields and scoped audit; manual revocation, ticket reassignment (`revoked_grants = 1`), and ticket resolution (`revoked_grants = 1`) each immediately return masked view and deny `GET /admin/audit` on the very next call; Tenant B cross-clinic lookups return indistinguishable `404`. | **PASS** |
| `T09`, `T12`, `R06`, `A01`, `A04`, `A10`, `A11` (`test_grants_oversight.py`) | Revoking `receptionist_a2` denies the very next `GET B/alerts` and `POST B/alerts/{id}/ack` (`404`); patient withdrawal of `reminders` consent via Feature 011 suppresses pending SMS retry to `skipped` (`recipient_opted_out`); 3rd failed retry marks notification `exhausted`; `R06` (`GET C/audit`) allows manager and denies receptionist (`403`); `A01` returns masked aggregate counts with zero patient names/prompts; `A11` reports `booking_authority = operational` and `ai_assistant = degraded` (`booking_impacted = False`); `A10` rejects self-approval (`403`), secret-like audience fields (`422`), and clinic override against disabled global kill switch (`409`); `A04` returns masked account summaries with zero credentials. | **PASS** |

## 2. Frontend build, Playwright Edge browser & accessibility evidence

- **TypeScript check:** `npm run typecheck` (`tsc --noEmit`) — **0 errors**.
- **Default-off build (`npm run build`):** `DEFAULT_OFF_CHUNKS=0` (`SupportGovernance-*` 100% excluded from default production bundle).
- **Enabled build (`VITE_SUPPORT_GOVERNANCE_ENABLED=1 npm run build`):** `SupportGovernance-DWTQ2wTV.js` (`77.62 kB` / `20.65 kB` gzip) and `SupportGovernance-CiXgESaO.css` (`17.88 kB` / `4.05 kB` gzip).
- **Disjoint 12-suite Playwright discovery:** `{"ui":4,"shell":11,"perf":1,"workplace":1,"directory":1,"discovery":3,"schedule":1,"booking":1,"portal":1,"privacy":1,"shift":1,"support":1}` (zero empty suites, zero overlaps).
- **Playwright on Microsoft Edge (`CAREDESK_SHELL_EDGE=1 npx playwright test --config=playwright.support.config.ts --forbid-only`):** **3 passed, 0 failed, 0 skipped (`6.6s`)**, **0 WCAG 2.2 AA `axe-core` violations** across `320px`, `768px`, `1280px`, `200%` text zoom, and `forced-colors`.

### Visually inspected synthetic screenshots

1. `D:\LLM\doctor-appoitment-multiagent-main\wt-013\frontend\test-results\support-governance\support-governance-US1-US2-ba34a-ct-separates-internal-notes\r05-ar-320.png` — `R05` Handoff queue (`ar-EG` RTL, `320x820`): zero overflow, approved fallback phone & Cairo hours visible, distinct `Saved` vs `Delivery failed` badges, no-contact-claim amber notice, locked internal note visibly separated from patient-visible reply.
2. `D:\LLM\doctor-appoitment-multiagent-main\wt-013\frontend\test-results\support-governance\support-governance-US3-en--aab89-iately-restores-masked-view\s01-granted-en-1280.png` — `S01` Support & complaints (`en-EG` LTR, `1280x900`): active temporary grant banner with expiry, scoped patient/appointment fields, revoke & close controls, separated internal vs requester notes.
3. `D:\LLM\doctor-appoitment-multiagent-main\wt-013\frontend\test-results\support-governance\support-governance-US3-en--aab89-iately-restores-masked-view\s01-masked-after-close-en-1280.png` — `S01` immediately after closing case (`en-EG` LTR, `1280x900`): grant revoked, view immediately masked (`Patient (masked): S***`, replies cleared).
4. `D:\LLM\doctor-appoitment-multiagent-main\wt-013\frontend\test-results\support-governance\support-governance-A01-A11-3b9c8-I-vs-booking-health-notices\a01-ar-768.png` — `A01` Platform overview (`ar-EG` RTL, `768x900`): masked aggregate counters, live Booking vs AI health distinction, bidi-clean links to `A02`, `A03`, `A13`, `S01`.
5. `D:\LLM\doctor-appoitment-multiagent-main\wt-013\frontend\test-results\support-governance\support-governance-A01-A11-3b9c8-I-vs-booking-health-notices\a11-ar-768.png` — `A11` Health & alerts (`ar-EG` RTL, `768x900`): distinguishes degraded AI assistant (`الحجز غير متأثر`) from operational booking authority with zero secrets.

## 3. Open human & programme gates

- `T019` remains **OPEN** in [review.md](review.md): shift supervisor status/routing policy entry sign-off, Risk Register decisions (`D02`, `D04`, `D05`), bilingual staff usability & native Egyptian Arabic review, and two independent authorised human reviewer walkthroughs (`SC-003`).
