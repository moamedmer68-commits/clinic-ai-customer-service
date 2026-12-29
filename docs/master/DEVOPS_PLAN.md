# Delivery and recovery operating plan

Future runbook only. [Baseline evidence](REPOSITORY_AUDIT.md) · [Migration controls](DATABASE_MIGRATION_PLAN.md) · [Capacity](PERFORMANCE_PLAN.md)

|Environment|Entry and isolation|Exit evidence|
|---|---|---|
|Local|Disposable, no inherited .env, synthetic PostgreSQL and stubbed provider, pinned runtime manifests, separate ports and writable volumes. SQLite for legacy fixture replay only.|Documented startup and teardown, no external requests|
|CI|Ephemeral PostgreSQL 16, migration owner and restricted runtime role, synthetic tenant pair, no live model tokens|Contract diff, test counts and artefacts scrubbed of credentials, schema upgrade and recovery proof|
|Staging|Isolated account, secrets, domains, delivery sink, synthetic full-size DB, production-like proxy and worker count, denied outbound except approved sandboxes|Recovery timestamps, load and outage report, bilingual clinic sign-off|
|Production|Approved region and processors, private DB and file access, separate operator origin, replicated app, managed failover, encrypted backups, audited access|Owner approval, named on-call and privacy officer, capacity headroom and signed rollback plan|

## CI and promotion

1. Extend [existing CI](../../.github/workflows/ci.yml) with lockfile review, secret and dependency checks, type checks, Python tests, isolated PostgreSQL policies under the real runtime role, UI build, visual/keyboard tests, Playwright against isolated backend, AI offline gates, schema and API compatibility.
2. Build non-root immutable Docker images for API and frontend. Worker uses the same backend digest. Explicitly package new modules, migrations and locale data. Exclude dotenv, raw schedules, notebooks and runtime volumes. Produce SBOM, scan, sign and retain provenance. Reject critical unresolved findings.
3. Validate both patient route allowlists in Vite and Nginx. Preserve blocked staff and service endpoints. TLS termination and renewal alerts, redirect HTTP, limit body and request times, control forwarded headers, explicit CORS, no buffering on approved streams. Apply private no-store, rate limits, safe headers and content restrictions. Test proxy and direct route parity.
4. Promote the tested digest to isolated staging. One privileged migration runner holds the release lock, applies reviewed additive changes, checks row-policy coverage and backfill ledgers, then exits. Application instances cannot change schema. Exercise previous and current clients concurrently. Delay destructive contract changes to a later approved release.
5. Require explicit production authorisation and named rollback lead. Canary by clinic, compare cohort health and receipts. For a new pilot use [phase 15 gates](IMPLEMENTATION_ROADMAP.md). For regular releases increase 5%, 25%, 100% after a full busy period and sufficient traffic. Pause on isolation, financial or SLO failure. Restore previous compatible digest and flags, drain workers, preserve durable receipts. Never reverse a persisted booking by container rollback.

## Service operation

Propose /health/live for process only, /health/ready for required configuration, schema compatibility, DB availability and core booking authority. Separate internal /health/ai, /health/worker and dependency panels. Never expose credentials or raw failure text. Graph, SMS and checkout outages must leave manual cash booking routable. Drain in-flight commands on shutdown. Reclaim expired job leases with idempotent receipts.

Use structured JSON and traces across edge, DB, worker and provider with random correlation ID, release, route template, status class, safe reason and duration. Restrict tenant diagnosis to approved dashboards. Never tag high-cardinality patient or tenant IDs in shared metrics. Track authentication denials, timeouts, deadlocks, stale confirmations, queue depth, provider costs, cancellations and successful commits. Deduplicate errors by stack signature without captured frame values.

|Signal|Threshold and owner|Action|
|---|---|---|
|Scope mismatch, duplicate receipt or corrupt mapping|Any confirmed incident, security and engineering|Stop affected capability and start privacy runbook|
|Core availability or latency|5xx >1% for 5 min or booking p95 >750 ms for 10 min, SRE|Review last change, pool and lock waits, shed optional work, roll back if correlated|
|DB recovery lag|Archive age >3 min warning, >5 min critical, DBA|Repair archive, restrict risk and escalate RPO breach|
|Worker or delivery|Oldest urgent due >60 s or terminal receipt missing, operations|Check leases, destination and circuit, staffed follow-up. Retry after status check only.|
|Provider failure|Five consecutive failures or high sustained latency, AI lead|Open breaker, display direct path, canary half-open with synthetic input|
|Financial mismatch|Any unreconciled duplicate or unexplained daily variance, finance|Stop settlement changes, compare callback inbox and provider report|

For retryable deliveries use jittered 1, 5, 15 and 60 minute intervals bounded by business expiry. Authentication and unknown delivery outcomes require investigation. One worker must not monopolise another clinic's service. Set per-tenant concurrency cap, priority lanes and a restricted dead-letter review with reason and replay authorisation.

## Disaster recovery exercise

Proposed RPO ≤5 minutes and RTO ≤60 minutes for core appointments and identity, approved before pilot. Nightly encrypted base backups plus continuous WAL archiving, isolated immutable copies and monitored recovery lag. Back up configuration, object versions and required key recovery separately. Check [PostgreSQL recovery prerequisites](https://www.postgresql.org/docs/16/continuous-archiving.html). Do not promise zero data loss.

Each month restore a sampled backup into a clean private environment, quarterly rehearse a full failover and region loss subject to location approval. Record start, last durable event and service recovery times. Fence the old writer, pause outbound jobs, restore verified base plus logs to chosen instant, recover keys and objects, apply revocations, holds and erasure tombstones. Compare signed counts, active overlaps, appointments, receipts and pending notifications with independent references. Reconcile the possible loss window with clinic staff and payment provider before releasing affected slots. Test denial as well as an authorised booking and check that stale events cannot send. Operations and privacy owners sign resumption, then reopen one cohort and monitor. If tests fail keep writes closed, use a controlled temporary desk log and reconcile each action under dual review. Preserve evidence without patient material.
