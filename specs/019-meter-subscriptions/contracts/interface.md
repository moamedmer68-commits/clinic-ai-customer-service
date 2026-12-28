# Interface contract · 019 · Meter subscriptions

GET /plans and GET C/subscription show current revision. GET C/usage exposes remaining allowances and 70/90/100 percent alerts. POST C/subscription/preview returns prorated minor amounts. POST C/subscription/change, /checkout or /cancel requires owner step-up, replay key and revision. Reconcile uncertain renewal against the same invoice. ADM plan editing is owned by 020.

## Transport and access

Families · SUB, FIN, ADM. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| C09 Subscription `/work/subscription` O | SUB FIN current plan, usage, invoices, change impact | Confirm plan change, download invoice or cancel renewal | usage → trial options → verify payment → effective date | Decide. Show downgrade limits and date before consent. Existing visits remain accessible. |
| A05 Plans and limits `/admin/subscriptions` A | ADM SUB plans, tenant usage, trial, limits and overrides | Schedule change, review billing A06 | load → no assignments → resolve mismatch → dated change | Work. Override records scope, reason, end and audit. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
