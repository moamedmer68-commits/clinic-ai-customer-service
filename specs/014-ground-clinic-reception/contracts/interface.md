# Interface contract · 014 · Ground clinic reception

GET/PUT C/receptionist and POST C/knowledge/{id}/publish or /withdraw require authorised approval. POST C/conversations/{id}/messages takes message reference and thread revision. POST B/actions/{id}/decision accepts only action, revision, decision and key. Match exact bound yes or no deterministically. Rebuild facts server-side for 009, never let a model write. POST C/conversations/{id}/handoff delegates to 013. Close or delete only own history.

## Transport and access

Families · AI, CAT, APT, SCH, HELP. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| C07 AI receptionist `/work/assistant` O M | AI ORG scope, enabled languages, hours, tone, approved contact and escalation rules | Save version, test privately, disable or open C08 | load settings → disabled → validation → active version | Form. Disabled or exhausted AI leaves manual booking visible. |
| C08 Knowledge `/work/knowledge` O M D R | AI documents, approval, source, branch, validity, indexing state | Submit for approval, publish if permitted, archive or revert | load versions → add source → scan/index failure → active revision | Work. D and R draft only. Rejected, unapproved and expired versions excluded from retrieval. |
| P09 Reception assistant `/me/chat` P | AI CAT SCH APT clinic picker, boundary notice, messages and action proposal | Send → reviewed action B02/B05/B06, book manually or hand off P13 | restore → suggestions → direct booking → verified reply | Talk. Switching clinic invalidates proposals and hides prior turns. No success based on free text. |
| P10 Conversation history `/me/chats` P | AI scoped titles, update dates, current indicator | Open P09, delete after confirmation or start new | list → new thread → retry → selected thread | Work. Delayed reply after thread change never enters the new thread. |
| R05 Handoff queue `/work/handoffs` R M D O | AI HELP scoped cases, age, trigger, permitted summary and owner | Acknowledge, contact, resolve or return to R02 | queue → none pending → stale reload → owner recorded | Work. Acknowledgment alone never claims patient notification. Case lookup checks scope. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X09 Smart recommendations | 9 P2 | CAT, SCH, user-selected preferences | Explain price, distance or time factors, never infer condition or paid rank |
