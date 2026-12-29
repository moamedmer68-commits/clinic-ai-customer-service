# Interface contract · 006 · Verify the clinic directory

POST /applications returns a private reference. POST /doctor-profiles and /files attach evidence. POST /verifications requests review. POST /admin/verifications/{id}/decision records reviewer, version, reason and disposition. GET C/preview uses the public allowlist. POST B/assignments, B/services and B/prices require matching branches. A doctor needs explicit pricing delegation. Use controlled suspension with separate approval.

## Transport and access

Families · ORG, TEAM, ADM, CAT. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| C01 Clinic application `/work/start` P D O | ORG owner identity, legal name, branch address, contact, evidence, preview | Submit → C02, save draft or accept invitation C05 | resume → start → correct evidence → pending review | Form. Draft and submitted clinics stay off public search. |
| C02 Approval status `/work/applications` applicant | ORG checklist, evidence status, decision and corrections | Resubmit → pending, edit C01 or D02 | load decisions → start → retry status → approved or changes | Detail. Approval cannot be self-issued. Staff sees only permitted evidence. |
| C03 Clinic and branches `/work/branches` O M | ORG CAT directory, zone, coordinates, policies, approved contacts, insurance | Save branch → C04, add, suspend or preview C06 | branches → add first → validate changes → updated draft | Work. Closing a branch surfaces affected visits and requires resolution. |
| C04 Services and fees `/work/offerings` O M D | ORG SCH doctor assignment, branch, type, duration, new and follow-up fees, dates | Publish eligible terms, preview C06 or manage D03 | load offering → link doctor → correct overlap → version visible | Form. Unassigned branch rejected. Historical charges remain reproducible. |
| C05 Team and invites `/work/team` O M invitee | TEAM authorized staff list, role, branches and invitation state | Invite or accept, revoke, change scope or inspect R06 | load grants → invite first → expired resend → grant refreshed | Work. Invitee sees only own invitation. Last-owner and escalation checks apply. |
| C06 Public preview `/work/preview` O M D | ORG CAT published comparison, approved branding, safe booking link and QR | Copy link, download QR or revise C03 | load preview → publication checklist → retry → shared link | Detail. Generated link resolves only published records and contains no credential. |
| D02 Doctor registration and profile `/work/profile` D or applicant | ORG CAT name, portrait, specialty, qualifications, credential proof, affiliations | Submit → C02, join C05 or start C01 | resume → checklist → correct upload → submitted | Form. Public profile excludes credential evidence. Verification requires independent decision. |
| A02 Clinics `/admin/clinics` A | ADM ORG application queue, identity documents, status, review history | Approve, request correction or suspend with reason | load → clear queue → decision conflict → status recorded | Work. Only eligible approved clinics visible publicly. Suspension opens continuity review. |
| A03 Doctor verification `/admin/doctors` A | ADM ORG evidence status, duplicate candidates, qualifications and expiry | Verify, reject, require renewal | secure preview → pending evidence → expired preview → decision | Decide. Same name never triggers merge. Record reviewer and reason. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X31 Schedule import preview | 4 P1 | Reviewed mapping and rejection ledger | Every ambiguous row quarantined before publish |
| X32 Clinic isolation switch | 4 P0 | Feature flag and audit | One clinic disabled without stopping another, operator action traceable |
