# Interface contract · 013 · Govern support cases

POST /tickets returns case ID only after persistence. GET/PATCH /tickets/{id} gates requester or assigned staff. POST /tickets/{id}/replies and /access require current assignment or permitted requester reply. Use GET B/alerts, GET C/audit and masked GET /admin/overview for pilot. No private transcript access. Revoke grants on closure, reassignment or withdrawal.

## Transport and access

Families · HELP, AUD, ADM, MSG. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| R05 Handoff queue `/work/handoffs` R M D O | AI HELP scoped cases, age, trigger, permitted summary and owner | Acknowledge, contact, resolve or return to R02 | queue → none pending → stale reload → owner recorded | Work. Acknowledgment alone never claims patient notification. Case lookup checks scope. |
| R06 Activity `/work/activity` O M | AUD staff filter, branch, event, actor and timestamp | Inspect sanitized detail, adjust range | events → widen period → retry → audit trail | Work. Read-only authorized timeline excludes raw chats and secrets. |
| R07 Internal notices `/work/inbox` staff | MSG branch alerts, assignments, delivery status and routing preferences | Open permitted record, acknowledge, update preferences | refresh → caught up → reconnect → receipt | Work. Revoked staff cannot follow an old notification. |
| A01 Platform overview `/admin` A | ADM RPT pending approvals, service incidents, aggregate volumes, billing alerts | Triage → A02 or A11, drill down A08 | totals → no alerts → partial warning → current indicators | Trend. No patient rows or prompts on overview. |
| A02 Clinics `/admin/clinics` A | ADM ORG application queue, identity documents, status, review history | Approve, request correction or suspend with reason | load → clear queue → decision conflict → status recorded | Work. Only eligible approved clinics visible publicly. Suspension opens continuity review. |
| A03 Doctor verification `/admin/doctors` A | ADM ORG evidence status, duplicate candidates, qualifications and expiry | Verify, reject, require renewal | secure preview → pending evidence → expired preview → decision | Decide. Same name never triggers merge. Record reviewer and reason. |
| A04 Accounts `/admin/users` A | ADM AUTH masked identity, status, grants summary, sessions | Suspend or revoke with reason, inspect A12 | search → refine → reverify → access change | Work. Cannot read credentials, impersonate casually or self-elevate. |
| A10 Configuration `/admin/settings` A | ADM flags, rollout scope, version, impact and rollback | Confirm scoped change, compare previous version | config → defaults → version conflict → audited release | Decide. No secrets in fields. Unsafe changes require independent approval. |
| A11 Health and alerts `/admin/health` A S | ADM availability, backlog, provider status, alert age and runbooks | Acknowledge incident, open runbook | checks → no incidents → unknown health → refreshed timestamp | Trend. Distinguish AI outage from booking outage. No secret-bearing logs. |
| A12 Audit `/admin/audit` A S | AUD restricted event type, actor, tenant, purpose and time | Inspect redacted event, request controlled export | query → no matches → scope denied → record | Work. Support requires temporary scoped access. Log reads and filter payloads. |
| A13 Privacy and retention `/admin/privacy` A | ADM AUD request reference, legal hold state, retention rules and purge preview | Authorize reviewed operation, defer or inspect audit | calculate → none due → halt on hold → job receipt | Decide. No immediate blind purge. Require policy, scoped count and completion evidence. |
| S01 Support and complaints `/admin/support` S | HELP assigned case ID, category, SLA, minimized details and responses | Acknowledge → case detail, reply, escalate or close | assigned queue → no assignments → expired access → case update | Work. Assignment never grants unrestricted appointment, credential or transcript access. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.
