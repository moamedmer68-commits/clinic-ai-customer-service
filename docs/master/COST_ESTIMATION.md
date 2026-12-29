# Cost scenarios and break-even

Assumptions only, no vendor quotes, exchange-rate forecast, tax advice or observed traffic. Use USD for infrastructure and a deliberately round planning conversion of EGP 50/USD. Replace with approved rates, actual processor terms and invoices before contracting. [Load model](PERFORMANCE_PLAN.md) assumes 1,200 monthly visits per clinic.

|Active clinics|Shared infrastructure USD/month|Infrastructure per active clinic USD/month|Main consumption drivers|
|---|---:|---:|---|
|10|250–650|25–65|Core replicas, worker, managed DB, backups, TLS edge, telemetry|
|100|700–1,800|7–18|Larger DB, failover, connection pooling and queue|
|1,000|3,500–10,000|3.50–10|Replicas, job concurrency, search and storage|
|10,000|25,000–90,000|2.50–9|Partitioned history, multi-zone throughput, on-call telemetry and transfer|

Exclude payroll, tax, support staffing, payment fees, external messaging, AI and enterprise commitments from this table. Use the midpoint only as a sensitivity input. ADR allowances overlap infrastructure. Do not add twice.

## Assisted cost

Per conversation forecast = (input tokens × input rate + output tokens × output rate + embedding tokens × embedding rate) / 1,000,000 + tool and retry cost. An illustrative four-turn conversation uses 8,000 total input at $0.50/M, 1,500 output at $4/M, 2,000 embedding at $0.10/M and $0.0018 overhead, yielding **$0.012**. Sensitivity $0.003–0.05. Charge all attempts including failures to internal cost. Divide by distinct assisted threads and separately by committed assisted visits. Pre-ingestion and monthly refresh cost extra.

At 20% assisted usage, 240 conversations × $0.012 = $2.88 per clinic/month. At 100 clinics with $1,250 shared spend, add $2.88 AI, assumed $3 email/communications and $4 variable support to $12.50 infrastructure. Direct cost **$22.38 or EGP 1,119 per active clinic**. One extra $0.02 SMS per visit adds $24/month and can wipe out Basic margins. Use paid channel bundles.

## Illustrative monthly break-even

Let N include free active clinics. Net contribution = N × (blended revenue per active clinic − non-infrastructure variable cost) − shared infrastructure − fixed team/overheads. Assume EGP 180,000 monthly fixed operations excluding infrastructure, no annual discounts, no transaction revenue, no unrecovered payment fees and no acquisition cost. Base variable EGP 494 = ($2.88 + $3 + $4) × 50. Approximate break-even is the ceiling of fixed plus infrastructure divided by unit contribution. Check the infrastructure bracket after solving.

|Scenario|Blended revenue / variable EGP|Shared monthly EGP|Required active clinics|Interpretation|
|---|---|---:|---:|---|
|Paid-heavy, Professional mix|2,300 / 494|62,500|135|Assumes capacity remains in the 100-clinic band through 135. Validate experimentally.|
|20% free, 30% Basic, 40% Professional, 10% Premium|1,842 / 494|90,000|201|1,842 = 297 + 996 + 549. Recheck at 200-clinic load.|
|Low conversion, high usage|1,100 / 850|337,500|2,070|At this volume re-quote infrastructure. This is a lower-confidence sensitivity case.|
|Uncapped communications|1,100 / 1,694|Any|None|Negative contribution, require pricing or spend changes.|

At 100 active clinics on the middle mix and EGP 62,500 infrastructure the monthly result is 134,800 − 242,500 = **−107,700 EGP**. Free mix and assistant usage are independent stress assumptions. Cap by actual entitlements in the forecast. Each USD 0.01 increase in per-chat usage cost at 240 threads adds EGP 120/clinic/month. Measure acquisition, churn, support burden, collection failures and annual discounts before using these figures for investment decisions. Build effort is tracked in [person-weeks](IMPLEMENTATION_ROADMAP.md), separate from recurring spend.
