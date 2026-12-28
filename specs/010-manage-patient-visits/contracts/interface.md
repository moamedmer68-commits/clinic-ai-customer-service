# Interface contract · 010 · Manage patient visits

GET/PATCH /me handles permitted profile fields. GET /me/appointments returns scoped summaries. GET B/appointments/{id} returns receipt and allowed actions. Reuse 009 POST B/appointments, cancel, reschedule and POST /operations/lookup. Route POST /tickets to 013 with category and minimal reference. Distinguish held, unresolved and confirmed.

## Transport and access

Families · ME, APT, HELP. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| B01 Select visit `/book/:offering` G/P | CAT SCH type, branch, duration, price, date, time | Choose slot → B02 via I01 as needed, change G05 or sign in to join P07 | load days → next date → refresh slots → chosen ID | Time. Selecting a public slot promises no reservation. Recheck after authentication. |
| B02 Review visit `/book/review` P | ME SCH APT subject, location, full date, amount, policy, optional hold expiry | Confirm → B03, edit B01 or leave | validate → choose slot → refresh terms → receipt | Decide. Consent and quote tied to selection. One deliberate submit yields one visit. |
| B03 Receipt `/visits/:id/receipt` P | APT CAT status, reference, branch map link, time, payment terms | Manage → B04, directions or dashboard | reconcile → return P01 → check status → confirmed summary | Detail. Only server-confirmed records show success. Refresh never posts. |
| B04 Visit `/visits/:id` P | APT FIN Q state, subject, directions, permitted actions, payment | Manage → B05 or B06, queue P08, history P02 | load record → go to visits → retry read → current status | Detail. Completed and cancelled visits have no edit command. |
| B05 Move visit `/visits/:id/move` P | SCH APT original, replacement times, policy and difference | Confirm move → B03, back B04 | refresh options → retain original → conflict and reload → successor | Time. Show final comparison before committing. Failed replacement preserves original. |
| B06 Cancel visit `/visits/:id/cancel` P | APT FIN policy, fee effect, optional reason | Confirm cancellation → B04, keep visit | quote impact → no longer eligible → refresh state → cancelled | Decide. A pending refund is distinct from a completed refund. |
| P01 Dashboard `/me` P | ME APT MSG next visit, required action, upcoming rows and notices | Open B04, search G02 or help P13 or assistant P09 | visit skeleton → find doctor → retry → next visit | Detail. The next upcoming visit is visible before promotional content. |
| P02 Appointments `/me/visits` P | APT date, clinic and state filters, upcoming and past records | Select B04, rebook B01 or review P06 | row shapes → clear filters → retry → sorted records | Work. Only authorized subjects appear across clinics. Past prices remain unchanged. |
| P03 Onboarding and profile `/me/profile` P | ME verified contact, name, preferred language, optional preferences | Save → previous screen, skip optional fields | existing data → complete essentials → correct errors → saved | Form. Updating verified contact requires a fresh challenge. No clinical questionnaire. |
| P13 Customer support `/me/help` P | HELP issue category, clinic if needed, minimized description and ticket timeline | Submit → case status, reply or close | tickets → new issue → preserve safe draft → case ID | Talk. Acknowledgment is distinct from human response. No automatic transcript sharing. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
