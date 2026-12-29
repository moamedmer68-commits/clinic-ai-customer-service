# Interface contract · 021 · Review and measure outcomes

POST B/appointments/{id}/review returns pending state. POST /reviews/{id}/reports opens moderation. POST /admin/moderation/{id}/decision needs reviewer and reason. Route appeals via 013 tickets pending explicit appeal contract. GET B/reports/{attendance,revenue,performance}, GET C/reports/usage and GET /admin/reports/{growth,cost,settlement} return aggregates, freshness and suppression indicators. No raw transcript or patient drill-down.

## Transport and access

Families · REV, RPT, ADM. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| D07 Performance `/work/performance` D O M F | RPT attendance, no-show rate, volume, authorized revenue, trend range | Drill into period, filter by branch | calculate → insufficient sample → retry → totals | Trend. Doctors see own statistics and accountants see finance-only summaries. |
| D08 Reviews `/work/reviews` D O M | REV aggregate, verified comments, moderation status | Flag for moderation, filter ratings | load → no published reviews → retry → report received | Work. Doctor cannot remove criticism or see private reviewer identity. |
| P06 Verified review `/visits/:id/review` P | REV APT eligible visit, rating, text, privacy preview | Submit → moderation state, cancel | eligibility → terms → correction → pending | Form. One review per eligible completed visit. Never publish patient identifiers by default. |
| A08 Platform analytics `/admin/analytics` A | RPT aggregate visits, conversion, adoption and date range | Filter segment, inspect trend | aggregate → suppressed cohort → retry → trend | Trend. Small cohorts suppressed across filters and exports. |
| A09 AI usage `/admin/ai` A S | RPT ADM usage, cost assumptions, latency, budget and failure rates | Investigate variance, adjust limit A05 | aggregate → no traffic → delay warning → totals | Trend. Exclude transcript text. Identify estimated costs and reporting period. |
| A14 Moderation `/admin/reviews` A S | ADM REV flagged content, reason, eligibility and prior actions | Decide visibility with reason, refer complaint | reports → clear queue → changed status → decision | Work. Reviewer receives only necessary context. Moderation is auditable. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X23 Verified reviews | 12 P2 | Completed visits, moderation, legal review | One review per completed visit, remove sensitive content, allow appeal |
