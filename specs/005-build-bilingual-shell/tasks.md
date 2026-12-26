# Tasks: Build the bilingual shell

**Branch** `feature/005-build-bilingual-shell` · UX-01 · Draft only.
[Spec](spec.md) · [Plan](plan.md) · [Research](research.md) · [Model](data-model.md) · [Interface](contracts/interface.md) · [Guide](quickstart.md) · [Mandatory skill reviews](design-skills.md)

Planning only. Scope is a React 18, TypeScript and Vite
fixture shell with Playwright proofs. No real authentication, production data, domain API,
database, analytics or final product pages. The 77 routes are potential consumers.
The [constitution candidate 0.2.0-rc.1](../../.specify/memory/constitution.md) governs this review.

## Format and path conventions

Paths start at repository root. Proposed files do not imply an existing test suite.
[P] is safe within the stated batch after prerequisites. Test descriptions precede the
change under test. Use an isolated, offline fixture harness and never persist private values.

## Phase 1: Setup

- [ ] T001 Record D01/D02 owner approval of the bounded sample, SC-004 profile, provisional identity direction, frozen bilingual errors, safe review payload, workspace capabilities and Arabic reviewer in `specs/005-build-bilingual-shell/entry.md`. Halt build until agreed for FR-001–007.
- [ ] T046 Read and apply the [design skills](design-skills.md) before UI work. Use ui-ux-pro-max for RTL, typography and accessibility, frontend-design and design-taste-frontend for sample hierarchy and responsive critique, modern-web-guidance for browser behaviour and codebase-design for component boundaries. Start `specs/005-build-bilingual-shell/design-review.md` with sources, queries, decisions and evidence required at T002–003, T009–019 and T022–037 for FR-001–007 and SC-001/002. Generic generation alone fails review.
- [ ] T002 [P] Produce the original doorway and appointment tick study with bilingual lockup, single-colour mark, small icon and initials fallback in `specs/005-build-bilingual-shell/identity.md`. Review legibility, originality and absence of implied accreditation against `docs/master/DESIGN_SYSTEM.md` for FR-004/006.
- [ ] T003 [P] Inventory current `frontend/src/App.tsx`, `frontend/src/styles.css` and `frontend/src/i18n.ts` dependencies. Map Find, Detail, Form, Decide, Time, Work, Trend and Talk to W01–W14 fixture frames and keyboard routes in `specs/005-build-bilingual-shell/samples.md` for FR-004/005.
- [ ] T004 [P] Review and pin a compatible accessibility scanner, retain lockfile Playwright and add test:shell with explicit --config=playwright.shell.config.ts in `frontend/package.json` and `frontend/package-lock.json`. Set testDir to ./shell-tests, strict loopback server on 5175, browser and font baseline, scale, locale, clock, network guard and snapshot paths per quickstart.md in `frontend/playwright.shell.config.ts` for SC-001/002.
- [ ] T005 Build an isolated fixture entry in `frontend/src/ui/fixtures/ShellGallery.tsx` and opt-in development mount in `frontend/src/App.tsx`. Preserve the default route, block external traffic and provide deterministic reset and event capture for FR-001/007.

## Phase 2: Foundational prerequisites

- [ ] T006 [P] Specify failing component state and keyboard acceptance checks in `frontend/shell-tests/shell/controls.spec.ts` for FR-005/006 including visible focus and accessible names.
- [ ] T007 [P] Specify failing dictionary parity, placeholder, mixed-script and long-copy tests in `frontend/shell-tests/shell/locale.spec.ts` for FR-001/006.
- [ ] T008 [P] Specify failing narrow layout, overflow, touch target and focus clipping checks in `frontend/shell-tests/shell/layout.spec.ts` across all SC-002 widths.
- [ ] T009 Translate T002 into reviewed vector artwork in `frontend/src/ui/brand/Mark.svg` and accessible bilingual wordmark in `frontend/src/ui/brand/Brand.tsx`. Isolate direction and avoid redundant screen reader names for FR-004/006.
- [ ] T010 Define scoped primitive and semantic variables in `frontend/src/ui/tokens.css` for canvas, surface, text, borders, action, status, spacing, elevation, radii, layers and timing. Keep global legacy styles untouched for FR-005/006.
- [ ] T011 Apply action #00635D, hover #004B46, secondary #194271, accent #A64618 and focus #1559B1 in `frontend/src/ui/tokens.css`. Pair light surfaces, ink, muted and boundary tokens with explicit foregrounds. Record contrast checks on actual hover, selected, error, focus and disabled surfaces in `specs/005-build-bilingual-shell/contrast.md` for SC-001.
- [ ] T012 [P] Trial IBM Plex Sans Arabic, Cairo and Tajawal against Inter and platform fallbacks in `frontend/src/ui/typography.css`. Record licences and transfer cost before self-hosting. Apply rem roles, script-specific line heights and tabular numbers, verify diacritics, long names, fallback swap and no split Arabic words for FR-006.
- [ ] T013 [P] Implement mobile-first logical grids in `frontend/src/ui/layout.css`. Use 4 columns below 600 px, 8 from 600 and 12 from 900, then bounded layouts at 1200 and 1600. Cover 320 px, safe areas, virtual keyboards, dialog and form caps, sticky actions and zoom for SC-002.
- [ ] T014 [P] Define immediate focus feedback, 100 ms hover, 160 ms disclosure and 220 ms sheet transitions in `frontend/src/ui/motion.css`. Use opacity and transforms, eliminate movement, shimmer and smooth scrolling under reduced motion and avoid repeated queue animation for FR-006.
- [ ] T015 [P] Implement ar-EG and en-EG key sets, six Arabic plural categories, safe interpolation, explicit preference order and generic localised fallback for unknown codes in `frontend/src/ui/locale/messages.ts`. Check full key parity against `frontend/src/i18n.ts` for FR-001.
- [ ] T016 Define typed fixture state and events in `frontend/src/ui/fixtures/state.ts` per data-model.md → `Route.audience`, `Route.title`, `Route.returnPoint`, `Route.id`, `Scope.subject`, `Scope.purpose`, `Scope.clinic`, `Scope.branch`, `Scope.revision`, `Scope.capabilities`, `View.locale`, `View.direction`, `View.generation`, `View.selection`, `View.focus`, `View.feedback`, `View.phase`, `View.outcome`, `Review.instant`, `Review.zone`, `Review.amountMinor`, `Review.currency`, `Review.termsRevision`, `Review.expiresAt`, `Review.reference`, `Intent.kind`, `Intent.selection`, `Intent.generation`, `Intent.termsRevision`. Bind checkStatus internally to the current scoped review reference across locale changes. Model all phases separately from pending, unknown and verified sample outcomes. Enforce the full v1 key and intent payload rules. Emit intent once and simulate errors without a network for FR-001/003/005/007.
- [ ] T017 Build button, icon button, phone, password, field, menu and select primitives in `frontend/src/ui/controls/Inputs.tsx`. Provide labels, help, linked errors, accessible busy state and keyboard activation. Verify patient 48 px, desk 36 px with 8 px gap and touch 44 px minimum for FR-006.
- [ ] T018 Build reusable skeleton, empty, retryable error, offline, stale, success, notice and denied patterns in `frontend/src/ui/feedback/States.tsx`. Use text and symbols alongside colour, announce only meaningful changes and distinguish pending from success for FR-005.
- [ ] T019 Compose shared navigation landmarks, skip link, title and return focus in `frontend/src/ui/navigation/Shell.tsx`. Render routes only from the active audience fixture. Integrate T009–018 in `frontend/src/ui/fixtures/ShellGallery.tsx` and pass T006–008 for FR-004/006.

## Phase 3: User Story 1 — Switch language during review (P1)

**Independent proof** · Seed an Arabic 320 px review with a time, fee, mixed name and focused field.
Switch twice. Verify the same selection, instant, reading order, focus and scroll with zero submissions.

- [ ] T020 [P] [US1] Add a failing bilingual journey in `frontend/shell-tests/bilingual-shell.spec.ts` with Arabic digits, locale switches, fixed expiry, keyboard navigation and a zero-submit assertion plus separate double activation, timeout, locale change while pending, wrong receipt reference, status lookup, verified success and changed terms cases for FR-001.
- [ ] T021 [P] [US1] Add failing RTL/LTR calendar, manual list and return-to-results tests in `frontend/shell-tests/shell/discovery.spec.ts` for FR-004/006.
- [ ] T022 [US1] Apply root language, direction, title and translated text together in `frontend/src/ui/locale/LocaleProvider.tsx`. Preserve safe selection, focus, timer and scroll without replaying actions. Retain only non-sensitive preferences for FR-001/007.
- [ ] T023 [US1] Format local dates, amounts and mixed names in `frontend/src/ui/locale/format.ts`. Isolate phone, email, reference and currency fragments. Mirror navigation arrows and step order while preserving logos, clock orientation and digit order for FR-001.
- [ ] T024 [US1] Implement sample public top bar, specialty search, autocomplete, filters, chips and patient bottom tabs in `frontend/src/ui/navigation/PatientNav.tsx`. Restore filters and scroll on Back and keep the primary action reachable above the mobile keyboard for FR-004.
- [ ] T025 [US1] Build doctor and clinic rows, verified-label example, price, rating and summary cards in `frontend/src/ui/visits/VisitSummary.tsx`. Distinguish unavailable fees from zero and keep the person, branch and full date visible for FR-001/005.
- [ ] T026 [US1] Provide keyboard calendar, time buttons, equivalent chronological list and explicit confirm/cancel controls in `frontend/src/ui/visits/TimeChoice.tsx`. A selection emits no commit. Guard repeat activation, block unknown fees, handle timeout by status check only and require re-review on changed terms before a new intent for FR-001/006.
- [ ] T027 [US1] Assemble W01–W07 fixture journey including verified sample receipt and unresolved outcome in `frontend/src/ui/fixtures/PatientSample.tsx`. Run T020–021 with broken fonts, 50% expanded text, small screens and RTL/LTR at every SC-002 width.

## Phase 4: User Story 2 — Accessible desk recovery (P1)

**Independent proof** · Start from a seeded receptionist list. Open a row with the keyboard,
trigger a validation error, hear it once, dismiss the dialog and return to the launching row.

- [ ] T028 [P] [US2] Write failing keyboard, dialog focus trap, Escape, row restoration and removed-row fallback tests in `frontend/shell-tests/shell/desk.spec.ts` for FR-002.
- [ ] T029 [P] [US2] Write failing live-region, error-summary, touch and forced-colours checks in `frontend/shell-tests/shell/announcements.spec.ts` for FR-002/005/006.
- [ ] T030 [US2] Build branch selector, shift bar, collapsible staff rail and separate admin navigation in `frontend/src/ui/navigation/WorkNav.tsx`. Collapse to list then detail on narrow screens with explicit active workplace for FR-004.
- [ ] T031 [US2] Implement named table headers, row actions, tabs, pagination, equivalent compact list and stable return anchors in `frontend/src/ui/work/WorkList.tsx` for FR-002/006.
- [ ] T032 [US2] Implement modal and drawer with accessible title, focus containment, return anchor and next logical fallback in `frontend/src/ui/overlays/Dialog.tsx`. Link error summary to invalid controls and preserve safe input on retry for FR-002/005.
- [ ] T033 [US2] Compose keyboard-operated agenda, queue number, evidence preview and money reconciliation samples in `frontend/src/ui/fixtures/DeskSample.tsx`. Simulate loading through success and a recoverable error. Run T028–029 for FR-002/005.
- [ ] T034 [US2] Add read-only chart with table equivalent, notifications, chat log, suggestions and human handoff samples in `frontend/src/ui/fixtures/AuxiliarySamples.tsx`. Demonstrate remaining W08–W14 patterns with no real messages, file transfers or payments for FR-004/006.

## Phase 5: User Story 3 — Reject stale results (P2, mandatory for protected views)

**Independent proof** · Delay a synthetic A response, switch to B, then complete A.
Inspect rendered text, accessible tree, draft, history and focus. Retry only against B.

- [ ] T035 [P] [US3] Add failing delayed success and error, switch-back and revoked-role scenarios including all v1 error mappings, absent authority, mismatched purpose, audit outage and no disclosure through the accessible tree in `frontend/shell-tests/shell/stale.spec.ts` for FR-003/007.
- [ ] T036 [P] [US3] Add failing logout, expiry, browser Back and local-storage checks including restored pages, stale announcements and safe focus fallback in `frontend/shell-tests/shell/session.spec.ts` using synthetic markers for FR-007.
- [ ] T037 [US3] Guard every fixture completion by current generation and keyed scope in `frontend/src/ui/fixtures/state.ts` per the data-model.md transition rules. Abort obsolete reads, clear sensitive state on switch, expiry or logout, and retain safe locale-only state for FR-003.
- [ ] T038 [US3] Handle denied and expired views in `frontend/src/ui/navigation/Shell.tsx`. Remove old content before paint, reset focus, offer safe retry or sign-in and reject repeated write intents for FR-003/005.
- [ ] T039 [US3] Capture only synthetic decision codes and correlation in `frontend/src/ui/fixtures/decision.ts` per data-model.md → `Decision.code`, `Decision.requestId`. Map the v1 error codes including audit outage, test missing audience and purpose, and keep evidence in memory. Leave authoritative audit to the server and prove T035–036 without private payloads for FR-007.

## Phase 6: Polish and cross-cutting concerns

- [ ] T040 [P] Establish visual regression cases in `frontend/shell-tests/shell/visual.spec.ts` for 320, 360, 600, 900, 1200, 1440 and 1600 px in RTL and LTR. Freeze clock, wait for fonts, stabilise motion and capture loading, empty, error, offline, success, pending, unknown, expired, stale and denied. Require human review of baseline and every diff for SC-002.
- [ ] T041 [P] Scan each fixture state in `frontend/shell-tests/shell/accessibility.spec.ts`. Block every unresolved WCAG 2.2 AA failure. Require zero serious or critical findings and no clipped focus, keyboard dead ends or loss of selection. Check reduced motion separately from snapshots for SC-001/002.
- [ ] T042 [P] Record manual AA evidence in `specs/005-build-bilingual-shell/accessibility.md` for NVDA, VoiceOver and TalkBack, 200% zoom, forced colours, keyboard-only and touch with disabled participants. Record actual speech, tool version, criterion and retest per locale for SC-001.
- [ ] T043 [P] Record independent review by two reviewers, including native Arabic review, in `specs/005-build-bilingual-shell/review.md`. Require both to explain the correct review and stale-result recovery without disclosing another subject for SC-003.
- [ ] T044 Define and measure cold mobile sample budgets in `frontend/shell-tests/shell/performance.spec.ts` with controlled network and device profiles. Add the test:shell:perf script in `frontend/package.json` and isolated optimised fixture build in `frontend/vite.shell.config.ts`. Configure performance discovery and port 5176 in `frontend/playwright.shell.config.ts` per quickstart.md. Apply the measurement protocol and report compressed bundle size and p75 LCP ≤2.5 s, INP ≤200 ms and CLS ≤0.1 for SC-004. Block on incomplete samples.
- [ ] T047 Apply web-design-guidelines to changed UI files, design-taste-frontend to responsive screenshots and computer-use:computer-use to keyboard, language and stale-result journeys. Complete `specs/005-build-bilingual-shell/design-review.md` with field-level findings, fixes and retest evidence from every required skill. Block unresolved gaps for SC-001/002.
- [ ] T048 Add a separate gallery step to `.github/workflows/ci.yml` using the locked environment and explicit test:shell and test:shell:perf scripts in `frontend/package.json`. Preserve legacy commands. Verify disjoint discovery, no absent cases and strict snapshot comparison per quickstart.md for SC-001/002/004.
- [ ] T045 Run typecheck, build, existing UI regressions and the dedicated offline gallery suite using `frontend/playwright.shell.config.ts`. Run the separate optimised performance suite. Record failures, skips, rollback to legacy shell and evidence for SC-001–004 in `specs/005-build-bilingual-shell/evidence.md`. Block on any failed required check.

## Dependencies and execution order

T001 → T046 → (T002–004) → T005 → (T006–008) → T009–011 → (T012–015)
→ T016–019 → US1 → US2 → US3 → (T040–043) → T044 → T047 → T048 → T045.
New IDs T046–048 preserve the original numbering. Follow the dependency sequence. T044 edits shared configuration only after the browser checks finish. T046 owns the initial review log and T047 consolidates evidence from the parallel batches.
US2 and US3 tests may be prepared independently after the foundation. Use isolated
sample state per test. Serialize changes to Shell.tsx, state.ts and the gallery entry.

## Parallel examples

- US1 · T020 and T021 split review continuity from calendar interaction.
- US2 · T028 and T029 split keyboard journeys from feedback checks.
- US3 · T035 and T036 split stale responses from session disposal.

## Implementation strategy

First demonstrate the patient journey in the isolated shell. Add the desk and recovery
samples before any protected preview. Keep the opt-in mount reversible. Coordinate one
owner for App.tsx, tokens.css, the frontend lockfile and Playwright configuration.
No changes to 001 service files. Coordinate shared CI, root docs and fixture vocabulary
before integration. Full product journey and real authorisation evidence belong to
the owning features and release gate.
