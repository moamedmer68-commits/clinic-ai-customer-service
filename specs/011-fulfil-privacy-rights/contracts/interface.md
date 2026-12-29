# Interface contract · 011 · Fulfil privacy rights

POST /me/privacy-requests takes kind and verified subject context, returns 202 and status reference. GET /me/privacy-requests/{id} returns due date, safe outcome and appeal path. GET /files/{id} gates the archive. POST /me/consents records purpose and revision. POST /admin/privacy/{id}/decision requires designated reviewer and reason. AUD excludes archive content.

## Transport and access

Families · ME, ADM, AUD. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| P12 Privacy `/me/privacy` P | ME AUTH consents, export scope, retention explanation, deletion review | Request export or deletion → request status, withdraw eligible consent | load policy → no pending request → retry safely → receipt | Decide. Reauthenticate for sensitive requests. Distinguish acknowledgment, completion and legal hold. |
| A13 Privacy and retention `/admin/privacy` A | ADM AUD request reference, legal hold state, retention rules and purge preview | Authorize reviewed operation, defer or inspect audit | calculate → none due → halt on hold → job receipt | Decide. No immediate blind purge. Require policy, scoped count and completion evidence. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
