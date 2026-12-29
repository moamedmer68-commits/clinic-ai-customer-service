# Capacity and performance validation

All numbers are design assumptions, not benchmarks. Size by both hot doctors and total practices. Recalculate using anonymised pilot percentiles every month. [Cost sensitivity](COST_ESTIMATION.md) uses the same volume model.

## Load model

Assume 2 branches and 5 distinct doctors per clinic on average, 40 confirmed visits per clinic per day, 30 service days/month, 10 discovery sessions per confirmation and 8 dynamic requests per session. Add 20 staff/management calls per visit. This gives 4,000 dynamic requests per clinic/day excluding media, long-lived streams and model calls. Concentrate activity in ten hours and multiply by 5 for aggregate peak. Assume 20% of visits involve one assisted conversation of 4 turns when enabled. Use a separate provider budget, local stubs for load. Estimates rounded up for capacity.

|Clinics|Visits/day|Visits/month|Peak dynamic requests/s|Peak confirmations/s|AI conversations/day if on|Topology to evaluate|
|---|---:|---:|---:|---:|---:|---|
|10|400|12,000|6|1|80|Two small API replicas for production failover, worker, managed PG, simple polling|
|100|4,000|120,000|56|1|800|Scale workers separately, pooler if needed, hot directory caching, HA DB|
|1,000|40,000|1,200,000|556|6|8,000|Read replicas for reporting, queue sharding, central limits, CDN, time-partition history|
|10,000|400,000|12,000,000|5,556|56|80,000|Regional read projections, fair worker pools, precomputed aggregates, dedicated scheduling authority if measured|

At 10,000 clinics 60 days × 5 doctors × 12 slots/day × 10,000 ≈36 million candidate slots before alternate services or shared doctors. Benchmark the actual interval exclusion index and publication horizon. Assume two connected desks per clinic plus 20% of today's patients simultaneously tracking queues for a stress ceiling of 100,000 streams. Test separately from peak HTTP. Do not extrapolate one-node capacity from this arithmetic.

## Service objectives and proof

|Measure|Pilot threshold|Validation|
|---|---|---|
|Core availability|≥99.9% per rolling 30 days, count user-visible failures including planned downtime|Multi-zone synthetic search and isolated synthetic transaction plus request error ratio. AI health separate.|
|Directory and availability|p95 ≤500 ms search, ≤350 ms slots, p99 <1 s both|AR/EN mixes, cold and warm cache, restrictive and broad filters, inspect query plans on synthetic cardinalities|
|Authorised directory read|p95 ≤300 ms|Two users, ten clinics and a deliberately reused connection|
|Booking/cancel/move API|p95 ≤750 ms, p99 ≤1.5 s, no duplicate or overlapping commits|From edge receive to committed response. Track expected conflicts separately from failures and report their latency too.|
|Error and durability|Unexpected 5xx <0.1% at forecast peak, zero missing receipts during normal retries|Verify client outcomes against history and outbox ledger. Inject lost responses and worker restarts.|
|AI|Assisted turn p95 ≤5 s, deterministic response ≤1 s|Separate live approved synthetic test, stub provider slowdown in resilience suite. [Evaluation](AI_EVALUATION_PLAN.md).|
|Desk freshness|p95 ≤5 s stream, ≤15 s polling, show stale badge by 20 s|Reconnect with event gaps, revoke role and close browser tab|
|Job lag|p95 ≤30 s from due time to first attempt, no silent exhausted jobs|Queue outage, replay and delivery status reconciliation|
|Mobile experience|p75 LCP ≤2.5 s, INP ≤200 ms, CLS ≤0.1, initial public JS target ≤200 KiB compressed|Mid-range Android, constrained 4G, AR/EN, cold fonts, synthetic plus consented aggregate field sample|

Future load suite seeds matching cardinalities and skews half of demand to 5% of doctors. Warm 10 min, sustain target 45 min, spike 2× for 10 min, soak 8 h at 70%, recover within 5 min. Test each request class with ≥1,000 observations, run a separate 100-contender collision test. Disconnect provider, restart one API and saturate one tenant. Require unaffected tenants within the same latency budget at forecast load and bounded 429/503 under overload. Record versions, p50/p95/p99, connection waits, locks, heap, GC, CPU, plan regressions and outbox age. Stop on correctness failure.

Pool budget example for DB max 120 connections with 30 reserved for maintenance and failover. Six API processes × 8 plus four workers × 6 = 72, leaving 18 headroom. Include overflow in the cap. Scale only after recalculation. Use short transaction scopes, statement deadlines, bounded waiting and verified reset. Investigate p95 pool wait >50 ms, CPU >70% for 15 min or queue backlog >60 s before adding replicas. Bound list queries with keyset indexes. Inspect EXPLAIN on synthetic staging, watch N+1 and index growth. Cache only published projections for ≤60 s with synchronous eligibility invalidation. Use live primary reads for booking, auth, payment and privacy.
