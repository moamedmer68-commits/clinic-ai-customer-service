# CI/CD workflow

## Continuous integration (CI)

GitHub Actions runs on every branch push, pull requests targeting `main`, and manual dispatch. The Python jobs use Ubuntu 24.04, Python 3.12 and pinned runtime and test requirements. Each job checks installed dependencies and gets its own synthetic PostgreSQL 16 service bound to loopback.

| Suite | Coverage |
| --- | --- |
| Python baseline | Application tests and the SQLite and PostgreSQL variants for shared stores and transactional appointments. Compiles the application and builds the backend image. |
| Tenant isolation | Workplace directory permissions, tenant boundaries and migration upgrade and downgrade. |
| Legacy migration | Synthetic import, legacy compatibility, schema rollback and restore. |
| Account lifecycle | Identity migrations, account isolation, sessions and recovery. |
| Workplace grants | Workplace invitations, concurrent acceptance races, permission ceiling, independent approval, withdrawal and directory cookie compatibility. |
| Clinic directory verification | Draft applications, file quarantine, independent super-admin verification, multi-practice offerings/pricing, X31 import quarantine, X32 isolation switch and continuity. |
| Provider discovery | Anonymous verified doctor search, bilingual alias/digit normalization, namesake comparison, canonical clinic QR links, withdrawal recovery, live schedule availability integration and 50-query relevance benchmark. |
| Doctor inventory | Bounded Africa/Cairo working hours, DST fold/gap validation, global doctor overlap exclusion, closure continuity, explicit reopening and p95 slot-view benchmark. |
| Booking authority | Single booking authority across online/phone/walk-in/assisted channels, 100-claim race safety, atomic moves (100 fault-injection rollbacks), 5-minute holds, changed-terms refusal, X30 lookup and p95/p99 latency benchmark. |
| Patient visits self-service | Guest slot selection across validated auth return, live fee/policy re-check, verified self-only `GET /me/appointments`, timeout pending reconciliation, Scenario 3 account-switch isolation and AI-offline direct P13 support tickets. |
| Privacy rights | Separated required vs optional consents, attributable contact correction preserving withdrawal, atomic one-time export download race, verified reissue, erasure with active visit continuity, scoped legal holds, non-overlapping retention rules (D04 boundary), T17 backup-restore tombstone replay and PII-free audit logs. |
| Clinic shift operations | Branch-scoped patient search with shared-phone non-merging, concurrent check-in single queue numbering, assigned-doctor start/complete separation of duties, opaque other-clinic busy intervals, idempotent cash collection, side-effect-free printable receipts, bounded refunds, and daily close variance approval with fresh MFA step-up. |
| Support case governance | Offline-assistant durable case intake with named owner and SLA deadline, delivery-failure transparency and `503` direct-contact fallback, overdue escalation to shift manager across closed shifts, internal staff notes isolated from contiguous patient reply sequences, temporary independently MFA-approved support grants (<= 30 min) with immediate revocation/masking on close or reassignment, revoked-staff notice denial (`T09`), notification opt-out/cancellation suppression (`T12`), and minimum pilot admin oversight (`A01`/`A04`/`A10`/`A11`/`A12`, `T21`). |
| Grounded clinic reception | Versioned receptionist configs, independent knowledge approval & immediate withdrawal purge, deterministic LangGraph supervisor over Egyptian Arabic/MSA/English/mixed tracks, live Feature 008/009 fee/slot read-back, proposal invalidation on correction, bound Feature 009 execution, clinic-switch isolation, durable staff handoffs, outage circuit-breaker fallback, PII-free usage metering and synthetic E01–E18 evaluation gates. |
| Queue updates | Single live released-slot waitlist matching (100 concurrent replays, explicit priority then creation order, 5-minute review-only offers into Feature 009), automatic outbox leasing/consumption and `inbox_events` deduplication, self-only pseudonymous live queue snapshots (`Cache-Control: no-store`, opaque peer projection, scoped stream cursors with snapshot reload on gap, immediate revoked-staff denial), consent-governed verified channel preferences, Cairo quiet-hours deferral, uncertain-acknowledgment reconciliation before retry, bounded 3-attempt exhaustion, cancelled-visit suppression, and credential-expiry reminders decoupled from public unpublishing. |
| Sandbox payment reconciliation | In-process sandbox hosted checkout and signed HMAC callback verification, durable `billing_inbox_events` deduplication and digest/amount-mismatch pause, 100-event duplicate/reorder safety without reopening expired holds, refund balance reservation lock (`settled + reserved <= captured`), independent fresh-MFA refund approval, original receipt traceability, and daily EGP electronic settlement separated from 012 cash drawer and expenses. |
| Local discovery | Ephemeral consent-gated nearby Haversine search with zero coordinate retention across 20 allowed/denied/interrupted searches, manual governorate/area fallback, non-overlapping branch insurance periods validated in `Africa/Cairo` time with explicit no-individual-coverage disclaimers, conditional 021 published reviews hiding unsupported rating filters when withdrawn, negative-authority checks (`401`/`403`/`404`/`412`), and RTL/LTR accessible G04 Nearby map-to-list focus sync. |
| Delegate patient access | Self-only P05 saved doctors (hiding unpublished/suspended doctors, restoring failed removals, removing on erasure, invisible to delegates), reviewed P04 family delegations (upload-only grants zero rights, independent fresh-MFA reviewer, explicit acting-as and beneficiary context through Feature 009 confirmation, booking-only cancel denial `403`, 20 concurrent revocation races with zero post-withdrawal reads or changes, T15 shared-phone non-inheritance, and FR-007 isolation from beneficiary privacy exports/visits). |
| Clinic subscriptions | Feature 019 covers owner-bound quotes, trials, renewal grace, replayed sandbox captures, serialized clinic quota checks, and billing and authority isolation. |
| Platform administration | Feature 020 covers independent decisions, fresh MFA, revision-based rollback, platform publication precedence and branding presets. Its suite runs the 019–020 PostgreSQL integration checks for appointment and privacy continuity. |
| Review and measure outcomes | Feature 021 covers completed-visit eligibility, independent moderation, protected review projection, fixed Cairo reporting periods and low-cohort suppression. |
| Approved calendar channel | Feature 022 covers consent and independent approval, signed offline callbacks, one receipt per event, payload withdrawal and isolation from booking and payment. This lane also runs the 021–022 integration tests. |
| Release and recovery rehearsal | Feature 023 covers revision-bound synthetic release evidence, fail-closed hold decisions, backup corruption and non-empty restore guards, outage canary (AI offline), cross-tenant/patient denial, and local p95 latency budgets. |
| Controlled pilot validation | Feature 024 covers synthetic 1/3/10 clinic cohort scorecards (independent 7-day and 50-confirmation gates, distinct denominators, low-cohort suppression, incident freeze) and PG16 two-branch/shared-doctor rehearsal with cash and support intake. This lane also runs the 023–024 integration tests. |
| Technical GEO and SEO | Verifies `GET /robots.txt`, `GET /sitemap.xml` (verified public clinics/doctors only, `hreflang`), `GET /llms.txt`, `GET /geo/render` semantic HTML + `JSON-LD` (`MedicalOrganization`, `FAQPage`, `MedicalClinic`, `Physician`, `BreadcrumbList`), and strict `404` + `noindex, nofollow` isolation on private and unverified routes. |
| Frontend | TypeScript checking and production build, Playwright application and dedicated feature suites through outcomes and the approved channel, isolated browser-to-backend verification and frontend image build. CI checks the subscription, administration, outcomes and channel bundles are absent by default and present when enabled. |
| Bilingual shell | Disjoint Playwright discovery, Arabic and English behavior, axe accessibility, screenshots and cold mobile performance. |
| Synthetic staging | Compose validation, proxy authentication, persistence across restart and PostgreSQL dump and restore. |

The PostgreSQL preparation step verifies the server major version and database identity, rotates the bootstrap password, and configures feature fixtures and their synthetic database markers. The baseline lane excludes the dedicated feature and integration suites. The migration lane materializes the checked-in synthetic reference into a separate legacy source database and gives its dedicated reader access to the fixture's appointment slots.

The shell job uploads proposed screenshots until reviewers approve and commit the Linux Chromium baselines under `frontend/shell-tests/snapshots/chromium/`. After that, CI checks for pixel differences and fails on missing snapshots without updating the baselines.

Use `actionlint .github/workflows/ci.yml` for local workflow validation. The workflow runs only when triggered in GitHub Actions. CI builds images for verification and keeps them local to the runner.

## Container scaffold

- `Dockerfile` builds a non-root Python image from the supported runtime manifest.
- `docker-compose.yml` defines local API and Streamlit UI services.
- `.dockerignore` excludes secrets, local runtime data, tests, notebooks, and scratch files.
- Compose binds published ports to localhost by default and requires `GEMINI_API_KEY` and `API_ACCESS_TOKEN`.
- Deployment schedule, FAQ content, conversation checkpoint and handoff queue are mounted/provisioned separately. Never copy the repository's historical schedule CSV into a deployment runtime directory.

Run `docker compose config --quiet` to validate Compose configuration. A container build requires Docker Desktop/the Docker daemon to be running.

## Continuous delivery/deployment (CD)

Automated deployment is intentionally not enabled. No hosting target, production network boundary, managed secret store, approved appointment data source, staffed handoff integration, or protected release environment has been configured yet.

Before adding a deploy job, decide:

1. Hosting target, network exposure, TLS/reverse proxy, and per-user authentication/authorization.
2. Approved current schedule source and how it is provisioned and persisted safely.
3. Secret management, authorization to access patient data, data retention/deletion, encryption, audit controls, and incident ownership.
4. Production database/checkpointer/queue strategy for transactional booking concurrency and multi-host operation.
5. Human escalation notification, staffed ownership, service hours/SLA, and case lifecycle.
6. Backup/restore and rollback plan with a documented post-deploy smoke check.

Once configured, deploy only from a protected branch/environment after CI success, publish an immutable image/artifact, and run authenticated readiness/smoke checks. Do not store credentials or patient data in repository files.
