---
description: "Implementation tasks for CareDesk CAT-01 verified provider discovery"
---

# Tasks: Discover verified providers

**Input**: [Specification](spec.md), [plan](plan.md), [research](research.md), [model](data-model.md), [CAT/SCH contract](contracts/interface.md) and [validation guide](quickstart.md).

**Execution boundary**: Feature 007 stays default-off. Use synthetic data on PostgreSQL 16. The signed fixture adapter is for development and testing. Only live Feature 008 enables date filtering. Feature 007 owns public reads and comparison, with booking and reservations outside this slice.

## Phase 1: Setup

- [X] T001 Record the local base and approved development boundary, sample listings, relevance labels and synthetic schedule fixtures in `specs/007-discover-providers/entry.md`. Keep independent reviewers and production rollout separately gated.
- [X] T002 Reconcile local CAT query/result fields, canonical references, filter-bound cursors and recovery envelopes against 006 and `specs/007-discover-providers/contracts/interface.md`. Record explicit area parent, alias provenance, field allowlist and missing-fee behavior in `specs/007-discover-providers/entry.md`. Document the reviewed local shape in `specs/007-discover-providers/contracts/provider-discovery.openapi.yml`.

## Phase 2: Foundational

- [X] T003 Write restricted-role, tenant and publication contract tests for the approved 006 source, including withdrawal, fee expiry, scoped projections and indistinguishable missing/unpublished responses in `tests/discover_providers/test_publication.py` (FR-001, FR-008, SC-001).
- [X] T004 Implement the public discovery projection in `clinic_platform/catalog/projection.py`, reusing the 006 eligibility owner and returning only approved public fields at read time. Bind the implementation to `data-model.md` for `governorates.code`, `governorates.name_ar`, `governorates.name_en`, `governorates.active`, `areas.governorate_id`, `areas.code`, `areas.name_ar`, `areas.name_en`, `areas.active`, `clinics.slug`, `clinics.legal_name`, `clinics.name_ar`, `clinics.name_en`, `clinics.public_profile`, `clinics.booking_policy`, `clinics.status`, `clinics.policy_version`, `branches.area_id`, `branches.code`, `branches.name_ar`, `branches.name_en`, `branches.address`, `branches.public_phone`, `branches.tz`, `branches.lat`, `branches.lon`, `branches.status`, `doctors.user_id`, `doctors.name_ar`, `doctors.name_en`, `doctors.aliases`, `doctors.license_digest`, `doctors.issuer`, `doctors.photo_id`, `doctors.profile`, `doctors.status`, `doctors.gender`, `specializations.code`, `specializations.name_ar`, `specializations.name_en`, `specializations.active`, `doctor_specializations.doctor_id`, `doctor_specializations.specialization_id`, `doctor_specializations.is_primary`, `doctor_specializations.verified_at`, `doctor_branches.doctor_id`, `doctor_branches.membership_id`, `doctor_branches.active_from`, `doctor_branches.active_until`, `doctor_branches.status`, `services.doctor_branch_id`, `services.consultation_type_id`, `services.labels`, `services.minutes`, `services.buffer_before`, `services.buffer_after`, `services.active`, `pricing.service_id`, `pricing.amount_minor`, `pricing.currency`, `pricing.valid_from` and `pricing.valid_until` (FR-001, FR-008, SC-001, SC-002).
- [X] T005 Wire default-off API and lazy UI registration in `main.py`, `frontend/src/App.tsx` and `frontend/nginx.conf`. Verify disabled routes and builds preserve existing entries in `tests/discover_providers/test_default_off.py` (FR-004, FR-008).
- [X] T006 Finalize the preliminary `ui-ux-pro-max`, `frontend-design`, `design-taste-frontend` and `web-design-guidelines` decisions in `specs/007-discover-providers/design-review.md` against the reviewed CAT contract before story UI integration. Confirm the authorized public fields, Feature 005 tokens and RTL/LTR focus/recovery patterns.

## Phase 3: User Story 1 — Search verified choices as a guest (P1)

**Independent test**: Use the approved synthetic bilingual listings and 50 relevance cases. Combine name, specialty, location, gender and fee, sort while retaining criteria, and verify the offered service/practice and stable ordering. With live SCH enabled, add date and show only matching eligible offerings. Exercise fixture-only, stale link, interruption, withdrawn next-page candidate and unavailable SCH separately.

- [X] T007 [P] [US1] Write guest CAT query, mixed-digit and search alias, before-paging eligibility, stable tie-break, cursor binding/replay, and date dependency cases in `tests/discover_providers/test_search.py` (FR-001, FR-004, FR-005, SC-001, SC-002).
- [X] T008 [P] [US1] Write G01–G03 bilingual guest, responsive filters, score-independent sort, screen-reader status and SCH recovery journeys in `frontend/discovery-tests/search.spec.ts` (FR-001, FR-004, FR-005, SC-001).
- [X] T009 [US1] Implement deterministic query normalization, ranking, sorting and filter-bound, locale-bound, revision-bound keyset paging in `clinic_platform/catalog/search.py`. Recheck the verified source before each page, with public cache lifetime at most 60 seconds and immediate invalidation (FR-001, FR-004, FR-005, FR-008, SC-002).
- [X] T010 [US1] Implement the authorized fixture boundary and live-only SCH port for date intersection and earliest-time reads in `clinic_platform/catalog/availability.py` and `clinic_platform/catalog/search.py`. Bind the adapter to `data-model.md` for `appointment_slots.doctor_id`, `appointment_slots.doctor_branch_id`, `appointment_slots.service_id`, `appointment_slots.starts_at`, `appointment_slots.ends_at`, `appointment_slots.busy_from`, `appointment_slots.busy_until`, `appointment_slots.tz`, `appointment_slots.status` and `appointment_slots.schedule_revision`. Live wiring and acceptance remain separately tracked (FR-001, FR-005).
- [X] T011 [US1] Expose CAT doctor/clinic list and in-slice taxonomy reads with validated query and localized error response in `clinic_platform/catalog/routes.py`. Verify search terms stay out of application and reverse-proxy logs through `tests/discover_providers/test_search.py` and `frontend/nginx.conf` configuration (FR-001, FR-004, FR-005, FR-008).
- [X] T012 [US1] Build guest entry, search, specialties, status and explicit return to directory-only search from an unavailable date query in `frontend/src/features/search/Results.tsx`, `frontend/src/features/search/api.ts` and `frontend/src/features/search/messages.ts` (FR-001, FR-004, FR-005, SC-001).

## Phase 4: User Story 2 — Compare namesakes and return from profile (P1)

**Independent test**: Seed namesakes with distinct practice and service references, different visit types and one missing amount. Verify only compatible known fees compare, branch changes reset dependent facts, and Back and locale switching restore the query and keyboard focus.

- [X] T013 [P] [US2] Write distinct-reference, withdrawn choice, compatible visit type/currency and unavailable price cases in `tests/discover_providers/test_search.py` and `tests/discover_providers/test_publication.py` (FR-002, FR-006, FR-008).
- [X] T014 [P] [US2] Write G05–G06 profile and two-to-three-choice comparison journeys for Arabic/English, history, keyboard return, branch switching and withdrawal in `frontend/discovery-tests/compare.spec.ts` (FR-002, FR-006).
- [X] T015 [US2] Implement approved doctor detail and current comparison projections in `clinic_platform/catalog/routes.py` and `clinic_platform/catalog/search.py`. Revalidate each reference and compare only the same service type/currency with a known fee (FR-002, FR-006, FR-008).
- [X] T016 [US2] Build doctor detail and compare surfaces using Feature 005 primitives in `frontend/src/features/search/DoctorProfile.tsx` and `frontend/src/features/search/Compare.tsx`. Keep public references, localize EGP and indicative times and preserve safe filters/focus on return (FR-002, FR-006).

## Phase 5: User Story 3 — Follow a printed public link after suspension (P2)

**Independent test**: Print and scan a stable public URL, withdraw its practice without disabling the rest of discovery, and rescan with AI unavailable. Verify no private contact, credential, booking action or foreign details appear and that a new search is available.

- [X] T017 [P] [US3] Test public, missing, withdrawn and unavailable clinic detail paths in `tests/discover_providers/test_publication.py` and sensitive metadata exclusion in `tests/discover_providers/test_default_off.py`. Clinic suspension and decision audit remain owned by 006 (FR-003, FR-007, FR-008, SC-001, SC-002).
- [X] T018 [P] [US3] Write printable code/scan, unavailable recovery and bilingual accessible clinic page journeys in `frontend/discovery-tests/clinic-links.spec.ts` (FR-003, FR-007, SC-001).
- [X] T019 [US3] Implement the approved clinic branch detail projection and canonical public reference in `clinic_platform/catalog/routes.py`. Recheck publication and scoped facts before returning any detail (FR-003, FR-007, FR-008).
- [X] T020 [US3] Build the clinic page, printable canonical QR code and unavailable recovery in `frontend/src/features/search/ClinicProfile.tsx`. Do not include private identifiers, session credentials or a booking action in the unavailable view (FR-003, FR-007).

## Phase 6: Cross-cutting validation and evidence

- [X] T021 [P] Exercise the 50 bilingual relevance queries from `tests/discover_providers/test_search.py` against the accepted PostgreSQL dataset and enabled pilot load tier. Record unavailable and unpublished-result assertions separately from timing, p95 and the suspended-result refresh checks (SC-001, SC-002).
- [X] T022 [P] Run an isolated browser suite using `frontend/playwright.discovery.config.ts`. Verify WCAG 2.2 AA checks, keyboard, focus, zoom, narrow and wide layouts, mixed script, live announcements and error recovery. Capture both languages in `frontend/test-results/discovery/` and record manual assistive technology and Arabic review evidence in `specs/007-discover-providers/design-review.md` (SC-001, SC-003).
- [X] T023 Run integrated T01, T10 and T13 slices, W01–W04, 005/006 regressions and both default-off and review builds using `specs/007-discover-providers/quickstart.md`. Record exact suite, build, result and skips, and exercise rollback with source and audit preserved in `specs/007-discover-providers/evidence.md` (FR-008, SC-001, SC-002).
- [ ] T024 Obtain the actual independent bilingual walkthroughs of success and the suspended-code response in `specs/007-discover-providers/review.md`. Record sign-offs and remaining readiness items in `specs/007-discover-providers/SESSION_HANDOFF.md` (SC-003).
- [ ] T025 Integrate the live 008 read adapter with `clinic_platform/catalog/search.py` and validate the date and next-time behavior described in `specs/007-discover-providers/quickstart.md` before enabling public date filtering (FR-001, FR-005).

## Dependencies and execution order

- Setup resolves entry and contracts before foundational changes. T003 precedes projection changes. T005 and T006 precede story UI integration.
- US1 supplies the shared discovery client, results page and retrieval adapter. US2 and US3 can run on independent public fixtures after the foundation, integrating navigation after T012. Work on `clinic_platform/catalog/routes.py` is sequential: T011, T015, T019.
- T007 and T008 can run in parallel before T009–T012. T013 and T014 can run in parallel before T015–T016. T017 and T018 can run in parallel before T019–T020.
- Cross-cutting browser and performance validation can run concurrently after story acceptance. Independent review follows completed evidence.

## Implementation strategy

Start with guest discovery as the MVP, using the signed synthetic schedule fixture and leaving live-only date filters disabled until 008 is available. Validate before adding comparison, then publish approved clinic links and test withdrawal. Keep all integrations local and default-off. Record task checks and session evidence after each verified increment.
