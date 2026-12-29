# Interface contract · 018 · Delegate patient access

GET/POST /me/delegations shows scoped rights or accepts a review request. DELETE /me/delegations/{id} withdraws authority. GET /me/favorites and PUT/DELETE /me/favorites/{doctor_id} are self only. POST B/appointments requires the delegation reference and explicit beneficiary. Return no details on revoked or guessed references.

## Transport and access

Families · ME, APT. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| P04 Family access `/me/family` P | ME subject, relationship, authority evidence, scope and expiry | Request delegation → review state, revoke or choose subject | grants → explain eligibility → revalidate → active or pending | Decide. Pending, expired and revoked grants cannot book. Active subject visible through receipt. |
| P05 Favorites `/me/favorites` P | ME CAT saved doctors and current availability links | Open G05, remove or browse | list → search prompt → restore removal on failure → updated list | Find. Unpublished doctor cannot expose old details. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X18 Family booking | 7 P2 | Reviewed authority and expiry | Revoked authority blocked on next action, no inherited transcript |
