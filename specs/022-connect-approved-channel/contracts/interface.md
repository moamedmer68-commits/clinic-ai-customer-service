# Interface contract · 022 · Connect one approved channel

GET/POST C/integrations is owner-only and takes approved provider, scope and consent evidence. Return masked reference and status. DELETE C/integrations/{id} fences the link. POST /callbacks/{channel} verifies authenticated transport and schema, acknowledges only a durable receipt and rejects altered replay. Payment callbacks remain with 016. External calendar events suggest busy blocks only.

## Transport and access

Families · EXT. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| C10 Integrations `/work/integrations` O | EXT SUB provider, purpose, granted scope, last sync and failures | Review permissions and connect, preview import, disconnect or inspect status | fetch links → choose provider → reconnect or use manual route → scoped link | Decide. Disconnect blocks future sync. No credential or patient payload in connection logs. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X04 WhatsApp Business | 13 P2 | Approved account, templates, webhook and consent | Duplicate callbacks create one case, sensitive changes require secure link |
| X05 Voice messages | 13 P3 | Media scanning, expiry and consent | Delete clip and derivatives, show text alternative |
| X06 Speech-to-text | 13 P3 | Approved transcription and language set | Require edited transcript review before proposing |
| X07 Egyptian Arabic voice assistant | 13 P3 | STT, approved speech synthesis and voice evaluation | Pass text safety gates on 200 additional voice cases and allow keypad fallback |
| X08 AI phone receptionist | 13 P3 | Telephony, verified caller flow, lawful recording policy | No patient history before verification, handoff and manual confirmation tested |
| X14 Google Calendar | 13 P3 | Scoped consent, busy-only adapter and disconnect | Replayed event cannot create a visit, imports yield reviewable blocks |
| X17 Live insurance integration | 13 P3 | Payer agreements, evidence and consent | Timeout shows unverified status and no promise of coverage |
| X19 Telemedicine readiness | 13 P3 | Consultation type, licence and privacy review | Remote remains disabled until jurisdiction and separate product approval |
| X27 White-label service | 13 P3 | Verified domain, TLS, separated cookies and SSO review | Host mismatch denied and clear underlying service identity |
| X28 Progressive Web App | 13 P3 | Manifest, update strategy, privacy tests | Offline shell contains no personal records, no offline confirmation |
| X29 Native mobile applications | 13 P3 | Versioned API, device security, budget | Old supported client handles expiry and replays correctly |
