# Interface contract · 003 · Secure account lifecycle

POST /auth/register returns active self and a new session. POST /auth/login returns a challenge when required. POST /auth/reset/request gives a neutral acknowledgement, /auth/reset/confirm consumes proof once. GET /me/sessions masks devices, DELETE /me/sessions/{id} acts on self only. GET/PATCH /me cannot grant a role. Bind enrol, verify and recover to the current audience.

## Transport and access

Families · AUTH, ME. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| I01 Sign in `/login` G | AUTH destination, identifier, password, recovery | Continue → I04 or intended destination, create I02 | verify session → blank credentials → generic retry → resume | Form. Allow paste and preserve a safe return target without replaying a write. |
| I02 Register `/register` G | AUTH name, contact, password, terms, verification | Verify → I04, switch I01 | load terms → blank profile → field corrections → account created | Form. Ask once for supplied contact. Account creation alone cannot commit a booking. |
| I03 Recover `/recover` G | AUTH contact, neutral notice, reset code, password and confirmation | Reset → I01, resend or cancel | check link → request code → expired restart → return to login | Form. Unknown contact gets the same outward response. Clean secrets from browser history. |
| I04 Verification `/verify` U or challenged applicant | AUTH method, masked destination, code, recovery | Verify → intended screen, alternate method | challenge → choose method → throttled retry → verified | Form. Paste and autofill work. Expired code cannot restore privileged view. |
| I05 Sessions `/security` U | AUTH configured MFA methods, devices, current session | Revoke → refreshed list, enroll or rotate credentials | load list → enroll → reverify → device removed | Decide. Revoked session loses protected actions on its next request. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
