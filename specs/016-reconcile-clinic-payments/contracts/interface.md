# Interface contract · 016 · Reconcile clinic payments

POST B/checkout takes invoice, hold, expected amount and replay key, returns hosted reference and pending status. POST /callbacks/payments/{provider} acknowledges matching duplicates. GET /me/payments is self only. POST B/refunds and POST B/refunds/{id}/approve require original payment, balance, amount and reason with fresh independent approval. POST B/expenses and B/close reuse the daily journal. GET /admin/payments masks exceptions.

## Transport and access

Families · FIN, RPT, ADM. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| P14 Payment history `/me/payments` P | FIN filter, amount, receipt, deposit, refund state | View receipt, dispute P13 | load ledger → no payments → refresh → current balance | Work. Display currency and pending refunds separately. |
| P15 Checkout `/visits/:id/pay` P | FIN APT balance, terms, hosted payment destination | Pay → server status B04, cancel return | verify due → already settled → retrieve status → paid or pending | Decide. Browser redirect cannot mark a payment paid. |
| F01 Collection `/work/payments` R F O M | FIN APT reference, amount due, method, previous attempts | Record payment → F02, lookup or reconcile | check due → settled → verify status → recorded | Decide. Retry returns same payment. Cash receipt and online settlement are distinct. |
| F02 Receipts and refunds `/work/receipts/:id` F R O M | FIN ledger, paid total, receipt, refundable balance | Issue or reprint receipt, request refund if permitted | ledger → no receipt → retrieve status → document or pending refund | Detail. Reprint creates no financial event. Reject over-refund. |
| F03 Daily close `/work/close` F O M | FIN RPT shift, expected cash, recorded expenses, refunds, counted amount | Reconcile → locked report, record expense or request correction | calculate → zero activity → resolve mismatch → closed | Work. Difference requires explanation and attributed approval. Edits leave adjustment history. |
| A06 Payment monitoring `/admin/payments` A | FIN ADM redacted events, failed settlements and reconciliation exceptions | Investigate exception, refer to support | feed → clean ledger → retry stale read → status reconciled | Work. No raw card or patient data. Viewing cannot trigger a charge. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X20 Online payments | 11 P2 | Provider agreement, invoice and signed receipt | Only verified amount and reference settle a single invoice |
| X21 Appointment deposits | 11 P2 | Hold, invoice, refund policy | Expired capacity never reclaimed by callback |
| X22 Refund management | 11 P2 | Captured balance and dual approval | Partial total ≤captured amount with one receipt per reversal |
