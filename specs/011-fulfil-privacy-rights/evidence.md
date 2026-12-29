# Verification evidence · 011 · Fulfil privacy rights

**Branch** `feature/011-fulfil-privacy-rights` · **Executed** 2026-12-29 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Base revision | `7fb13b0` (on verified `chore/integrate-009-010`; `main` remains untouched pending explicit merge approval) |
| Primary Alembic head | `009_fulfil_privacy_rights` (`down_revision = "008_manage_patient_visits"`; single linear head, ready for Feature 012 `010_run_clinic_shift` to chain cleanly) |
| OpenAPI contract | `3.1.0`, valid YAML, 14 versioned ME/ADM/AUD privacy paths ([privacy-rights.openapi.yml](contracts/privacy-rights.openapi.yml)) |
| CI workflow | Valid YAML, 12 isolated Python/PG matrix suites (`baseline`, `001`..`011`) + 10 pairwise-disjoint Playwright suites |
| Backend runtime | Python 3.12 (`caredesk-001-test-runner`), pytest, FastAPI, Pydantic, SQLAlchemy 2, psycopg 3, Alembic |
| Disposable PostgreSQL 16 target | `caredesk-003-pg` on internal Docker network `caredesk-003-tests` (zero published ports) |
| Frontend runtime | Node.js, TypeScript, Vite 6.4.6, React 18, Playwright (Microsoft Edge), `axe-core` WCAG 2.2 AA |
| Isolation controls | Per-test isolated schemas and non-owner `runtime_<hex32>` roles (`NOBYPASSRLS`), forced PostgreSQL 16 RLS with policy `privacy_owner` on all 5 new tables (`privacy_requests`, `legal_holds`, `retention_rules`, `privacy_tombstones`, `privacy_erasure_ledger`), zero direct runtime `SELECT`, default-off flags `PRIVACY_RIGHTS_ENABLED` and `VITE_PRIVACY_RIGHTS_ENABLED` |

## Backend automated test suite results (Docker PostgreSQL 16)

Command executed from `D:\LLM\doctor-appoitment-multiagent-main\wt-011`:
```powershell
docker run --rm --network caredesk-003-tests -v "D:\LLM\doctor-appoitment-multiagent-main\wt-011:/work" -w /work caredesk-001-test-runner:latest python -m pytest -q -p no:cacheprovider tests/fulfil_privacy_rights tests/reserve_and_move_visits tests/manage_patient_visits
```

| Suite | Environment / profile | Passed | Failed | Skipped | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `tests/fulfil_privacy_rights` (Feature 011) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 7 | 0 | 0 | Migrations/RLS/downgrade/log-redaction/default-off (`3`), US1 concurrent export race & reissue (`1`), US2 bilingual consents & attributable correction (`1`), US3 erasure + active visit + invoice hold + T17 backup restore replay + hold release + retention overlap (`1`), T15 cross-tenant negative authority & PII-free audit (`1`) |
| `tests/reserve_and_move_visits` (Feature 009 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 12 | 0 | 0 | 100% pass |
| `tests/manage_patient_visits` (Feature 010 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 8 | 0 | 0 | 100% pass (single-head check updated for `009_fulfil_privacy_rights`) |
| **Combined PG16 verification run** | | **27** | **0** | **0** | **58.95 s** |

- `compileall` (`clinic_platform`, `migrations`, `main.py`), YAML validation (`.github/workflows/ci.yml`, `specs/011-fulfil-privacy-rights/contracts/privacy-rights.openapi.yml`) & Alembic heads check (`['009_fulfil_privacy_rights']`): **Exit 0**
- Spec discovery (`.specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks`): **Exit 0**

## Frontend build and real browser Playwright verification results

| Check | Scope / configuration | Result | Notes |
| --- | --- | --- | --- |
| `npm run typecheck` | `tsc --noEmit` | **Pass (0 errors)** | Clean TypeScript strict check |
| `npm run build` (default-off) | `VITE_PRIVACY_RIGHTS_ENABLED` unset | **Pass (1.73 s)** | **`0` `PrivacyRights-*` chunks** (`index-qjpOlcYE.js` 59.52 kB gzip) |
| `npm run build` (enabled) | `VITE_PRIVACY_RIGHTS_ENABLED=1` | **Pass (1.68 s)** | Lazy `PrivacyRights-eJg1bZfw.js` (17.26 kB gzip) & `PrivacyRights-0aDTP1lx.css` (3.87 kB gzip) |
| 10-suite disjoint Playwright discovery | Exact CI script | **Pass** | `{"ui":4,"shell":11,"perf":1,"workplace":1,"directory":1,"discovery":3,"schedule":1,"booking":1,"portal":1,"privacy":1}` |
| `playwright.privacy.config.ts` (Edge) | `frontend/privacy-tests/privacy-rights.spec.ts` (port `5211`) | **3 passed, 0 failed (4.9 s)** | 0 WCAG 2.2 AA `axe-core` violations; `320px` overflow `<= 1px`; `200%` text scaling & `forced-colors` overflow `<= 2px` |

### Visually inspected synthetic screenshots (gitignored under `frontend/test-results/privacy/`)

| Scenario | Locale & viewport | Ignored local absolute path | Visual inspection result |
| --- | --- | --- | --- |
| `P12` separated consents, attributable correction, step-up prompt, single-use export | `ar-EG` (RTL), `320×820` | `D:\LLM\doctor-appoitment-multiagent-main\wt-011\frontend\test-results\privacy\privacy-rights-P12-Arabic--c74dd-le-use-export-zero-overflow\p12-ar-EG-320.png` | CareDesk `.cd-shell` RTL layout, IBM Plex Sans Arabic, clearly separated required vs optional consents (`مفعّلة`/`مسحوبة`), isolated bidi reference `PR-9988776655`, Cairo timestamps, appeal links, zero horizontal overflow |
| `P12` & `A13` retained-hold explanation, review queue, T17 tombstone replay, PII-free audit | `en-EG` (LTR), `1280×900` | `D:\LLM\doctor-appoitment-multiagent-main\wt-011\frontend\test-results\privacy\privacy-rights-P12-A13-Eng-dff16-e-T17-replay-PII-free-audit\a13-en-EG-1280.png` | Explicit `No immediate blind purge` & `D04 pending — production purge blocked` banners, 7-path erasure ledger (`Restricted by legal hold` / `Erased`), `TAX-EG-2026-001` scoped hold, `Tombstones replayed: 6 (1 Active holds)`, clean PII-free audit rows |
| `A13` hold/erasure review, 7-path ledger, hold release, `200%` zoom & `forced-colors` | `ar-EG` (RTL), `768×900` | `D:\LLM\doctor-appoitment-multiagent-main\wt-011\frontend\test-results\privacy\privacy-rights-A13-Arabic--1f064-colors-and-200-text-scaling\a13-hold-erasure-ar-EG-768.png` | Full RTL `ar-EG` governance review showing `مكتمل جزئياً — يوجد حجز قانوني نشط`, all 7 ledger copy paths in Arabic, `TAX-EG-2026-001` release workflow, `قرار D04 معلق — المسح الإنتاجي موقوف`, clean zero-overlap layout |

## Proof summary by requirement and scenario

| Verification area | Observed result |
| --- | --- |
| **Migrations, forced RLS & guarded downgrade (`T003`–`T005`, `FR-008`)** | Single linear head `009_fulfil_privacy_rights`, clean `008 → 009 → 008 → 009` round-trip, forced RLS with `privacy_owner` on all 5 tables, zero runtime `SELECT` access (`DBAPIError`), guarded downgrade refuses with `RuntimeError` when privacy rows exist, default-off omits all `/me/consents`, `/me/privacy-requests`, `/files/{id}`, `/admin/privacy/*` routes while preserving legacy `/patients/me/export` & `DELETE /patients/me`, `PrivacyAccessFilter` redacts IDs and query tokens. |
| **US1 · Atomic one-time export race & verified reissue (`FR-001`, `FR-005`, `FR-006`, `FR-008`)** | Two concurrent threads racing `GET /api/v1/files/{id}` yielded `[200, 410]` — exact 1 success containing ONLY Patient A's permitted data (zero Patient B/foreign data, zero passwords/tokens/internal notes) and 2nd failed `410`. Stale-MFA reissue rejected `403 mfa_required`; fresh MFA reissue succeeded with new `<= 24h` file; 3rd attempt after consent withdrawal or expiry failed `410`. `audit_logs` excluded archive payloads and PII. |
| **US2 · Attributable contact correction & send withdrawal (`FR-002`, `FR-004`, `FR-005`, `FR-008`)** | `GET /api/v1/me/consents` separated 4 required vs 3 optional purposes in both `ar-EG` and `en-EG`. Withdrawing `reminders` caused `check_send_permitted` to return `permitted: false (consent_withdrawn)`. `POST /api/v1/me/contact-correction` recorded an attributable audited correction without re-enabling optional purposes; subsequent send checks stayed denied. |
| **US3 + T15 + T17 · Erasure with active visit, partial invoice hold, restore replay & hold release (`FR-003`, `FR-007`, `FR-008`)** | Designated `platform_super_admin` with fresh MFA (`<= 15 min`, stale MFA rejected `403 mfa_required`) approved erasure with active visit + `TAX-EG-2026-001` invoice hold: sessions/credentials/reminders revoked (`401` on patient endpoints, `check_send_permitted = false`), active confirmed visit preserved and readable by clinic receptionist for care continuity, 7-path `privacy_erasure_ledger` recorded, pre-deletion backup snapshot restored & `POST /api/v1/admin/privacy/tombstones/replay` kept old archive, attachment, search index and retrieval entry denied while keeping held invoice restricted & explained; releasing hold & re-evaluating policy cleared hold restriction while permanently keeping tombstoned artifacts denied. Overlapping `retention_rules` rejected `409`; D04 boundary enforced (`d04_approved = false`, `d04_production_purge_blocked = true`). |

## Explicit synthetic boundaries (not claimed certified)

1. **Bilingual human usability evaluation (`T017`) and two independent authorised human reviewers (`T018` / `SC-003`)** — protocol prepared in [review.md](review.md) and left explicitly **OPEN** until executed and signed by real human participants and two independent reviewers.
2. **Programme Risk Register decisions (`D02`, `D04`, `D05`) and automated production retention expiry** — remain governed outside synthetic local development (`d04_production_purge_blocked = true`).
