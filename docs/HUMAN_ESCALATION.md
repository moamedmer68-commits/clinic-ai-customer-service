# Human escalation and support handoff

## Purpose

Phase 8 adds a truthful human-handoff workflow for unresolved, sensitive, or explicitly escalated patient requests. The current implementation uses a local SQLite queue as the prototype handoff channel. It does not send email, SMS, WhatsApp, or create an external support ticket.

## Escalation triggers

The supervisor performs deterministic high-confidence checks before invoking the LLM router:

- Explicit request to speak to a human, representative, operator, manager, or similar support person.
- Explicit complaint/formal complaint or a request to speak with a manager.
- High-confidence urgent/severe medical wording such as severe pain, heavy bleeding, swelling, or infection.

FAQ requests that cannot be answered from the verified semantic FAQ corpus are escalated by faq_node. A semantic FAQ retrieval exception also creates a handoff case instead of claiming a successful answer.

## User-facing status contract

A successfully created case always starts with status pending.

The response states that the request was escalated to the clinic support queue, includes a case ID, and says that the current status is pending human review. The system explicitly does not claim that a human has responded.

When the local queue cannot be written, the response states that no human was contacted through the system and directs the patient to contact the clinic directly.

## Privacy minimization

The handoff record stores a bounded summary of the latest conversation turns instead of the full patient identifier. Common email addresses, long numeric identifiers, and phone-like values are redacted before persistence. An optional opaque thread_ref may be stored for correlation, but raw patient IDs are not used as the handoff case reference.

The current prototype does not provide a patient-facing lookup endpoint for case status. Operators use the local queue through the support.handoff helpers.

## Queue lifecycle

Supported states:

- pending
- acknowledged
- resolved
- cancelled

Use create_handoff_case(...) to create a case.
Use list_pending_handoffs(...) to retrieve cases awaiting human handling.
Use get_handoff_case(...) to inspect one case.
Use update_handoff_status(...) to acknowledge, resolve, or cancel a case.

## Configuration

Set HANDOFF_DB_PATH=data/human_handoffs.sqlite3

The default path is the repository data/ directory. The generated SQLite database is ignored by Git.

## Testing

Phase 8 tests are in tests/test_handoff.py.

They cover trigger detection, privacy-minimized summaries, case creation/status transitions, explicit human requests, unresolved FAQ escalation, retrieval-error escalation, and invalid status handling.

## Production limitation

The local SQLite queue is intentionally a prototype integration. Production deployment should replace it with an authenticated support system or queue with access controls, operational ownership, notification, retention/deletion policy, audit logging, and an actual human contact channel.

## Internal staff API — 2026-12-12

The local queue can now be managed through the internal FastAPI service:
- GET /staff/handoffs — list pending and acknowledged cases (bounded list).
- GET /staff/handoffs/{case_id} — retrieve a case, including terminal cases.
- PATCH /staff/handoffs/{case_id} — JSON status: acknowledged, resolved, or cancelled.

All three endpoints require the configured X-Staff-Review-Key; missing configuration fails closed. The patient-facing Nginx proxy does not expose these endpoints. Responses exclude thread_ref and the existing summary redaction is preserved. Mutations validate the queue lifecycle and write a minimal audit event. The shared staff token is a prototype access boundary, not individual staff identity or RBAC. Keep these routes internal.

Still required: named staff accounts, role authorization, a staff dashboard, notification to a staffed support channel, and an owner-approved privacy/retention policy. No real employee or external contact channel has been configured.


## Phase 6 internal staff console

A local staff console is available at http://127.0.0.1:8003/staff/console.
It lists up to 50 active cases, filters by status, looks up cases by ID (including terminal cases), and supports validated acknowledge/resolve/cancel actions. It clears local screen state and its in-memory key when locked. No credentials are included in the HTML or written to browser storage. The console has a restrictive CSP; the public patient proxy still does not expose staff routes.

To exercise it safely with the synthetic data, add a dedicated high-entropy DEMO_STAFF_REVIEW_TOKEN (at least 24 characters) to the ignored local .env, then run:

    .\.venv\Scripts\python.exe deployment/run_demo.py --staff-console --live-gemini

The staff console is disabled in the demo unless explicitly requested. Use the dedicated demo key in the console; do not reuse the production key or expose the API to the public internet. A local queue acknowledgment or resolution is not proof of external delivery or a patient notification.

### Pending operational decisions
- Choose the human support channel, named responsible staff, working hours, escalation path and approved service-level targets. No external endpoint or recipient is assumed.
- Approve retention periods and access/deletion/export rules separately for conversations, patient accounts, pending actions, and handoff cases. Do not enable automatic deletion before approval, backup and restore verification.
- Replace the shared token with individual staff authentication and role-based authorization before exposing this to staff over a network. The console is an internal English-language prototype, not production-ready.
- Browser workflow tested using mocked staff responses; backend authorization and state transitions tested separately. A staffed end-to-end exercise is still required.
