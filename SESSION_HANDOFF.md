# CareDesk session handoff

**2026-12-30 · local synthetic verification**

## Features 023–024 · Integration handoff

`chore/integrate-023-024` is stacked on PR #10 (`chore/integrate-021-022` at `1c8aae5`). Neither feature introduces a public API, new production service, or new Alembic migration; the single linear Alembic head remains `020_connect_approved_channel`.

- **Feature 023 (`Rehearse release and recovery` / `REL-01`):** Adds `deployment/release_rehearsal.py`, `deployment/runbooks/release-recovery.md`, and `tests/rehearse_recovery/` verifying backup corruption/overwrite protection, fail-closed `decision = "hold"` on missing scope, over-budget RPO (> 5 min) / RTO (> 60 min), or unresolved high findings, JUnit payload redaction, and a live PG16 outage canary (`graph = None`) enforcing bilingual discovery/booking/cancel, cross-patient `404` non-disclosure, cross-tenant denial, and local synthetic p95 budgets (`search <= 500 ms`, `slot <= 350 ms`, `read <= 300 ms`, `write <= 750 ms`).
- **Feature 024 (`Validate a controlled pilot` / `PIL-01`):** Adds `deployment/pilot_scorecard.py`, `deployment/runbooks/pilot.md`, and `tests/validate_pilot/` enforcing independent 7-day & 50-confirmation gates, distinct conversion/lost-slot/interrupted denominators, small-group suppression (`< 5`), per-language `>= 90%` unaided completion, strict `1 -> 3 -> 10` cohort progression with `owner_signoff = "OPEN"` and `approval_to_expand = false`, incident freeze (`status = "stop"`, `freeze_new_exposure = true`), and a PG16 two-branch + shared-doctor cohort rehearsal with manual `ar-EG`/`en-EG` booking, clinic cash, offline-assistant support intake, and cross-tenant isolation.
- **Integration `023–024`:** `tests/integration_023_024/` verifies revision continuity between `deployment.release_rehearsal` and `deployment.pilot_scorecard` plus the single linear Alembic head. CI adds dedicated PG16 matrix lanes `023` and `024` (with `tests/integration_023_024` attached to `024`).

All human, governance, legal, staging load/failover, native Egyptian Arabic, SC-003, and actual clinic/owner pilot sign-off gates (`D01–D09`) remain explicitly **OPEN**.

## Features 021–022 · Integration handoff

`chore/integrate-021-022` is stacked on PR #9 at `358c2f0`. Revision `020_connect_approved_channel` follows `019_review_and_measure`, which follows `018_administer_platform`.

The outcomes API adds verified reviews and scoped monthly reports. Feature 017 keeps its existing public route with low-cohort suppression enabled for the new review capability. The calendar sandbox is limited to independently approved busy-interval previews. Its callback and receipts are separate from payment settlement and appointment booking. Disconnect fences receipt processing and removes the stored interval details. Both capabilities and both browser chunks are default-off.

D01–D09, SC-003, native Egyptian Arabic review, vendor selection and the Feature 024 controlled pilot activation remain **OPEN**. Remaining technical acceptance is tracked in each feature review.

## Features 019–020 · Integration handoff

`chore/integrate-019-020` starts at `36ff849` on the PR #8 branch and combines Features 019 and 020. Alembic revision `018_administer_platform` follows `017_meter_subscriptions`, which follows `016_delegate_patient_access`. Each feature stays default-off in the API and frontend.

The Feature 019 branch contains the sandbox terms, quotes, invoice replay, growth metering and C09 workspace. Feature 020 contains revision-bound proposals, independent MFA decisions, rollback, masked oversight projections, a publication stop and palette presets. The integrated A05 view is available with both features enabled. CI runs the dedicated Feature 019 and 020 PostgreSQL 16 suites, the continuity regression in the 020 lane, and both Playwright suites.

Local PostgreSQL 16 verification passed 33 tests across the pair and selected 016–018 and privacy regressions. A follow-up run passed all 10 focused tests after expanding the continuity check to include rescheduling and exercising 100 replays of a successful renewal. Both Edge suites passed. The default production build omitted both feature chunks and the opt-in build emitted both. Playwright discovered 19 non-empty, pairwise-disjoint suites.

The follow-up adds an explicit offline renewal batch for opted-in due terms and a purpose-bound audit export. The renewal batch reuses the invoice after interruption. Audit exports expire after five minutes, require current authority and fresh MFA on download, and are single-use. The focused PostgreSQL checks cover concurrent renewal runs and export denial after reviewer role withdrawal.

Review records cover technical acceptance still outstanding. Owner and governance decisions D01–D09, native Egyptian Arabic review, SC-003 independent walkthroughs, and controlled pilot activation under Feature 024 remain **OPEN**. Preserve committed records when withdrawing either capability.

## Integration 017 and 018

`chore/integrate-017-018` starts at `origin/main` (`97fb359`, after PR #7 merged Features `001–016`). It merges Feature `017` (`b17ce64`) and Feature `018` (`aaa60fc`, merge `eaa95d4`), deterministically pins `016_delegate_patient_access.down_revision = "015_extend_local_discovery"`, and adds the combined PostgreSQL 16 integration suite under `tests/integration_017_018/`.

- **Single linear Alembic head:** `016_delegate_patient_access → 015_extend_local_discovery → 014_reconcile_clinic_payments`. Empty disposable databases complete `016 → 015 → 014 → 016` cleanly; guarded downgrades refuse execution when committed `017` or `018` evidence exists.
- **Feature 017 (`Extend local discovery` / `CAT-02`):** Default-off behind `LOCAL_DISCOVERY_ENABLED=true` (layered on `PROVIDER_DISCOVERY_ENABLED=true`) and `VITE_LOCAL_DISCOVERY_ENABLED=1`. Adds ephemeral consent-gated Haversine nearby search (`POST /api/v1/directory/nearby`, zero coordinate persistence in DB/audit/logs), manual governorate/area fallback, non-overlapping branch insurance periods validated in `Africa/Cairo` time with explicit no-individual-coverage disclaimers (`GET /api/v1/directory/insurers`, `GET /api/v1/directory/local-doctors`), conditional `021` verified reviews (`GET /api/v1/directory/doctors/{doctor_id}/reviews`) hiding unsupported rating filters when withdrawn, and bilingual `G04 Nearby` (`/nearby`) with forced `dir="ltr"` map and pin-to-row focus sync.
- **Feature 018 (`Delegate patient access` / `PAT-03`):** Default-off behind `DELEGATED_ACCESS_ENABLED=true` (layered on `PATIENT_PORTAL_ENABLED` & `PRIVACY_RIGHTS_ENABLED`, with independently switchable `PATIENT_FAVORITES_ENABLED=true`) and `VITE_DELEGATED_ACCESS_ENABLED=1`. Adds self-only `P05` favorites (`/me/favorites`, invisible to delegates, hiding unpublished doctors, cleared on erasure without modifying historic `appointments.actor_id`) and reviewed `P04` family delegations (`/me/family`, upload-only `pending_review` grants zero rights, independent fresh-MFA reviewer, explicit acting-as and beneficiary context through Feature 009 booking, booking-only cancel denial `403`, immediate revocation with zero post-withdrawal reads/writes across 20 concurrent races, and `FR-007` isolation from beneficiary privacy exports/visits).
- **Default-off isolation preserved:** Disabling `017` or `018` switches omits their routes (`404`) and emits `0` `LocalDiscovery-*` / `Delegation-*` frontend chunks.

### Verification (`chore/integrate-017-018`)

| Check | Result |
| --- | --- |
| PostgreSQL 16 Features `017`, `018`, `integration_017_018` + `007`/`010`/`011` regressions | **49 passed, 0 failed, 0 skipped** (`017`: 7/7; `018`: 11/11; `integration_017_018`: 3/3; `007`/`010`/`011`: 28/28). |
| Migration & rollback | Single head `016_delegate_patient_access`, forced RLS & denied direct runtime reads across all `017` and `018` tables, clean `016 → 015 → 014 → 016` round-trip, and guarded downgrade refusal on non-empty evidence. |
| Compile & YAML validation | `compileall` (`main.py`, `clinic_platform`, `migrations`) passed; `.github/workflows/ci.yml` (`19` suites), `local-discovery.openapi.yml` (`6` paths), and `delegated-access.openapi.yml` (`9` paths) valid YAML. |
| Frontend TypeScript & Vite builds | Default-off build: `0` `LocalDiscovery-*` and `0` `Delegation-*` chunks. Opt-in build: both lazy bundles emitted cleanly (`0` TS errors). |
| Disjoint Playwright discovery | `DISJOINT_17_OK` across all 17 suites (`ui`..`finance`, `localDiscovery`, `delegation`). |
| Playwright on Microsoft Edge | **16 passed, 0 failed** (`local-discovery`: 3/3, `delegation`: 3/3, `discovery`: 7/7, `patient-portal`: 3/3; `0` WCAG 2.2 AA `axe-core` violations). |

### Open human & release gates

Human acceptance, independent two-reviewer walkthroughs (`SC-003`), native Egyptian Arabic review, Risk Register decisions (`D02`/`D03`/`D04`/`D09`), and the Feature `024` pilot gate remain explicitly **OPEN** in [017 review](specs/017-extend-local-discovery/review.md) and [018 review](specs/018-delegate-patient-access/review.md). At that checkpoint, Features `019`–`024` were unstarted.

---

## Integration 015 and 016

`chore/integrate-015-016` starts at `chore/integrate-013-014` (`df9c40c`). It completes Feature `015` task `T014` (`7142332` on `feature/015-deliver-queue-updates`), merges Feature `015` (`db58f5a`) and Feature `016` (`852a9d6`), deterministically pins `014_reconcile_clinic_payments.down_revision = "013_deliver_queue_updates"`, and adds the combined PostgreSQL 16 integration suite under `tests/integration_015_016/`.

- **Single linear Alembic head:** `014_reconcile_clinic_payments → 013_deliver_queue_updates → 012_ground_clinic_reception`. Empty disposable databases complete `014 → 013 → 012 → 014` cleanly; guarded downgrades refuse execution when committed `015` or `016` evidence exists.
- **Feature 015 (`T014` completed):** `QueueEventWorker` (`clinic_platform/messaging/worker.py`) leases ready/expired-lease `outbox_events` via `FOR UPDATE SKIP LOCKED` under the restricted runtime role, automatically matches released slots on `appointment.cancelled` / `expired` / `rescheduled`, suppresses obsolete queued reminders, records deduplicated outcomes in forced-RLS `inbox_events` (rejecting digest mismatches with `409`), supports staff-scoped outbox replay (`POST B/queue-outbox/{event_id}/replay`), and adds opaque scoped stream cursors (`GET B/queue/events?cursor=...` returning `snapshot`, `delta`, `snapshot_reload` on retention gap, `422` on malformed cursor, and `404` on foreign-branch cursor).
- **Feature 016 integrated alongside 015:** Sandbox hosted checkout (`SANDBOX_PAYMENTS_ENABLED=true`, >=32-char `SANDBOX_PAYMENTS_SIGNING_SECRET`), HMAC-verified callbacks, durable `billing_inbox_events` deduplication, bounded electronic refunds with independent fresh-MFA approval, and daily EGP electronic settlement run cleanly alongside Feature 015 waitlists, queue updates, and outbox processing.
- **Default-off isolation preserved:** Backend flags (`QUEUE_UPDATES_ENABLED`, `SANDBOX_PAYMENTS_ENABLED`) and frontend flags (`VITE_QUEUE_UPDATES_ENABLED`, `VITE_SANDBOX_PAYMENTS_ENABLED`) remain default-off. Disabling either flag isolates its routes (`404`) and omits its lazy chunks (`0` chunks) without affecting booking, shift, support, or the peer feature.

### Verification (`chore/integrate-015-016`)

| Check | Result |
| --- | --- |
| PostgreSQL 16 Features `012`–`016` + `integration_013_014` + `integration_015_016` | **62 passed, 0 failed, 0 skipped** (`015`: 11/11 incl. `T014`; `016`: 13/13; `integration_015_016`: 3/3; `012`–`014` + `integration_013_014`: 35/35). |
| Migration & rollback | Single head `014_reconcile_clinic_payments`, forced RLS & denied direct runtime reads across all 015 (`6` tables) and 016 (`4` tables), clean `014 → 013 → 012 → 014` round-trip, and guarded downgrade refusal on non-empty evidence. |
| Compile & YAML validation | `compileall` (`main.py`, `clinic_platform`, `migrations`) passed; `.github/workflows/ci.yml` (`17` suites) and `queue-updates.openapi.yml` (`13` paths) valid YAML. |
| Frontend TypeScript & Vite builds | Default-off build: `0` `QueueUpdates-*` and `0` `Finance-*` chunks. Opt-in build: both lazy bundles emitted cleanly (`0` TS errors). |
| Disjoint Playwright discovery | `DISJOINT_15_OK` across all 15 suites (`ui`, `shell`, `perf`, `workplace`, `directory`, `discovery`, `schedule`, `booking`, `portal`, `privacy`, `shift`, `support`, `assistant`, `queue`, `finance`). |
| Playwright on Microsoft Edge | **19 passed, 0 failed** (`queue`: 4/4, `finance`: 3/3, `shift`: 3/3, `support`: 3/3, `assistant`: 3/3, `patient-portal`: 3/3). |

### Open human & release gates

Human acceptance, independent two-reviewer walkthroughs, native Egyptian Arabic review, Risk Register decisions (`D03`/`D04`/`D05`/`D07`), staffed rehearsals, and the Feature 024 pilot gate remain explicitly **OPEN** in [015 review](specs/015-deliver-queue-updates/review.md) and [016 review](specs/016-reconcile-clinic-payments/review.md). Features `017`–`024` remain unstarted.

---

## Integration 013 and 014

`chore/integrate-013-014` starts at `chore/integrate-011-012` (`59b972c`). It fast-forwards to 013 (`2d7b782`) and merges 014 (`09d0826`) in `848c4d1`. The integration branch contains `16640f1` for the published clinic picker and direct fallback fixes and `bde6d40` for regression coverage.

- Alembic has one head at `012_ground_clinic_reception`. Revision 012 explicitly depends on `011_govern_support_cases`. A downgrade to 011 preserves support evidence. Empty databases complete `012 → 011 → 010 → 012`. The downgrade guard refuses removal of committed receptionist evidence.
- The receptionist reads the published bilingual clinic directory. It offers direct booking and support links and preserves the active conversation on language switch. With both features enabled, `/work/handoffs` belongs to support governance and `/work/assistant/handoffs` opens the assistant queue.
- Backend switches remain default-off. Set `SUPPORT_GOVERNANCE_ENABLED=true` or `AI_RECEPTIONIST_ENABLED=true` only in an authorized test environment with their existing booking or patient-portal prerequisites. The receptionist clinic picker uses the provider directory when `PROVIDER_DISCOVERY_ENABLED` and `VITE_PROVIDER_DISCOVERY_ENABLED` are enabled. The separate frontend switches are `VITE_SUPPORT_GOVERNANCE_ENABLED` and `VITE_AI_RECEPTIONIST_ENABLED`.

### Verification

| Check | Result |
| --- | --- |
| PostgreSQL 16 Features 006–014 plus integration 009/010, 011/012 and 013/014 | 95 passed, 0 failed, 0 skipped. Two existing Starlette/Pydantic warnings. |
| Migration and rollback, included in the PostgreSQL suite | Single head, forced RLS and denied direct runtime reads, clean round trip, retained support audit and guarded downgrade. |
| Frontend TypeScript and Vite | Both builds passed. The default-off build contained zero 013/014 feature chunks. Both lazy bundles appeared in the opt-in build. |
| Playwright on Edge | 18 UI regression tests and one live browser-to-PostgreSQL journey passed. |

The live journey uses a synthetic patient session and the deterministic receptionist adapter. It selects a published clinic, discovers a doctor and available time, confirms a booking through the booking authority, and records a support case. A separate staff session acknowledges the case. The API journey also verifies that Feature 013 can read the durable case.

Run the live browser journey from the repository root with `& .\tests\integration_013_014\run-browser.ps1` under PowerShell 5.1. It uses the existing disposable `caredesk-003-tests` network and `caredesk-001-test-runner:latest` image, Microsoft Edge, and the frontend's installed dependencies. The fixture creates a unique schema and restricted runtime role and removes its synthetic session on exit.

The live screenshots are saved locally under `frontend/test-results/reception-integration`.

- [Doctor and availability](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/01-doctor-availability-en.png)
- [Booking receipt](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/02-booking-receipt-en.png)
- [Support receipt in Arabic RTL](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/03-persisted-handoff-ar.png)
- [Staff acknowledgment](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/04-staff-acknowledgement-en.png)

### Rollback and acceptance

Disable the relevant backend switches and rebuild with the corresponding frontend switches disabled. Preserve committed visits, cases and audits. Use the guarded schema downgrade only on a validated empty disposable target.

The human review requirements remain open in [013 review](specs/013-govern-support-cases/review.md) and [014 review](specs/014-ground-clinic-reception/review.md). This includes independent reviewers, native Egyptian Arabic review, clinical wording sign-off, the sealed provider evaluation and staffed rehearsal.
