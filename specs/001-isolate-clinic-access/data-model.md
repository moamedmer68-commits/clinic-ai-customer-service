# Phase 1 design · workplace access subset

[Programme dictionary](../../docs/master/DATABASE_DESIGN.md) governs storage. [Contract](contracts/workplaces.md) governs exposure. Materialise only the following slice and necessary constraints in future isolated tests.

|Record|Minimum fields and relationships|Rules and transitions|
|---|---|---|
|users, sessions|Stable UUID, state, subject link, revocation and expiry|One reviewed legacy named staff ID maps to one user. Missing or ambiguous link denies. Active → suspended, live session → expired or revoked.|
|clinics, branches|UUIDs, bilingual labels, state, branches belong to one clinic|Unique clinic and branch pair. Active → suspended or archived removes access. Never match by label.|
|clinic_memberships|Actor, clinic, membership ID and status|At most one active membership per pair. Invited → active → suspended or revoked. Reauthorise restoration.|
|roles, permissions, role_permissions, user_roles|Explicit association to membership and branch scope, directory read permission|Null branch allowed only for an explicit clinic-wide grant. Branch must belong to the same clinic. Revoked assignment contributes nothing.|
|audit_logs|Time, actor if known, request reference, authorised scope when known, result and reason|Append only, include grants and denials. No contact data. Unresolved scope goes to a restricted security stream.|

Lock or version-check grants for changes. Derive the effective intersection of active membership, matching role and requested resource. Clear transaction-local scope on commit or rollback. For concurrent withdrawal the decision is taken from a fresh authoritative snapshot on each request. No cached grant survives into the next request.
