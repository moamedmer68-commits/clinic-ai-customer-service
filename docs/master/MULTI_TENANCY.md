# Tenant and identity boundaries

The tenant is the contracting clinic, not a doctor or a location. A branch belongs to exactly one clinic. Global user identity enables self-service across clinics. A verified doctor has one scheduling identity and separate active assignments. A clinic can see only its own relationship to a patient. The platform is an administrative domain with separate credentials and routes. See [policy matrix](AUTHORIZATION_MATRIX.md) and [relational model](DATABASE_DESIGN.md).

## Request resolution

1. Authenticate a revocable session at the correct audience. Check expiry, user state, security version and step-up. Identify the user from the credential. A patient number, URL or claimed role cannot establish identity.
2. Select exactly one policy path — public approved listing, self/delegated subject, workplace membership, narrowly scoped service, or privileged administration. A patient visiting a clinic need not be an employee. Never union privileges across these paths. Private workplace discovery uses the self-only [directory contract](../../specs/001-isolate-clinic-access/contracts/workplaces.md).
3. Resolve requested resource and ownership through an authorised projection. For workplace requests require active clinic and branch, active matching membership, unexpired role and requested operation. Apply doctor assignment, purpose and field restrictions. Combine matching role grants only within one scope. Explicit denials, suspensions and separation of duties win.
4. Start a fresh transaction with transaction-local verified user, purpose, clinic, permitted branch and membership version. Non-owner runtime roles lack BYPASSRLS and broad table rights. Use forced row policies for read and write and composite tenant keys. Restrict bootstrap queries to self. Fail closed for missing context. Never rely on a client variable or middleware alone. Review joins, views, constraint errors and privileged functions explicitly against [PostgreSQL policy semantics](https://www.postgresql.org/docs/16/ddl-rowsecurity.html).
5. Lock and recheck grants for writes, serialize with withdrawal, commit the minimal audit and decision before returning. On rollback discard local context. Persist denials independently. On switch cancel requests, clear caches, terminate streams, invalidate old proposals, create a new conversation and reload permitted capabilities. Ignore late packets for old scope.

## Isolation verification catalogue

|Boundary|Enforcement|Negative proof|
|---|---|---|
|SQL and APIs|Required context, ownership joins, scoped pagination, identical inaccessible/missing reply|Reuse one pooled connection A→B after error. Try A detail, search, count and cursor in B. No results or hints.|
|Directory|Allowlisted published facts, verified professionals, branch controls|Suspend clinic while cached, no further booking or stale sensitive facts|
|Patient account|Self-only across clinics, delegated evidence with explicit rights and expiry, branch-limited relationship for staff|Same phone at two clinics never links records. Adult delegation withdrawal interrupts a later write.|
|Global schedule|Constrained coordinator returns availability only across practices|A conflict cannot reveal other clinic, patient, fee or reason|
|Memory and actions|Actor, beneficiary, clinic, branch, session, thread and revision bound. No unscoped resume.|Replay A acceptance in B and after sign-out, no mutation|
|Knowledge and vectors|Filter accessible corpus before retrieval, include scope, locale, model and revision in keys, verify each citation|Same question, opposing tenant policies, no foreign snippets or cached answer after withdrawal|
|Notifications and jobs|Persist immutable originating IDs and service purpose. Re-resolve destination, live consent and authority at delivery. No arbitrary payload destinations.|Withdraw opted-in number before retry, zero sends. A stale actor job cannot use service scope.|
|Files and exports|Opaque object keys and private storage. Reauthorise each retrieval, short access links via authenticated proxy for sensitive exports|A signed A link fails for B or after revocation, including thumbnails and stale manifests|
|Analytics and audit|Tenant-bound role filters, global summaries with cells under 10 suppressed plus complementary suppression, separate audit readers|Totals and differences cannot expose small cohorts. Export excludes unrelated event details.|
|Caches and streams|Scope and version in key plus eviction events, private no-store, stream permission check per event and periodic heartbeat|Revoke an active role, no subsequent payload or resumed replay. Verify across two workers.|
|Support and admin|Separate incident scope tied to a specific ticket, approver, purpose, field list and expiration|No self-approval, bulk downloads or indefinite impersonation|

## Lifecycle

Founder signs up directly, submits evidence and receives draft-only access. Independent reviewer checks facility and professional records separately. Activation enables approved branches only. Doctors can apply personally or accept a clinic invitation. Link an existing verified identity after evidence review, never by name. A doctor creating a clinic obtains owner rights only on approved ownership. An existing doctor can retain other memberships after leaving one.

Invite an exact recipient for a bounded role and branch. Send a single-use token with 48-hour proposed expiry. Require account sign-in and verified recipient, recheck inviter authority at acceptance, atomically consume, grant and audit. Reject stale or elevated grants. Protect the final active owner through an independently approved transfer. Suspension stops new access, listings, writes, deliveries and active grants. A separate continuity team resolves existing obligations via audited scope. Reinstatement requires review and new sessions.

Provisional walk-in patients receive an opaque clinic reference. Require a verified claim and conflict review before linking to an account. Never merge by phone. Delegates require reviewed evidence, beneficiary, permitted verbs, expiry and withdrawal. Default excludes transcript, export, payments and other dependents. Family booking stays disabled until authority rules are legally approved.
