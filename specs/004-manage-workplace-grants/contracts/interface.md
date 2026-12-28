# Interface contract · 004 · Manage workplace grants

POST C/invitations takes recipient email, role and explicit branch (null for approved clinic-wide owner transfer). Return a scoped invitation projection without email or proof. A matching active offer conflicts unless the caller sends `resend: true`, which invalidates the previous offer. GET C/invitations lists the permitted scope. POST C/invitations/{id}/approve requires an independent, fresh-MFA clinic owner. DELETE C/invitations/{id} withdraws unused offers.

POST /invitations/preview, /invitations/accept and /invitations/decline use a proof in the request body and the live, verified recipient cookie. Preview returns role, clinic, branch and expiry. The proof is delivered privately by the injected synthetic delivery adapter and is never placed in a URL. GET C/members and PATCH C/members/{id} expose scoped member revisions. A04 uses ADM as its authoritative suspension boundary. See the [OpenAPI definition](workplace-grants.openapi.yml) and the [approved local decision](../entry.md).

## Transport and access

Families · TEAM, ADM, ME, AUD. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| I06 Workspace `/work/select` staff | TEAM AUTH permitted clinic, branch, capabilities and invitations | Switch → D01 or R01 or F01, accept C05 or lock | resolve scope → request invite → refresh grants → scoped shell | Form. Switching never displays an old patient row, even on Back. |
| C05 Team and invites `/work/team` O M invitee | TEAM authorized staff list, role, branches and invitation state | Invite or accept, revoke, change scope or inspect R06 | load grants → invite first → expired resend → grant refreshed | Work. Invitee sees only own invitation. Last-owner and escalation checks apply. |
| A04 Accounts `/admin/users` A | ADM AUTH masked identity, status, grants summary, sessions | Suspend or revoke with reason, inspect A12 | search → refine → reverify → access change | Work. Cannot read credentials, impersonate casually or self-elevate. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
