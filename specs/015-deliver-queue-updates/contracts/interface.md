# Interface contract · 015 · Deliver queue updates

POST B/waitlist and POST B/waitlist/{id}/accept, /decline or /leave require subject access. GET /me/queue/{id} returns own number, position, range and as_of. GET B/queue/events is staff scoped. Reauthorise reconnects and close on revocation. GET/PUT /me/notification-preferences controls purpose and channel. POST B/delay-notices returns eligible count, never proof of delivery.

## Transport and access

Families · Q, MSG. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| P07 Waiting list `/me/waiting` P | Q SCH preferences, branch, date range, offer expiry | Accept → revalidate B01 then B02, edit window or leave | check offers → join → expired refresh → enrollment status | Decide. Offer acceptance alone never creates a confirmed appointment. |
| P08 Live turn `/visits/:id/queue` P | Q own token, people ahead, delay range, last update | Refresh, return B04 or request help | connecting → check-in guidance → stale timestamp → current turn | Detail. No peer names or precise unsupported wait promise. |
| P11 Notifications `/me/notifications` U | MSG inbox, read state, channel preferences, quiet hours | Open authorized item, mark read or adjust preferences | inbox → preferences → retry → unread count | Work. Recheck access on every deep link. Channel opt-out is reflected after refresh. |
| R04 Waiting room `/work/queue` R M D O | Q APT waiting, called, in service, delay and clinician availability | Call next, mark arrival or record delay | sync → clear room → stale refresh → updated turn | Work. Concurrent call attempts advance one ticket. Public-facing number hides identity. |
| R07 Internal notices `/work/inbox` staff | MSG branch alerts, assignments, delivery status and routing preferences | Open permitted record, acknowledge, update preferences | refresh → caught up → reconnect → receipt | Work. Revoked staff cannot follow an old notification. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X01 SMS notifications | 10 P2 | Consent, sender and receipt adapter | No appointment detail on lock screen, opt-out stops retry |
| X02 Email reminders | 10 P2 | Verified contact and bounce handling | One local-time reminder, suppressed after cancellation |
| X03 Web push | 10 P2 | Device binding and permission | Revoked device receives nothing |
| X10 Automatic waitlist offers | 10 P2 | Opt-in range, outbox, live slot | Oldest matching eligible first within published priority, expired offer never commits |
| X11 Live wait estimate | 10 P2 | Queue timestamps and baseline sample | Show range and freshness, hide below 20 comparable visits or high error |
| X12 Digital queue numbers | 10 P2 | Check-in, atomic numbering | One number per arrival, no patient names on display |
| X13 Doctor delay alerts | 10 P2 | Confirmed delay and consent | Send once per revision, suppress after completion |
| X33 Credential expiry reminders | 10 P2 | Credential dates and staff ownership | Expired data removed from public results even if reminder fails |
