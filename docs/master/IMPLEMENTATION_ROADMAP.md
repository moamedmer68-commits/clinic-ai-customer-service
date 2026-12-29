# Dependency-aware delivery plan

[Master](../../MASTER_PLAN.md) · [Requirements](REQUIREMENTS_TRACEABILITY.md) · [Test gates](TESTING_STRATEGY.md) · [Risks](RISK_REGISTER.md)

Numbers describe product workstreams. Spec Kit research and design phases are independent. For each row, existing paths are review or future change candidates, new paths are proposals only. P0 foundations, P1 pilot, P2 follow-on, P3 exploratory. Effort is total person-weeks including design and QA. No dates or team commitments assumed.

|Phase|Priority|Entry dependencies|Person-weeks|
|---|---|---|---|
|0 · Programme baseline|P0|none|2–3|
|1 · Isolate clinic access|P0|0|4–6|
|2 · Identity and recovery|P0|1|5–8|
|3 · Bilingual interface foundation|P0|0, contract freeze|4–6|
|4 · Clinic onboarding and verification|P1|1,2,3|6–9|
|5 · Marketplace discovery|P1|3,4|5–8|
|6 · Scheduling and appointments|P0|1,2,4|9–14|
|7 · Patient booking and account|P1|2,3,5,6|5–8|
|8 · Daily clinic operations|P1|2,3,4,6|6–10|
|9 · Clinic AI and grounded knowledge|P2|6,7,8|7–12|
|10 · Communications and queue|P2|6,7,8|5–9|
|11 · Payments and subscriptions|P2|6,7,8|8–14|
|12 · Platform operations|P2|4,8, metrics contracts from 9–11|6–10|
|13 · Optional integrations|P3|10,11,12 as applicable|8–20|
|14 · Production readiness|P0|1–8 for pilot, repeat for each extension|5–8|
|15 · Controlled pilot|P1|14 and written approval|4–8|

Critical path for the pilot runs 0 → 1 → 2 → 4 → 6 → 7 and 8 → 14 → 15. Phase 3 starts after 0 in parallel with 1–2. Build 5 alongside 6 against signed fixtures. Require the real slot adapter before 7. Phase 8 can start with agenda fixtures and needs no patient dashboard. Start threat modelling, migration rehearsals, instrumentation and accessibility from day one. Phase 14 is the independent exit check. The pilot uses only the small admin, finance and messaging subsets in 2, 4, 7 and 8. For 9–13 run 14 and the relevant 15 canary again. Never delay a safe manual pilot for optional integrations.

**Definition of Ready for every phase** requires its listed predecessors or signed contracts, the specific entry evidence below, a bounded approved feature, negative authorisation scenarios, data classification, bilingual states, test fixtures, accountable reviewer and rollback owner. The document-only baseline uses a review checklist instead of executable test fixtures.

The [isolated local development decision](OWNER_RATIFICATION_0.3.0.md) supplies
the development entry evidence for Features 007 and 008. Use the pinned 006
contracts, provisional synthetic inputs and default-off controls described there.
Record unresolved independent acceptance, integration and production readiness
items in the feature handoff. The phase exit criteria and applicable rollout
decisions continue to govern acceptance and release.

**Definition of Done for each phase** requires the phase exit below, reviewed evidence tied to the release candidate, updated contracts and traceability, no outstanding isolation, critical accessibility, security or data-loss blockers, and recorded rollback proof. For changes run focused and full affected suites, permission negatives, Arabic and English checks, regression of retained behaviour and a migration drill when state changes. Only owner approval can advance a rollout. Record skipped checks as gaps.

## Phase 0 · Programme baseline · BASE-01

**P0 · 2–3 person-weeks.** Separate verified features from proposed scope so owners can approve a credible pilot. Dependencies — none. Ready when this evidence exists — Matching repository origin and owner brief.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Freeze ff219d9 inventory and legacy evidence, exclude code and live probes|
|Review existing|`ROADMAP.md`, `docs/GAPS.md`|
|Proposed additions|`MASTER_PLAN.md`|
|Backend and API|Record service seams and release gates, freeze v1 vocab|
|Frontend and UX|Map AR/EN friction and evidence gaps|
|Database and migration|Inventory stores only, no copy|
|AI boundary|Capture approval and fallback rules|
|Validation and specific Done criteria|Reconcile every legacy gap to evidence, review all links with product owner|
|Risk and rollback|Stale evidence → keep historical plan authoritative until signed|

## Phase 1 · Isolate clinic access · TEN-01

**P0 · 4–6 person-weeks.** Prove independent workspaces before patient data enters the platform. Dependencies — 0. Ready when this evidence exists — Reviewed access matrix and ten-clinic fixture.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Two scoped directory reads and synthetic grant withdrawal, exclude sign-in redesign|
|Review existing|`main.py`, `support/staff_auth.py`|
|Proposed additions|`clinic_platform/tenancy/policy.py`|
|Backend and API|Introduce principal, scoped repository and ME/ORG reads|
|Frontend and UX|Supply bilingual labels for contract review, no portal yet|
|Database and migration|Add tenants, branches, user links, grants, forced policies and audit to disposable schema|
|AI boundary|No graph dependency or clinic carryover|
|Validation and specific Done criteria|Run 100 alternating reads, 20 revocations, 0 leaks and p95 ≤300 ms as in 001|
|Risk and rollback|Pool contamination → disable router, revoke test role and keep evidence|

## Phase 2 · Identity and recovery · IAM-01

**P0 · 5–8 person-weeks.** Give patients and staff individual, revocable access. Dependencies — 1. Ready when this evidence exists — Approved identity mapping and invite policy.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Self-registration, sessions, staff invitations, MFA, recovery, privacy intake, exclude federation|
|Review existing|`patient_accounts.py`, `security_controls.py`, `support/patient_routes.py`, `support/staff_auth.py`|
|Proposed additions|`clinic_platform/identity/sessions.py`|
|Backend and API|Map verified legacy subjects, AUTH/TEAM/ME, separate privileged accounts|
|Frontend and UX|Integrate accessible login, recovery and invite forms with bilingual expiry copy|
|Database and migration|Expand users, sessions, challenges, consents, rehash on sign-in, expire old sessions at cutover|
|AI boundary|Bind actor server-side without profile text|
|Validation and specific Done criteria|Replay reset and invitation twice, second denied, 100% matrix negatives denied, next request revoked|
|Risk and rollback|Incorrect link → disable new login cohort, quarantine ambiguous links, require fresh auth|

## Phase 3 · Bilingual interface foundation · UX-01

**P0 · 4–6 person-weeks.** Let both audiences navigate consistently on small screens and keyboards. Dependencies — 0, contract freeze. Ready when this evidence exists — Approved interaction principles, sample responses and Arabic reviewer.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Design tokens, routes, typed client, components and visual fixtures, exclude final product pages|
|Review existing|`frontend/src/App.tsx`, `frontend/src/styles.css`, `frontend/src/i18n.ts`|
|Proposed additions|`frontend/src/ui/tokens.css`|
|Backend and API|Freeze generated client types against sample errors, no service writes|
|Frontend and UX|Public shell, patient tabs, workspace rail, locale and focus restoration|
|Database and migration|No schema changes, retain old shell behind route switch|
|AI boundary|Accessible text and confirmation components with synthetic data|
|Validation and specific Done criteria|Exercise 320–1440 px both directions, keyboard-only, zero critical or serious automated issues plus manual AA review|
|Risk and rollback|CSS collision → isolate styles and switch shell back|

## Phase 4 · Clinic onboarding and verification · ORG-01

**P1 · 6–9 person-weeks.** Publish trustworthy clinics and multi-practice doctors. Dependencies — 1,2,3. Ready when this evidence exists — Credential reviewer and publication criteria assigned.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Owner registration, approval queue, doctor credentials, branches, service prices, invitations, exclude public ranking|
|Review existing|`support/staff_routes.py`, `frontend/src/api.ts`|
|Proposed additions|`clinic_platform/directory/verification.py`, `frontend/src/features/clinics/Setup.tsx`|
|Backend and API|ORG/TEAM and minimum ADM review, enforce maker and reviewer separation|
|Frontend and UX|Resumable wizard, credentials expiry, doctor profile and preview, manager invite|
|Database and migration|Seed reviewed specialty and location taxonomy, immutable doctor mapping, branch offerings, price revisions|
|AI boundary|Only publish approved facts for later retrieval|
|Validation and specific Done criteria|Two same-name doctors stay distinct, one doctor joins two clinics, 0 pending listings exposed, expired invitation denied|
|Risk and rollback|Bad approval → unpublish and pause new bookings, retain existing obligations|

## Phase 5 · Marketplace discovery · CAT-01

**P1 · 5–8 person-weeks.** Help patients find a suitable verified practice before login. Dependencies — 3,4. For acceptance, require approved sample listings and search relevance labels. The 007 development slice may use the owner-authorized synthetic listings and proposed labels.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Specialty, governorate, area, doctor, price and gender, compare basics, public links and QR, defer map and insurance filters to P2, exclude paid boosts|
|Review existing|`frontend/src/App.tsx`, `frontend/nginx.conf`|
|Proposed additions|`clinic_platform/catalog/search.py`, `frontend/src/features/search/Results.tsx`|
|Backend and API|CAT public projection, stable paging and localized aliases, add next-slot facet only after 6|
|Frontend and UX|Mobile results, profile, clinic branch selection, filter return and accessible list|
|Database and migration|Backfill only approved projections and scoped search indexes|
|AI boundary|Deterministic search usable without model|
|Validation and specific Done criteria|Run 50 bilingual queries, no suspended results, exact alias fixtures in top 5, p95 ≤500 ms|
|Risk and rollback|Stale projection → purge and serve verified source or hide listings|

## Phase 6 · Scheduling and appointments · APT-01

**P0 · 9–14 person-weeks.** Make a confirmed visit reliable across clinics and channels. Dependencies — 1,2,4. Require owner-signed timezone, duration, closure and fee policies for acceptance. The 008 development slice may use the owner-authorized provisional defaults.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Hours, exceptions, holds, manual book, cancel, move, history and emergency closures, exclude payments|
|Review existing|`toolkit/appointment_store.py`, `toolkit/toolkits.py`, `main.py`|
|Proposed additions|`clinic_platform/booking/service.py`, `clinic_platform/scheduling/rules.py`|
|Backend and API|SCH/APT, one transaction per command, global doctor exclusion and outbox|
|Frontend and UX|Calendar contract, conflict recovery copy and availability preview for 5 and 7|
|Database and migration|Shadow-import reconciled slots into new schema, test DST, cut over one writer at a time|
|AI boundary|Provide identical service port to later chat, disable legacy writes for migrated tenants|
|Validation and specific Done criteria|100 concurrent requests yield 1 winner, 0 lost moves across 100 injected failures, no overlapping clinics|
|Risk and rollback|Mapping or overlap → halt new writes, reconcile journal, never resume stale CSV|

## Phase 7 · Patient booking and account · PAT-01

**P1 · 5–8 person-weeks.** Convert selected times into manageable appointments. Dependencies — 2,3,5,6. Ready when this evidence exists — Conflict and idempotency fixtures, bilingual participants scheduled.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Manual review, confirmation, self dashboard, privacy requests, contact support, exclude delegated booking in pilot|
|Review existing|`frontend/src/components/PortalView.tsx`, `support/data_lifecycle.py`|
|Proposed additions|`frontend/src/features/booking/Review.tsx`, `clinic_platform/privacy/requests.py`|
|Backend and API|Compose ME/APT/HELP, ownership projections and status lookup|
|Frontend and UX|Preserve search and slot through sign-in, local dates, price summary and retry recovery|
|Database and migration|Map ownership after review, preserve legacy export rights, exclude orphan records|
|AI boundary|Optional link, direct actions work during total outage|
|Validation and specific Done criteria|≥9/10 users per language book unassisted within 3 min, replay returns same reference, zero foreign history|
|Risk and rollback|Accidental repeated submit → freeze review entry, preserve lookup and support|

## Phase 8 · Daily clinic operations · OPS-01

**P1 · 6–10 person-weeks.** Let teams run a shift even without AI. Dependencies — 2,3,4,6. Ready when this evidence exists — Shift supervisor approves status and cash policy.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Agenda, calls, walk-ins, attendance, basic arrival list, manual cash receipt, shift close, support assignment, exclude predictive ETA and settlement|
|Review existing|`support/staff_console.js`, `support/handoff.py`, `support/staff_routes.py`|
|Proposed additions|`frontend/src/features/desk/Today.tsx`, `clinic_platform/operations/agenda.py`|
|Backend and API|APT, HELP, AUD and minimum FIN cash journal, branch lists, role-bound transitions|
|Frontend and UX|Keyboard-first desk, doctor day, contact masking, exception bulk review and receipt print|
|Database and migration|Map open cases and minimum payments/invoices once, reconcile by branch and date|
|AI boundary|Human inbox works independently, no model summary required|
|Validation and specific Done criteria|10 scripted arrivals, median check-in ≤20s, duplicate submits issue one receipt, shift totals balance|
|Risk and rollback|Confused branches → restrict to read-only agenda, staffed downtime log and reconciled re-entry|

## Phase 9 · Clinic AI and grounded knowledge · AI-01

**P2 · 7–12 person-weeks.** Reduce routine questions while protecting manual booking. Dependencies — 6,7,8. Ready when this evidence exists — Clinic corpus signed and handoff roster staffed.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Opt-in receptionist, verified retrieval, pending confirmation, chat history and handoff, exclude clinical advice and voice|
|Review existing|`agent.py`, `knowledge_base.py`, `support/chat_execution.py`, `support/pending_actions.py`|
|Proposed additions|`clinic_platform/assistant/orchestrator.py`, `frontend/src/features/assistant/Thread.tsx`|
|Backend and API|AI contract, typed tools, provider adapter, case routing|
|Frontend and UX|Explicit clinic switch, citations, facts and manual escape on every error|
|Database and migration|Separate conversations and indexes by scope, expire previous proposals, republish approved docs|
|AI boundary|Budget, eval gate, provider breaker and no autonomous commits|
|Validation and specific Done criteria|Meet all AI evaluation thresholds, zero false confirmations, run manual outage suite|
|Risk and rollback|Wrong context → disable tenant assistant, quarantine index and preserve direct service|

## Phase 10 · Communications and queue · MSG-01

**P2 · 5–9 person-weeks.** Reduce missed visits and waiting-room uncertainty. Dependencies — 6,7,8. Ready when this evidence exists — Channel approval and retry budgets agreed.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Reminder preferences, waitlist offers, delivery ledger, digital queue, exclude voice|
|Review existing|`support/handoff_notifier.py`, `support/recovery_delivery.py`|
|Proposed additions|`clinic_platform/messaging/worker.py`, `frontend/src/features/queue/Live.tsx`|
|Backend and API|MSG/Q, claim leases, bounded retries, event stream with polling fallback|
|Frontend and UX|Private position, delay notice, decline or accept offer, offline timestamp|
|Database and migration|Seed consent as unknown, initialise queue from checked-in visits, backfill no sends|
|AI boundary|Deterministic reminder and offer services|
|Validation and specific Done criteria|Replay 100 events, 0 double offers, revoked viewer disconnected, failed deliveries visible|
|Risk and rollback|Wrong recipient → pause sends and leases, keep desk list operational|

## Phase 11 · Payments and subscriptions · FIN-01

**P2 · 8–14 person-weeks.** Collect reliably and test unit economics. Dependencies — 6,7,8. Ready when this evidence exists — Provider sandbox and accountant-approved journal rules.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Hosted deposits, refunds, reconciliation, expenses, tiers and quotas, exclude card storage|
|Review existing|`support/staff_routes.py`, `frontend/src/api.ts`|
|Proposed additions|`clinic_platform/billing/ledger.py`, `frontend/src/features/finance/Close.tsx`|
|Backend and API|FIN/SUB, signed callbacks, compensating refunds, entitlements|
|Frontend and UX|Price and refund terms, pending payment recovery, close shift and invoice history|
|Database and migration|Reconcile cash journal, seed plans in shadow mode, no retroactive billing|
|AI boundary|Enforce usage budget only on assisted requests|
|Validation and specific Done criteria|Replay and reorder 100 webhooks, zero duplicate credits, daily mismatch 0 minor units|
|Risk and rollback|Provider mismatch → pause checkout and changes, keep reconciliation and refunds staffed|

## Phase 12 · Platform operations · ADM-01

**P2 · 6–10 person-weeks.** Give operators oversight without routine patient access. Dependencies — 4,8, metrics contracts from 9–11. Ready when this evidence exists — Named privileged reviewers and suppression threshold approved.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Expand early approval, audit and safety controls to analytics, support, limits, flags and moderation, exclude unrestricted impersonation|
|Review existing|`support/staff_console.html`, `security_controls.py`|
|Proposed additions|`clinic_platform/admin/reports.py`, `frontend/src/features/admin/Overview.tsx`|
|Backend and API|ADM/AUD/RPT, aggregates, approved temporary support access|
|Frontend and UX|Drill down to tenant health and verification with masked defaults|
|Database and migration|Backfill aggregates from reconciled events, no raw message exports|
|AI boundary|Tenant cost and failure rates without transcript|
|Validation and specific Done criteria|Totals match sampled ledgers, 0 small cohort leaks or permanent support grants|
|Risk and rollback|Sensitive aggregate → disable drill-down, invalidate exports, retain minimal approval console|

## Phase 13 · Optional integrations · EXT-01

**P3 · 8–20 person-weeks.** Validate one demand-led extension at a time. Dependencies — 10,11,12 as applicable. Ready when this evidence exists — Per-connector necessity, costs and privacy review signed.

|Work|Phase commitment|
|---|---|
|Scope and boundary|First approved connector tranche only, defer native apps, telemedicine and full voice programmes to separate estimates|
|Review existing|`frontend/vite.config.ts`, `support/handoff_notifier.py`|
|Proposed additions|`clinic_platform/integrations/adapters.py`|
|Backend and API|Versioned connector ports and event receipts, explicit scopes|
|Frontend and UX|Link, consent, preview sync, disconnect and fallback|
|Database and migration|Store encrypted link references, import dry-run and revoke on disconnect|
|AI boundary|Voice and recommendations require separate evaluation approval|
|Validation and specific Done criteria|Sandbox replay and disconnect, 0 writes after revocation and 0 leaked private fields|
|Risk and rollback|Vendor drift → per-connector stop switch and revoke keys|

## Phase 14 · Production readiness · REL-01

**P0 · 5–8 person-weeks.** Contain failures before exposure. Dependencies — 1–8 for pilot, repeat for each extension. Ready when this evidence exists — Frozen release candidate and synthetic staging evidence.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Load, privacy, restore, alerting, cutover and security exercises, exclude real release|
|Review existing|`Dockerfile`, `compose.staging.yml`, `.github/workflows/ci.yml`, `deployment/verify_staging_recovery.py`|
|Proposed additions|`deployment/runbooks/cutover.md`, `tests/load/booking.js`|
|Backend and API|Verify health split and pooling, no new public operations|
|Frontend and UX|Complete AA, network and bilingual UAT, accessible maintenance state|
|Database and migration|Repeat encrypted restore and reconciliation on synthetic scale, rehearse expand and contract|
|AI boundary|Demonstrate model loss leaves normal booking available|
|Validation and specific Done criteria|Pass all SLOs, RPO ≤5 min, RTO ≤60 min, 0 unresolved critical or high findings|
|Risk and rollback|Gate failure → retain current release, remediate and repeat rehearsal|

## Phase 15 · Controlled pilot · PIL-01

**P1 · 4–8 person-weeks.** Measure trust and adoption safely. Dependencies — 14 and written approval. Ready when this evidence exists — Named owner, legal clearance, staffed rollback authority and explicit release permission.

|Work|Phase commitment|
|---|---|
|Scope and boundary|Staff rehearsal, one clinic then 3 then 10, exclude national release|
|Review existing|`deployment/staging_smoke.py`, `docs/GAPS.md`|
|Proposed additions|`deployment/runbooks/pilot.md`|
|Backend and API|Cohort flags and monitored version rollout, no schema surprises|
|Frontend and UX|Guided onboarding, bilingual feedback and fallback support|
|Database and migration|Import only signed clinic batches, reconcile before each cohort|
|AI boundary|Off by default until 9 passes and clinic opts in|
|Validation and specific Done criteria|7 stable days and ≥50 confirmed visits per wave, 0 leakage or double booking, owner signs each expansion|
|Risk and rollback|Incident → freeze cohort, preserve receipts, reconcile and restore last compatible build|

## Estimating assumptions

Pilot scope including programme baseline totals **55–88 person-weeks**. At four effective contributor equivalents, allow approximately 18–30 calendar weeks including dependency waits and a minimum three-week observation period. Broad programme through one integration tranche totals **89–153 person-weeks** including the pilot. Allow 30–52 calendar weeks with recurring release reviews. Assume two backend engineers, two frontend or full-stack engineers, fractional design, QA, operations and product support with roughly four effective delivery equivalents after coordination. External approvals, production data remediation, acquisition, advanced voice, white-label variants and native delivery can extend these ranges. Re-estimate after 001 and after the first rehearsal. Do not count a synthetic pass as a live milestone.
