# Feature 008 session handoff

**2026-12-29** · `feature/008-publish-doctor-inventory` · `.worktrees/008` · base `f60827e` + governance `a3ad0ce`

## Status summary

- **Tasks:** **22 of 23 complete** (`T001`–`T022`). **`T023` (`SC-003` — two independent authorized human bilingual reviewers, including native Egyptian Arabic review and safe closure scenario walkthrough) remains OPEN** until real human sign-offs are recorded.
- **Entry authorization:** Provisional local isolated development authorized under [CareDesk Constitution 0.3.0](../../docs/master/OWNER_RATIFICATION_0.3.0.md) and documented in [entry.md](entry.md). Production D03/D05 policies, Feature 006 merge gate (`T017`/`SC-004`), live Feature 009/013 integration, and rollout approvals remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `DOCTOR_INVENTORY_ENABLED=true` (reusing Feature 003 and 006 flags). Frontend lazy bundle mounts only when `VITE_DOCTOR_INVENTORY_ENABLED=1`.

## Implementation & reconciliation notes

- **Schema & guarded downgrade (`T006`):** `migrations/versions/005_publish_doctor_inventory.{py,sql}` adds 9 forced-RLS tables (`schedule_versions`, `working_hours`, `schedule_exceptions`, `appointment_slots`, `schedule_fixture_commitments`, `schedule_closure_cases`, `schedule_previews`, `schedule_outbox`, `schedule_audit`) and 4 restricted runtime functions (`schedule_context`, `schedule_commit`, `schedule_public_slots`, `schedule_record_denial`). Guarded downgrade statements live directly in `005_publish_doctor_inventory.py::downgrade()` (refuses downgrade when scheduling tables or `schedule_*` command receipts contain rows; verified clean upgrade → downgrade → re-upgrade → guarded refusal in `tests/publish_doctor_inventory/test_migrations.py`).
  - *Integration note:* Both `feature/007-discover-providers` (`005_discover_providers`) and `feature/008-publish-doctor-inventory` (`005_publish_doctor_inventory`) currently branch off `004_verify_clinic_directory`. Linearize one to `006_*` during branch integration to preserve Alembic single-head linearity.
- **Domain, service, continuity fixture port & routes (`T007`–`T011`, `T014`, `T017`–`T018`):**
  - `clinic_platform/scheduling/rules.py`: `Africa/Cairo` civil-date expansion, 60-day horizon, overnight splits, DST gap rejection (`nonexistent_time`), DST fold explicit UTC offset requirement (`ambiguous_time` / `invalid_offset`), and priority order (`emergency > closure > extra_hours > weekly`).
  - `clinic_platform/scheduling/service.py` & `005_publish_doctor_inventory.sql`: global doctor publication lock, atomic offer withdrawal/replacement, cross-practice overlap exclusion without leaking foreign practice identity, fail-closed auditing, and SQL-backed synthetic fixture commitment/closure-case/outbox port (`schedule_fixture_commitments`, `schedule_closure_cases`, `schedule_outbox`, `schedule_impact`, `schedule_cases` — encapsulated in the PostgreSQL 16 schema and `service.py` rather than a separate `continuity.py` module, keeping live 009/013 integration pending).
  - `clinic_platform/scheduling/routes.py`: `GET/PUT B/hours`, `POST B/exceptions/preview`, `POST/GET B/exceptions`, `GET B/exceptions/{exception_id}`, `POST B/exceptions/{exception_id}/reopen`, `GET B/slots`, access-log redaction (`ScheduleAccessFilter`), and localized `ar-EG`/`en-EG` error envelopes.
- **Bilingual UI (`T012`, `T015`, `T019`):** `frontend/src/features/scheduling/{Scheduling.tsx,Calendar.tsx,WorkingHours.tsx,Closures.tsx,SlotSelection.tsx,api.ts,copy.ts,scheduling.css}` wired lazily behind `VITE_DOCTOR_INVENTORY_ENABLED=1` in `frontend/src/App.tsx` and proxied in `frontend/vite.config.ts`.
- **CI (`T022`):** Updated `.github/workflows/ci.yml` (added isolated `008` PostgreSQL 16 matrix job, excluded `tests/publish_doctor_inventory` from `baseline`, added `playwright.scheduling.config.ts` to `frontend` and 6-suite disjoint discovery) and `docs/CI_CD.md`.

## Verified test & build evidence (2026-12-29)

### Backend (PostgreSQL 16 Docker harness + local Python 3.12)
| Suite / Check | Result | Notes |
| --- | --- | --- |
| `tests/publish_doctor_inventory` (`caredesk-003-tests`) | **13 passed, 0 failed, 0 skipped** | Races, replay/idempotency, DST gap/fold, closures/reopen, RLS/downgrade guard, default-off route check |
| `tests/publish_doctor_inventory/test_performance.py -s` | **1 passed — `p95 = 4.36 ms`** | 120 slot views across 2 practices × 60 local dates (target `<= 350 ms`, 0 overlaps) |
| `tests/verify_clinic_directory` (`caredesk-003-tests`) | **6 passed, 0 failed** | Feature 006 regression |
| `tests/manage_workplace_grants` (excl. compat, `caredesk-003-tests`) | **16 passed, 0 failed** | Feature 004 grants regression |
| `tests/manage_workplace_grants/test_identity_compatibility.py` (`caredesk-001-tests`) | **3 passed, 0 failed** | Feature 004 directory compatibility regression |
| `tests/secure_account_lifecycle` (`caredesk-003-tests`) | **17 passed, 0 failed** | Feature 003 identity regression |
| `tests/tenancy` (`caredesk-001-tests`) | **38 passed, 0 failed** | Feature 001 tenancy regression |
| Non-PG baseline (`pytest --ignore=...`) | **202 passed, 0 failed** | Existing app/agent/SQLite baseline |
| `python -m compileall`, CI YAML parse, Alembic heads | **Passed** | `migrations -> ['005_publish_doctor_inventory']`; `rehearsal -> ['004_privacy_restore']` |
| **Total Backend Verified** | **295 passed, 0 failed, 0 skipped** | 0 skips |

### Frontend & Browser (Playwright + `axe-core` WCAG 2.2 AA)
| Check | Result | Notes |
| --- | --- | --- |
| `npm run typecheck` | **0 errors** | Clean TypeScript |
| Default-off `npm run build` | **Passed** | `index-DSrkraJX.js` (59.51 kB gzip); `Scheduling-*` excluded |
| Enabled `VITE_DOCTOR_INVENTORY_ENABLED=1 npm run build` | **Passed** | Lazy `Scheduling-Di3M25C9.js` (19.53 kB gzip) + `Scheduling-ZdWoOadv.css` (4.76 kB gzip) |
| 6-suite disjoint discovery | **Passed** | `{ ui: 4, shell: 11, perf: 1, workplace: 1, directory: 1, schedule: 1 }` |
| `playwright.scheduling.config.ts` (Edge) | **3 passed, 0 failed** | 0 `axe-core` WCAG 2.2 AA violations; 320px RTL, 768px 200% font/forced-colors RTL, 1280px LTR |
| `playwright.scheduling.config.ts` (Chromium 1254) | **3 passed, 0 failed** | 0 `axe-core` WCAG 2.2 AA violations |
| Feature 005 Shell regression (`npm run test:shell`, Edge) | **49 passed, 0 failed** | No regressions |
| Feature 006 Directory regression (`playwright.directory.config.ts`, Edge) | **3 passed, 0 failed** | No regressions |

- **Visually inspected synthetic screenshots (gitignored under `frontend/test-results/doctor-inventory/`):**
  - `slots-ar-EG-320.png`: RTL 320px advisory slot selection, localized Cairo time & EGP, zero horizontal overflow.
  - `closure-review-en-EG-1280.png`: LTR 1280px affected-visits closure dialog before commit.
  - `hours-ar-EG-768.png`: RTL 768px working hours + schedule exceptions at 200% font size, zero clipping/overflow.

## Local rollback procedure

1. Unset `DOCTOR_INVENTORY_ENABLED` on the API process and rebuild frontend without `VITE_DOCTOR_INVENTORY_ENABLED=1` (verified: routes absent and `Scheduling-*` omitted from bundle).
2. Preserve committed schedule, audit, receipt, and closure records. Guarded `alembic downgrade 004_verify_clinic_directory` is verified on empty disposable synthetic databases and refuses downgrade when scheduling rows exist.

## Open human review gate (`T023` / `SC-003`)

Leave `T023` unchecked until **two independent authorized human reviewers** (including a native Egyptian Arabic reviewer) complete and sign:

| Reviewer | Role / Native Language | Scenarios Reviewed (B01/D03/D04/D05 + Scenario 3 closure/reopen) | Verdict | Date |
| --- | --- | --- | --- | --- |
| _Pending Reviewer 1_ | Independent authorized reviewer | Pending | Open | — |
| _Pending Reviewer 2_ | Independent native `ar-EG` reviewer | Pending | Open | — |

- Also open before production promotion: Feature 006 `T017`/`SC-004`, Risk Register `D03`/`D05` production policies, live Feature 009/013 wiring, and release authorization.
