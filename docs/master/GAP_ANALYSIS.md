# Baseline reconciliation and gaps

[Audit finding IDs](REPOSITORY_AUDIT.md) identify exact paths and code. [UX audit](UI_UX_AUDIT.md) covers visual and interaction gaps. The scope below is a proposed successor. Keep [ROADMAP.md](../../ROADMAP.md), [approved November plan](../DEVELOPMENT_PLAN_2026-11-29.md), [historical development plan](../DEVELOPMENT_PLAN.md) and [December gaps](../GAPS.md) unchanged until explicitly superseded.

## Coverage and compatibility

|Audit evidence|Present capability to preserve|Gap and planned change|Gate for retirement or cutover|
|---|---|---|---|
|A01–03|Request IDs, safe errors, separate patient and service entry|Split AI readiness, remove global coupling and recheck subject on each command|APT-02, T10 plus current auth contract fixtures|
|A04–07|Direct signup, hash verification, expiry, reset, throttling|Atomic registration and scoped sessions, durable shared limits, approved delivery|IAM-01, T09 and T15. No pending staff gate for new patients.|
|A08–11|Named staff, approvals for historical cases, metrics, export, deletion and purge|Replace broad legacy key and global roles. Separate read-only metrics and destructive retention authority.|IAM-02 and PAT-02. Audit grant mapping and rights reconciliation before disabling old paths.|
|A12–16|Slot lookup, guarded SQL book/cancel, transactional move and import guard|Retire name constants as identity, naive wall time and live CSV writer. Preserve read-only fixtures and provenance.|TEN-02, APT-01/02 and T01–03, T07, T16|
|A17–21|Intent parsing, language handling, pending confirmation and replay prevention|Replace repeated agent work and string-result interpretation with typed outcomes. Separate chat and command availability.|AI-01/02 and sealed replay evaluation|
|A22–27|FAQ validation and retrieval, chat history and account controls|Tenant-specific publication, expiring memory, controlled provider, remove process-wide turn lock|AI-01, T04, T17 and T23. No migration of unscoped authority.|
|A28–29|Handoff ID, status, minimal notification|Assigned clinic cases, staffing SLA, deduplicated delivery and failed-send visibility|OPS-02 and MSG-01, T12|
|A30–33|React/TS, proxy allowlist, bilingual account/chat, console operations, Streamlit fallback|New navigation, independent booking and scoped staff app. Retain fallback locally until parity and approved retirement.|UX-01, PAT-01, OPS-01, T22. No public service-key bridge.|
|A34–41|Containers, configuration, staging rehearsal, CI, synthetic fixtures, experiments|Make isolation explicit, guard inherited settings, introduce production observability, deterministic and two-instance suites|REL-01, T16, T20, T24. Preserve experiments as non-runtime history.|
|A42–43|No equivalent complete SaaS surface found|Add clinic management, directory, billing, queue, moderation, marketplace and reporting under new scopes|ORG through EXT per [trace](REQUIREMENTS_TRACEABILITY.md)|

## Differences that require a decision

|Older direction or evidence|New proposal and resolution|
|---|---|
|ROADMAP.md uses earlier 0–10 prototype phases and completion estimates. Other documents use Phase 8 for release verification.|Use new 0–15 numbers only under this programme. Preserve original historical status and do not transfer percentages.|
|Historical approval workflow versus automatic signup in support/patient_routes.py|Preserve immediate authenticated self-registration. Only staff invitations, facility activation, doctor verification, dependent access and sensitive operations require their own proof. Contact verification before first booking would be a separate owner change.|
|November bearer sessions and reference-led login design|Keep bearer compatibility. Browser cookie migration and original CareDesk direction require approval. Preserve AR/EN usability and session safeguards.|
|Historical Gemini names differ from utils/llms.py source default and reported smoke.|Pin configuration only after validating available provider, terms, latency, embedding dimension and offline/live parity. No production model claim based on names.|
|Existing readiness requires graph and service token. New manual path must survive outage.|Separate core readiness, optional AI status, router grants and worker health before enabling new traffic.|
|Current action default 15 minutes, evidence of short replay guard|Propose five-minute proposal and optional hold, 24-hour minimum command receipt. Existing pending changes expire at cutover.|
|Older CSV-centric documentation versus opt-in SQL and mixed durable stores|Inventory actual configured writers before import. SQL migration remains unproven for real clinics. Never infer tenancy or authoritative data from demo files.|

## Historical release obligations

|Existing IDs|Evidence still needed|Owner and phase|
|---|---|---|
|G04-01, G04-02|Repeat synthetic tool smoke and bilingual alias, relative date, multi-turn and replay regressions in actual scoped version|AI lead, 9|
|G05-01|Signed schedule and fee mapping before booking, approved corpus and contacts before AI|Clinic lead, 4, 6, 9|
|G06-01, G06-02|Staffed delivery, response evidence, rights and retention approvals|Clinic and privacy lead, 7–10 before affected rollout|
|G07-01, G07-02|Actual store selection, import reconciliation and multi-instance memory, pending action and handoff proof|DB lead, 1, 6, 8, 9 and 14|
|G07-03, G07-04, G07-05|Named staff rollout, live recovery channel approval, TLS, secrets, access and privacy review|Security lead, 2 and 14|
|G07-06|Central alert and restored service evidence|Operations, 14|
|G08-01, G08-02|Bilingual owner acceptance, applicable live provider path, approved persistent target, explicit release authorisation|Owner, 9 as applicable, 14–15|

The current gap register blocks public release with open high-priority gaps. An AI-off pilot needs a documented scope ruling on AI-only gates, otherwise retain that restriction. No waiver is assumed. [Decision register](RISK_REGISTER.md) identifies other missing inputs.
