# Interface contract · 008 · Publish doctor inventory

GET/PUT B/hours accepts local recurrence, zone and version. POST B/exceptions/preview returns own affected counts and opaque conflicts. POST B/exceptions rechecks before commit. GET B/slots accepts service and up to 31 local dates. Return slot, doctor, start, end, zone, slot version, pricing ID and revision, amount, currency and policy version. No foreign location or holder.

FR-007 requires a deliberate, authorized reopening. Revalidate eligible future inventory under the scheduling lock and preserve existing visit facts. FR-003 requires the confirmed closure outcome and an accountable resolution list in the authorized branch scope. After an interrupted request, check the recorded closure in GET B/exceptions/{id} if its ID is known, or list branch outcomes with GET B/exceptions. An identical command can be replayed with the original `Idempotency-Key` and `If-Match` after reauthorization.

| Operation | Local contract |
| --- | --- |
| GET B/hours | Scoped branch labels, zone, current revision, assignments, service terms and dated weekday windows. An authorized receptionist sees clinician and service choices for the calendar, without editable recurrence. A doctor accesses assigned work. |
| PUT B/hours | Replace one dated assignment's weekly rules with `{assignment_id, zone, rules}` and `If-Match` / `Idempotency-Key`. Return revision and count of currently published offers. |
| POST B/exceptions/preview | `{kind, starts_local, ends_local, starts_offset?, ends_offset?, reason_code, assignment_id?}`. Returns a time-limited `preview_id`, revision, count and status groups. An ambiguous civil time returns the field and possible offsets. |
| POST B/exceptions | Submit the same intent with `preview_id`, `If-Match` and `Idempotency-Key`. Recheck actor, branch, revision and impact. Return recorded exception and responsible cases. |
| POST B/exceptions/{id}/reopen | Submit explicit reopening plus `If-Match` / `Idempotency-Key`. Include the exception's `assignment_id` for a closure scoped to one doctor. |
| GET B/slots | `service_id`, `start_date`, `end_date` are required. Return currently eligible, advisory slot IDs, scope labels and effective EGP terms. The maximum inclusive range is 31 local dates. |

## Transport and access

Families · SCH. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| D03 Appointment calendar `/work/calendar` D R M O | SCH APT day or week, authorized clinician lanes, time and statuses | Open R03, book R02 or configure D04 | grid → next open day → refresh → synchronized agenda | Time. Conflicts denied across all clinics. Moving a visit works without dragging. |
| D04 Working hours `/work/hours` D M O | SCH ORG weekly rules, branch zone, holidays, exceptions and impact | Preview then save, add closure D05 | rules → add period → conflict correction → updated slots | Form. Reject overlapping rules, expose affected appointments before applying. |
| D05 Emergency closure `/work/closures` D M O | SCH APT MSG period, impacted appointments, recovery options and notice preview | Confirm closure → recovery list, back D03 | calculate → block free time → changed count re-review → recorded | Decide. No further bookings in closure. Track each affected visit and notification separately. |
| B01 Select visit `/book/:offering` G/P | CAT SCH type, branch, duration, price, date, time | Choose slot → B02 via I01 as needed, change G05 or sign in to join P07 | load days → next date → refresh slots → chosen ID | Time. Selecting a public slot promises no reservation. Recheck after authentication. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

The screen inventory describes the shared destination across features. In 008, D03 provides the scheduling and authorized availability portion, and B01 provides advisory slot selection. Later appointment and queue commands remain outside the SCH slice. Use synthetic fixtures for existing visits and cases during closure acceptance as described in the [quickstart](../quickstart.md).
