# Verification strategy

No tests are reported as run in this design. [Phase-specific entry and exit criteria](IMPLEMENTATION_ROADMAP.md) supplement the gates here. Existing test names below are baselines to preserve, not proof of proposed capabilities.

|Layer and owner|Required evidence before promotion|
|---|---|
|Domain unit · engineering|Fake clock, deterministic IDs and scenario tables for state transitions, fees, boundaries, grants, aliases, DST folds and expiry. Preserve tests/test_transactional_appointments.py, tests/test_pending_actions.py and tests/test_appointment_parsing_and_replay.py.|
|Integration and database · backend|Disposable PostgreSQL with separate runtime and owner credentials. Run grants through API and repository, two pools and workers. Assert write checks, composite ownership, exclusion, isolation after rollback, inbox/outbox atomicity and no skipped database test. Preserve tests/test_shared_stores_postgres.py.|
|Contract · service owners|OpenAPI compatibility, generated TypeScript compilation, fixtures for every error, idempotent replay, cursor, audience and supported legacy route, event version fixtures and signature verification with sandbox keys.|
|Components and visual · frontend|Each [screen](SCREEN_INVENTORY.md) state in both scripts with long names, stress text, keyboard activation, visible focus, high zoom and reduced motion. Compare reviewed snapshots at 320, 390, 768, 1024 and 1440 CSS pixels. Manually review changed diffs.|
|End-to-end · QA|Playwright with isolated backend, separate sessions, mobile devices and desktop browsers. Keep frontend/tests/isolated-backend.spec.ts and staff-console.spec.ts coverage. Include stale navigation, offline and restored sessions.|
|Accessibility and language · design|Automated scans plus keyboard-only calendar, NVDA and VoiceOver or TalkBack journey checks, contrast and page direction. Native Arabic review of all critical copy. Require [AA evidence](ACCESSIBILITY_PLAN.md).|
|AI · evaluation lead|Fixed offline corpus and simulated failures each change. Approved synthetic live smoke before activation, [sealed release set](AI_EVALUATION_PLAN.md), no live patient prompts.|
|Migration, restore and load · operations|Two identical dry runs, production-sized synthetic cutover and rollback, signed counts, no overlaps, expiry and tombstones, RPO/RTO and [SLOs](PERFORMANCE_PLAN.md).|
|User acceptance · product|At least 10 participants per language for manual booking, two bilingual clinic reviewers, one doctor in two clinics, receptionist and finance shift, independent platform reviewer. Capture completion, time, corrections and confidence with consent. No real diagnoses or credentials.|

## Required acceptance scenarios

|ID|Arrange and act|Observable pass condition|
|---|---|---|
|T01|Seed two verified doctors with identical Arabic and English names. Search and select second.|Different references, practice and specialty displayed. Only selected doctor receives visit. Assistant asks when ambiguous.|
|T02|One doctor works in A and B. Publish intersecting buffered hours, then race overlapping service variants.|Conflicting publication refused or withheld, at most one overlapping commitment even across tenants, no foreign details. Adjacent intervals without buffers allowed.|
|T03|Synchronise two patient transactions at one slot, repeat with 100 contenders via API, desk and confirmed assistant.|Exactly one committed visit, history and outbox effect for winner. Others receive generic conflict.|
|T04|Switch clinic mid-conversation then deliver old answer, proposal, cursor, index hit and notification.|New context shows none of the old data. Confirmation fails. Jobs cannot address wrong tenant.|
|T05|Confirm immediately before, at and after expiry, and after permission withdrawal while waiting on a lock.|Recheck wall clock and authority under lock. No late or unauthorised mutation. Expired hold reusable.|
|T06|Lose response after commit, retry same key, then change payload under same key.|Same receipt after re-authorisation, one effect, mismatched reuse 409. Unrelated actor sees nothing.|
|T07|Compete for target during move, inject failure before successor insert 100 times.|Original still confirmed on each failure, no duplicate history, success links exactly one successor.|
|T08|Doctor closes branch for emergency with existing visits, held slots and waitlist.|Stop new bookings immediately. Count affected visits, record owner, outreach and explicit cancel or move. No silent reassignment, release or duplicate refunds.|
|T09|Revoke receptionist during open desk, stream and pending export. Reuse active link on second replica.|Next request denied, no later stream events, export denied, attempts audited. Other workplace unaffected.|
|T10|Remove provider credentials, force quota, slow response and graph failure.|Core readiness, discovery, direct booking, existing valid decisions and staffed support still operate. No invented success.|
|T11|Payment fails, succeeds late after hold, arrives twice and out of order. Request partial then excessive refund.|Failed payment never confirms. Late charge reconciled or refunded, no reopened capacity, captured balance never over-refunded.|
|T12|Delivery fails before and after provider acceptance. Opt out before retry and cancel visit.|No false delivered state. Confirmed visit retained. Retry resolves prior status and consent, then suppresses obsolete delivery. Flag exhausted work.|
|T13|Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity.|Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages.|
|T14|Run every [role and scope](AUTHORIZATION_MATRIX.md) pairing against list, detail, write, nested file, background job and audit.|All applicable grants pass, every other attempt denied including missing context, stale grants, aggregate leakage and connection reuse.|
|T15|Reuse a reset and an invitation, try shared phone account claim and withdrawn family delegation.|Second use rejected, no implicit account merge. Verified grant only, with operations constrained by purpose.|
|T16|Migrate mixed duplicate names, unknown time zones, invalid contacts and orphan visits twice. Restore prior state.|Every input accounted once or quarantined, no duplicate imports. Zero unresolved active visit mismatch at cutover.|
|T17|Restore after approved deletion, then request export and retrieve old attachment and index entry.|Tombstones reapplied, no accessible copies, holds restricted and explained.|
|T18|Two desks simultaneously claim one waiting position or same offer. Reconnect with outdated stream cursor.|One transition, correct current position, no private waiting list. An offer cannot bypass booking constraints.|
|T19|Simulate grace expiry, quota race, renewal, downgrade below active branch count and cancellation.|No loss of upcoming care, denied unlicensed growth, one renewal, no surprise charges or unattended closure.|
|T20|Freeze writer, lose primary, replay outbox and reconcile provider events during recovery.|RPO ≤5 min, RTO ≤60 min, no double side effects and no reinstated permissions.|
|T21|Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports.|Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report.|
|T22|Use mobile keyboard, screen reader and desktop-only shortcuts from search to cancellation and shift close.|No focus trap or clipped CTA. ≥9/10 per language book unaided within three minutes and median check-in ≤20s.|
|T23|Import conflicting knowledge, withdraw a source, request medical advice and ask for human support during worker outage.|No unapproved facts or clinical advice. Durable case ID only after persistence. Retry never duplicates it.|
|T24|Sustain forecast peak, spike 2×, disable a connector and disconnect a practice.|Core latency and error gates pass at target, unrelated tenants remain functional, no further sync after disconnect.|
|T25|Conduct staged 1, 3 and 10 clinic cohort reviews with signed release and rollback evidence.|Per wave ≥7 stable days, ≥50 confirmed visits, no isolation or overlap incidents, explicit sign-off before next wave.|

## Evidence and escalation

For each phase report revision, environment, dataset version, test counts, skipped and failed checks, latency distributions, approval and rollback result. Archive scrubbed screenshots and request IDs only. Repeat affected scenarios after remediation, block on any tenant breach, phantom success, double charge, failed restore or unresolved critical accessibility defect. Test migration and retention using isolated replicas without inherited .env or delivery targets. Keep exploratory work and production credentials outside CI. No release gate is met by this plan alone.
