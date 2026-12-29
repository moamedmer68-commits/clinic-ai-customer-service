# Product requirements · Egypt pilot and MENA expansion

Proposed baseline for owner review, 26 December 2026. The product serves independent practices with shared professionals and patients. The main unit of value is an authorised visit that both parties can find and manage. Discovery patterns common to Vezeeta, Doctolib and Zocdoc are functional references only. The [visual language](DESIGN_SYSTEM.md) and interaction contracts are original proposals.

## Outcomes and boundaries

Patients need credible choices and a reliable receipt even without AI. Doctors need one conflict-free calendar across employers. Receptionists need rapid low-error arrival and payment workflows. Owners and managers need branch control and independent reports. Accountants need traceable totals. Platform support needs a minimal case view and super admins need governed approvals. See [role boundaries](AUTHORIZATION_MATRIX.md).

Pilot in Egypt with Arabic and English, EGP, local civil dates and an online connection for final writes. Keep locale, zone, currency and policies configurable. No implicit MENA rollout. Exclude diagnosis, treatment, prescriptions, clinical notes, emergency care, card storage, unsupported claims of coverage, unsupervised refunds and unrestricted cross-tenant access.

## Observable requirements

P0 is critical infrastructure, P1 required for pilot, P2 post-pilot and P3 future options. [Phase mapping](REQUIREMENTS_TRACEABILITY.md) separates later enhancements from pilot commitments.

|ID|Priority|Required outcome|Acceptance evidence|
|---|---|---|---|
|BASE-01|P0|Preserve approved documents, classify every significant existing component and identify replacement gates.|43 findings, all historical gap IDs mapped, no change to tracked sources|
|TEN-01|P0|Enforce a server-derived clinic and branch for every private record including caches, files, jobs, exports and AI state.|FR-001–006, zero cross-boundary results through pooled reads or replay|
|TEN-02|P0|Adopt immutable reference keys, constrained storage and replay-safe migration with a single writer.|Two reconciliations agree, no unresolved occupied visit, restoration proven|
|IAM-01|P0|Allow direct patient self-registration, profile and login, recovery, device management, optional patient MFA and mandatory privileged step-up.|Registration creates authenticated subject without staff review, used reset and revoked sessions fail|
|IAM-02|P0|Invite verified staff into multiple bounded roles. Revalidate recipient, authority, suspension and grants at every action.|Reject reused invite, privilege widening and final owner removal|
|UX-01|P0|Support Arabic RTL, English LTR and mixed names on mobile, tablet and desktop with accessible controls and recoverable network states.|WCAG 2.2 AA target on all shipped flows, no clipped action or keyboard dead end|
|ORG-01|P1|Allow an owner or doctor to apply for a clinic. Verify each professional, branch and facility before publishing with audit and renewal.|Same-name identities distinct, unpublished records excluded, second reviewer decides|
|ORG-02|P1|Configure branches, roster, photos, qualifications, specialties, fees, follow-up duration, invitations and public preview.|Only active associated doctor services and reviewed effective prices visible|
|CAT-01|P1|Guest discovery by doctor, clinic, specialty, governorate, area, gender preference, price and available date. Compare matching services, sort and share.|All 50 approved bilingual alias fixtures resolve within top five, clear unavailable state, no unpublished facts|
|CAT-02|P2|Add proximity, maps and insurance network filtering. Add rating and review filters when verified reviews ship in phase 12.|Manual area works without geolocation, no personal coverage guarantee or unverified rating|
|APT-01|P0|Maintain local hours, availability, holidays, buffers, exceptions and urgent closures across every verified assignment.|Zero overlapping publication or commitments, affected visits assigned for resolution|
|APT-02|P0|Use a single authority for direct, phone, walk-in and assisted book, cancel and atomic move with expiry, terms, history and idempotency.|Exactly one winner, no lost original, identical committed receipt for valid replay even without provider|
|PAT-01|P1|Guest selects branch, type and time then signs in without repeating details. Confirm explicitly, manage previous and upcoming visits and request support.|At least 90% unaided completion per language, verified receipt and recovery on lost response|
|PAT-02|P0|Allow privacy settings, consent withdrawal, export, correction and deletion with verified identity and documented holds.|No foreign or previously erased content returned, active care protected|
|PAT-03|P2|Save doctors and book for a permitted family member with visible subject and revocable evidence.|A revoked delegate can neither read nor change a visit, no implicit family access|
|OPS-01|P1|Run a doctor's day and a reception shift with scoped search, calls, walk-ins, attendance, cancellations, no-shows, waiting room, cash and close.|10 synthetic arrivals, median check-in ≤20 s, no duplicate receipt and balanced drawer|
|OPS-02|P1|Handle handoff, operational notices, case ownership, staff activity and minimum platform governance before any pilot.|Assigned owner and due time on every case, no false contact statement, revocation effective immediately|
|AI-01|P2|Offer clinic-specific approved knowledge, grounded fees and slots, native Egyptian, MSA, English and mixed conversation with public search fallback.|Pass all evaluation gates per track and tenant. No invented facts, clinical advice or cross-thread memory|
|AI-02|P2|Propose mutations, require explicit bound approval, cancel or expire context and escalate reliably.|No false success or late writes, handoff ID only after durable persistence|
|MSG-01|P2|Consent-based reminders, failure visibility, opt-in offers, arrival numbers, private wait tracking and delay updates.|No duplicate offer or misdelivered notice, expired offers confer no capacity|
|FIN-01|P2|Collect at hosted checkout, support deposits, refunds, receipts, expenses, history and daily settlement.|No duplicate credit, unexplained variance or unreviewed late capture|
|FIN-02|P2|Offer subscription tiers, trials, transparent changes, per-branch and AI caps and a continuity path during failed renewal.|One period per renewal, zero automatic visit deletion or unapproved overage|
|ADM-01|P2|Complete platform overview, verification, directories, users, limits, flags, alerts, billing monitors and privacy oversight.|Every sensitive action attributable, no routine cross-tenant patient data or self-approval|
|ADM-02|P2|Show doctor performance, revenue, staff and platform summaries, AI usage and verified reviews with complaint moderation.|Reconcile to ledger, suppress small cohorts and prevent duplicate or ineligible reviews|
|EXT-01|P3|Gate messaging, calendar, insurance, voice, branded clients and mobile extensions independently by consent, demand and cost.|Sandbox receipt and revocation test per connector before enabling|
|REL-01|P0|Prove security, performance, bilingual accessibility, legal review, protected migration, restore and graceful failure for each release.|Meet published SLOs, approved risk review, no open high release gaps|
|PIL-01|P1|Progress one signed cohort at a time with measurement and rollback authority.|Each cohort meets stability and volume thresholds with explicit go decision|

## Rules requiring product acceptance

- Default search uses published eligibility first, exact name or alias and specialty match next, then selected area and earliest verified time with stable ID tie-break. Price sorting compares a like-for-like service. Label missing fees and remove unbookable options from price claims. Use only public facts for comparison. No paid placement.
- Opening a page, chatting or joining a waitlist cannot book a visit. Confirm the selected patient, doctor, practice, branch, type, date, local time, fee and cancellation terms. Do not silently change a price, time or person. Show a fresh review for any material change.
- Proposed pilot policy permits free changes before the visit starts for unpaid visits. Staff record reason for exceptions. No-show requires a reviewed grace period, proposed 15 minutes after start, and no check-in. Emergency closure takes precedence over new inventory and creates a staffed contact list. A doctor cannot see another clinic's patient when resolving conflicts.
- Distinguish a persisted support case from successful contact. Proposed staffed-hours acknowledgment target 15 minutes for urgent operational interruptions and one working day for routine requests. Show approved hours and escalation channel, route overdue cases to the shift manager. Never offer medical triage.
- Complete [pilot scope](MVP_SCOPE.md) before broadening to [optional investments](FEATURE_PORTFOLIO.md). Actual clinic content, retention terms, schedules, channel providers, reviewer staffing and commercial prices are unknown until approved.
