# System architecture · proposed

[Current topology and evidence](REPOSITORY_AUDIT.md) · [Decisions and alternatives](ARCHITECTURE_DECISIONS.md) · [Model](DATABASE_DESIGN.md) · [Interfaces](API_DESIGN.md)

## Two views of the system

Current simplified request dependencies at ff219d9. Main readiness requires the graph. Availability and mutations are reached through tools or confirmation dispatch.

```mermaid
flowchart LR
  Browser --> Nginx --> FastAPI
  Streamlit --> FastAPI
  StaffConsole --> FastAPI
  FastAPI --> Accounts[(Accounts and security)]
  FastAPI --> Chat[Locked chat execution]
  Chat --> Pending[(Actions and handoffs)]
  Chat --> Graph[LangGraph] --> Gemini
  Graph --> FAQ[FAQ and local retrieval]
  Graph --> Tools
  Chat --> Tools --> Schedule[(CSV or SQL slots)]
```

Target deployment keeps a single versioned application with different process entry points. Direct booking must work with every assistant component disabled.

```mermaid
flowchart TB
  Web[Public and patient React] --> Edge[TLS and route allowlists]
  Staff[Separate staff and admin origins] --> Edge
  Mobile[Future clients] --> Edge
  Edge --> API[FastAPI v1 and live updates]
  API --> Policy[Session and scope resolution]
  Policy --> Directory[Published directory]
  Policy --> Visits[Appointment commands and queries]
  Policy --> Operations[Desk, support, finance and governance]
  Policy --> Assistant[Optional language and retrieval port]
  Assistant --> Model[Approved provider]
  Assistant --> Proposals[Validated proposals]
  Proposals -->|Only after fresh user approval| Visits
  Operations --> Visits
  Directory --> PG[(PostgreSQL)]
  Visits --> PG
  Operations --> PG
  Assistant --> PG
  PG --> Worker[Leased outbox jobs]
  Worker --> Adapters[Messaging, payment and storage adapters]
  Adapters --> Files[(Private object store)]
  API -.-> Telemetry[Redacted metrics and traces]
  Worker -.-> Telemetry
```

## Module contracts

Build incrementally under `clinic_platform/`, retaining `main.py` as composition root and thin legacy adapters in `support/`. Each module has routes and validated transport models, application services, domain policy, repositories and ports. Import only the public service of another module. Keep migrations reviewed centrally. No domain imports from HTTP, UI, provider SDKs or graph nodes.

|Owner|Owns writes|Provides to other modules|Forbidden shortcut|
|---|---|---|---|
|identity, tenancy, audit|principals, grants, sessions, decisions|verified actor, scope and policy revision|global staff boolean|
|directory, catalog|clinics, branches, doctors, approved public projection|assignment, fee and eligibility snapshots|publishing credential files|
|scheduling|weekly hours, exceptions, generated slots|bounded availability and busy conflict decision|inferring availability from messages|
|booking|holds, appointments, transitions and history|book, cancel, move and attendance commands|a second writer for AI or staff|
|operations, messaging|check-in projection, queue, offers, cases, deliveries|acknowledged case and delivery states|treating send as delivery|
|billing|invoices, receipts, payments, refunds, subscriptions|verified settlement, entitlement snapshot|trusting browser redirects|
|assistant|messages, pending actions, approved documents, AI cost|review proposals and sourced replies|database writer access to visits|
|privacy, admin|rights workflow, moderation, limits, flags|purpose-bound exports and aggregates|raw cross-tenant analytics|

For booking, one application service opens a short SQLAlchemy unit of work. Resolve actor and scope, authorise, check replay, acquire deterministic locks, read primary state, validate, append history/audit and outbox, commit, then respond. Re-authorise replay reads before returning the saved result. Never hold an open transaction during patient input, graph inference, notifications or PSP calls. Implement scoped repositories with explicit filter types. Reject arbitrary ORM expressions from clients. Return DTOs assembled inside the transaction. Use optimistic versions on edits and constraints for races. See [isolation](MULTI_TENANCY.md).

## Event and failure semantics

Record event ID, owner scope, aggregate and version, kind, schema revision, time, correlation and minimum references. Outbox rows commit with the mutation. Workers lease due rows in small batches, release DB connections for I/O and mark completion by lease owner. Consumers deduplicate in an inbox, tolerate reordering by re-reading the aggregate and reject unknown versions. Retries use jitter and a deadline. Reconcile uncertain sends by provider ID before replay. Put exhausted work into an operator queue. Set per-tenant concurrency and quota limits. Give urgent closures priority over marketing.

|Event|Consumer and observable outcome|
|---|---|
|AppointmentConfirmed, Rescheduled, Cancelled|Invalidate slot projection and reminders, rebuild agenda, enqueue consented notices, consider waitlist only after committed release|
|BranchClosed|Stop publication, list affected visits, create staffed outreach cases, record per-visit decisions before refunds|
|MembershipRevoked|Disconnect streams, invalidate scope and pending grants, deny new jobs immediately via authoritative checks|
|PaymentCaptured, RefundRecorded|Reconcile invoice once, recheck hold before confirmation, investigate late or duplicate money|
|KnowledgePublished, KnowledgeWithdrawn|Rebuild scoped revision and invalidate answers, disable invalid sources immediately|
|ErasureApproved|Revoke access, orchestrate dependent deletes and verify completion against legal holds|

## Client and runtime boundaries

React with TypeScript. Split `frontend/src/app` (router, authentication, locale), `ui` (tokens and primitives), `features/{search,booking,account,desk,clinics,assistant,finance,admin}`, `api` (generated types, cancellation, typed errors) and test fixtures. Browser history carries public query state only. Scope query keys to principal, clinic, branch, permission revision and language. Clear drafts and cancel outstanding fetches on switch. Reject late responses for an inactive context. Separate privileged builds and proxy routes, share UI primitives. Keep navigation and focus stable through errors. Mobile clients later reuse the HTTP contract.

Load validated settings at start for DB pools, domain allowlists, object storage, security modes and feature gates. Resolve credentials by secret reference. Production rejects demo data and shared auth modes. Optional provider misconfiguration disables only its adapter. Translate typed failures at the HTTP edge and return correlation references. Use short public caching only for approved content with revision invalidation. Check live eligibility on selection. Never cache private confirmations in a CDN.

Scale stateless API processes and workers independently. Introduce read replicas only for lag-tolerant reporting. Keep booking authority and grants on the primary. Partition large event history by time after measurement. Tenant cells require a central doctor conflict authority or co-location of all of a doctor's practices before splitting. [Capacity tests](PERFORMANCE_PLAN.md) govern each transition.
