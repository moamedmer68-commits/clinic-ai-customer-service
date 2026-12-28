# Risk and decision register

Likelihood and impact are qualitative planning judgments. H high, M medium, C critical impact. The named roles are proposed owners, not confirmed staff. Review at every phase exit and after incidents.

|ID|Risk and trigger|Likelihood/impact|Owner, prevention and signal|Containment and release gate|
|---|---|---|---|---|
|R01|Private data appears outside scope|M/C|Security, forced policies and automated two-tenant tests|Suspend affected access, preserve restricted evidence. T14 and incident review.|
|R02|Same practitioner imported twice or two simultaneous bookings|H/C|DB lead, licence reconciliation, global interval constraints and daily overlap check|Quarantine identity, halt schedule, staffed rebooking. T01–03.|
|R03|Legacy store or timezone ambiguity|H/H|Migration owner, signed source manifests and conversion preview|No cutover until every occupied slot reconciles. T16.|
|R04|AI invents an action or exposes knowledge|M/C|AI lead, sourced replies, restricted tool set and sealed cases|Disable new inference and invalidate pending proposals, investigate every false receipt. T04, T23.|
|R05|Provider downtime disables direct service|H/H|Backend owner, separated health, bulkheads and outage canary|Disable failing integration, preserve manual flow. T10.|
|R06|Unapproved processing, marketing or transfer|M/C|Privacy lead, purpose map, processor and counsel sign-off|Block affected purpose and region. Check [legal review](SECURITY_AND_PRIVACY.md).|
|R07|Handoff or urgent closure goes unstaffed|M/H|Clinic manager, on-call roster and overdue-case alerts|Display accurate availability, stop new slots, phone outreach and shift reconciliation. T08, T12.|
|R08|Charge, callback or refund differs from ledger|M/C|Finance lead, signed event inbox and daily comparison|Pause new collections, reconcile and review refunds. T11.|
|R09|Poor bilingual usability, inaccessible controls|M/H|Design lead, field study and accessibility review|Block affected flow, provide staffed alternative and repeat T22.|
|R10|Single worker or hot clinic saturates shared DB|M/H|SRE, process pools, lease queues, per-tenant budgets|Shed optional work, scale after capacity review, repeat T24.|
|R11|Backup unusable or deleted data resurfaces|M/C|DBA and privacy lead, isolated restore and deletion journal|Fence restored system until T17 and T20 pass.|
|R12|Variable AI and channel cost exceeds plan|H/H|Product and finance, cost alerts and pre-authorised limits|Stop optional usage at cap. Reprice with measured consumption. T19.|
|R13|Scope expansion delays safe pilot|H/H|Product owner, signed MVP and independent specs|Keep optional feature flags off, re-estimate after 001 and first rehearsal.|
|R14|Doctor credentials expire or reviews mislead|M/H|Verification lead, expiry checks and report moderation|Unpublish affected facts, review existing visits and notify authorised staff. T21.|
|R15|Temporary privileged support becomes permanent|M/C|Security, ticket-bound grant and expiry monitor|Revoke sessions, investigate affected records, repeat T09.|
|R16|Clinics choose not to pay at assumed price|H/H|Commercial lead, willingness-to-pay interviews and cohort margin review|Limit subsidised expansion, change packaging before wider release.|

## Product owner decisions and missing requirements

The owner approved D01 and D02 for Feature 001 development on 2026-12-27.
See the [ratification record](OWNER_RATIFICATION_0.2.0.md) for the approved scope.
The [2026-12-28 local decision](OWNER_RATIFICATION_0.3.0.md) authorizes synthetic
development inputs and provisional scheduling policies for Features 007 and 008.
The table retains outstanding decisions for broader use.

|Decision|Working assumption now|Evidence or approval required by|
|---|---|---|
|D01 Scope and brand|Manual booking pilot first, CareDesk working identity, separate optional AI beta|Owner approves pilot scope, original design direction, historical roadmap precedence and guardrails before task generation|
|D02 Identity and governance|Direct signup, browser cookie transition alongside bearer compatibility, mandatory privileged MFA, named independent reviewers|Owner and security before 002–004. Ratify or replace placeholder constitution separately.|
|D03 Booking rules|EGP, Africa/Cairo, 60-day horizon, 5-minute maximum hold, same-branch pilot moves, free unpaid changes before start, proposed 15-min no-show grace|Clinic approval of policy, follow-ups, buffers, identity evidence, schedule and downtime procedures before 4–6|
|D04 Legal and hosting|No assumption of lawful processing, transfer or marketing permission|Qualified counsel and controller decisions on permits, data rights, consent, dependents, retention, vendors, breach process, evidence and region before relevant data use|
|D05 Staffing and continuity|Clinic owns case resolution and emergency changes|Named SLA, approved public contacts, shifts, on-call and patient continuity before pilot|
|D06 AI|Disabled for new clinics until approved|Owner approves corpus, evaluation budget, provider agreement and live synthetic proof before enabling 9|
|D07 Money|Pilot cash, no platform fees, test tier prices|Owner, accountant and counsel approve receipts before pilot, merchant and refund terms, payer, tax and provider before 11|
|D08 Operations|RPO 5 min, RTO 60 min, 99.9% core, synthetic rehearsals|Funded capacity, named release target, reviewed residual risks and explicit approval for each release wave|
|D09 Expansion|No clinical diagnosis, native, recording or telemedicine launch commitments|Separate country and connector approval after demand and compliance review|

Open production inputs do not prevent planning against synthetic fixtures. They do prevent activation of their dependent services. Do not treat silence, an existing demo or this document as authorisation.
