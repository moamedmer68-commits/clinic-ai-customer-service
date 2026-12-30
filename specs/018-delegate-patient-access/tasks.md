# Tasks: Delegate patient access (Feature 018 · PAT-03)

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/interface.md](contracts/interface.md), [contracts/delegated-access.openapi.yml](contracts/delegated-access.openapi.yml)
**Branch**: `feature/018-delegate-patient-access`

## Phase 1 — Schema & Migration (`016_delegate_patient_access`)

- [x] **T001** Create Alembic revision `016_delegate_patient_access` (`migrations/versions/016_delegate_patient_access.py`, `.sql`, `_downgrade.sql`) with single-head linearization (`015_extend_local_discovery` when present, else `014_reconcile_clinic_payments`).
- [x] **T002** Create `favorites`, `patient_delegations` (validating authority, non-empty subset rights, finite term, reviewer requirement on `active`, single active pair constraint), and immutable append-only `delegation_audit` (`protect_audit()`), all with forced RLS and zero direct runtime `SELECT`.
- [x] **T003** Add erasure cleanup triggers (`trg_delegation_patient_erasure`, `trg_delegation_user_erasure`) removing `favorites` and revoking `patient_delegations` without mutating historic `appointments.actor_id`.
- [x] **T004** Implement `delegation_*` `SECURITY DEFINER` PostgreSQL commands granted exclusively to the restricted runtime role and guarded downgrade refusing execution on non-empty tables.

## Phase 2 — Backend Service & Default-Off Routes (`clinic_platform/delegation/`)

- [x] **T005** Implement `DelegationService` (`clinic_platform/delegation/service.py`) covering P05 self-only favorites, P04 delegation requests/decisions/revocation, and lock-serialized delegated booking/reads/cancellations.
- [x] **T006** Implement versioned HTTP routes (`favorites_router`, `delegation_router`), `DelegationAccessFilter` access-log redaction, and bilingual error payloads (`clinic_platform/delegation/routes.py`).
- [x] **T007** Mount default-off routers in `main.py` gated by `DELEGATED_ACCESS_ENABLED=true` (layered on `PATIENT_PORTAL_ENABLED` + `PRIVACY_RIGHTS_ENABLED`) and independently switchable `PATIENT_FAVORITES_ENABLED=true`.

## Phase 3 — Bilingual Frontend (`frontend/src/features/delegation/`)

- [x] **T008** Build P04 Family access (`/me/family`) and P05 Favorites (`/me/favorites`) in Egyptian Arabic RTL and English LTR using `.cd-shell` tokens, persistent Acting-as/Booking-for banner, pending/revoked/expired guards, and optimistic favorite removal with rollback on failure.
- [x] **T009** Lazily mount `Delegation` in `frontend/src/App.tsx`, proxy routes in `frontend/vite.config.ts`, and add opt-in links in `frontend/src/features/patient-portal/PatientPortal.tsx` (zero `Delegation-*` chunks in default-off build).

## Phase 4 — Verification, CI & Governance Artifacts

- [x] **T010** Write PostgreSQL 16 integration & security suite (`tests/delegate_patient_access/{conftest.py,test_migrations.py,test_favorites.py,test_delegation_lifecycle.py}`) covering US1, US2, US3, 20 concurrent revocation races (`SC-002`), `T15` shared-phone non-inheritance, and `FR-007` isolation.
- [x] **T011** Create Playwright suite (`frontend/playwright.delegation.config.ts`, `frontend/delegation-tests/delegation.spec.ts`) covering US1/US2/US3, `axe-core` WCAG 2.2 AA (`0` violations), `320px`/`768px`/`1280px`, `200%` zoom, and `forced-colors`.
- [x] **T012** Wire CI lane `'018'` in `.github/workflows/ci.yml` and document in `docs/CI_CD.md`.
- [x] **T013** Author Spec Kit delivery artifacts (`entry.md`, `tasks.md`, `contracts/delegated-access.openapi.yml`, `evidence.md`, `review.md`, `SESSION_HANDOFF.md`) keeping human governance gates (`D02`/`D03`/`D04`/`024`/`SC-003`) explicitly OPEN.
