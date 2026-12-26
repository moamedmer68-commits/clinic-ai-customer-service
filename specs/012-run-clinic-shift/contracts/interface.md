# Interface contract · 012 · Run a clinic shift

GET B/appointments and GET/POST B/patients use masked clinic references. POST B/appointments/{id}/transition checks expected state and role. GET B/queue shows authorised arrivals. POST B/invoices and POST B/cash accept an invoice reference, EGP minor amount and key. GET B/receipts returns printable proof. POST B/close restricted to authorised owner, manager or accountant, with separate step-up approval for variance.

## Transport and access

Families · APT, Q, FIN. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| D01 Doctor agenda `/work/doctor` D | APT SCH clinic, branch, next patient, agenda and busy intervals | Open R03, calendar D03 or close time D05 | refresh → free day → stale → current list | Work. Other clinic occupancy reveals only busy time. |
| D06 Patient directory `/work/patients` D R M O | APT minimal identity match, visit history in authorized scope and consent flags | Open R03, register R02 if permitted | lookup → no match → refine → scoped results | Work. Shared phone cannot merge identities or expose other branches. |
| R01 Reception desk `/work/today` R M O | APT SCH Q branch time, search, availability, arrival list and actions | Check in → R04, call booking R02 or handoff R05 | day rows → book → stale refresh → arrival status | Work. Selected visit can be checked in via keyboard, with duplicate submission prevented. |
| R02 Telephone or walk-in `/work/book` R M O D | APT SCH patient lookup, provisional contact, source, clinician, slot, fee, review | Read back and confirm → R03, cancel or return R01 | lookup → create local record → conflict repick → reference | Form. No implicit account claim or overbooking. Doctors cannot create provisional identities. |
| R03 Visit operations `/work/visits/:id` R M D O | APT SCH state, verified patient match, allowed changes, history | Advance attendance, reschedule, cancel, mark no-show or collect F01 | load → return today → reload changed version → timeline | Decide. Only permitted transitions visible. Failed move leaves original. Doctor sees assigned patient only. |
| R04 Waiting room `/work/queue` R M D O | Q APT waiting, called, in service, delay and clinician availability | Call next, mark arrival or record delay | sync → clear room → stale refresh → updated turn | Work. Concurrent call attempts advance one ticket. Public-facing number hides identity. |
| F01 Collection `/work/payments` R F O M | FIN APT reference, amount due, method, previous attempts | Record payment → F02, lookup or reconcile | check due → settled → verify status → recorded | Decide. Retry returns same payment. Cash receipt and online settlement are distinct. |
| F02 Receipts and refunds `/work/receipts/:id` F R O M | FIN ledger, paid total, receipt, refundable balance | Issue or reprint receipt, request refund if permitted | ledger → no receipt → retrieve status → document or pending refund | Detail. Reprint creates no financial event. Reject over-refund. |
| F03 Daily close `/work/close` F O M | FIN RPT shift, expected cash, recorded expenses, refunds, counted amount | Reconcile → locked report, record expense or request correction | calculate → zero activity → resolve mismatch → closed | Work. Difference requires explanation and attributed approval. Edits leave adjustment history. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
