# Open development gaps — 2026-12-12

Owner decision: proceed with Phase 8 verification while recording unfinished work.
A gap is not a waiver or a passed release gate. No production release is approved.
Owner assignments below are proposed roles, not confirmed people.

| ID | Phase | Gap | Priority | Status | Proposed owner / closure evidence |
|---|---|---|---|---|---|
| G07-01 | 7 | Actual PostgreSQL appointment integration and cutover | High | Partial: synthetic PostgreSQL staging import and restart passed; approved real cutover open | Engineering: staging import and reconciliation; CI evidence run 48985097545 |
| G07-02 | 7 | Shared durable checkpoint, pending actions and handoff storage | High | Partial: SQLAlchemy dual SQLite/PostgreSQL stores implemented and tested across SQLite and CI PostgreSQL 16 (concurrent claim, replay guard, handoff lifecycle, retention, init_postgres_stores.py) plus Postgres-ready checkpointer factory; production multi-instance cutover open | Engineering: multi-instance persistence and migration tests |
| G07-03 | 7 | Named staff accounts and RBAC | High | Partial: named accounts and roles implemented/tested; rollout and approval open | Engineering: identity, role and negative authorization tests; replace shared token |
| G07-04 | 7 | Secure account recovery | High | Partial (code & UI complete): hashed single-use reset tokens, expiry, invalidation, session revocation, rate limiting, enumeration-safe request, audit, local_outbox/SMTP adapters, and bilingual React UI + Nginx proxy implemented/tested; real clinic SMTP/SMS credentials and approval open | Engineering/clinic owner: verified delivery provider, token expiry and abuse tests |
| G07-05 | 7 | Security and privacy hardening | High | Partial: named sessions, identity audit and staff throttling tested; TLS/privacy/distributed controls open | Security/clinic owner: TLS, rate limiting, secrets, least privilege, audit and privacy approval |
| G07-06 | 7 | Monitoring, alerts, backups, restore and rollback | High | Partial: synthetic SQLite and PostgreSQL recovery passed; JSON + Prometheus metrics and admin console ops/retention UI added; centralized alerts and production operations open | Operations: alert and recovery rehearsal with evidence |
| G06-01 | 6 | Actual staffed handoff, notification, SLA and ownership | High | Partial (local synthetic complete): privacy-minimized handoff notification dispatcher (disabled / local_outbox / webhook) wired and tested; actual staffed channel, SLA and ownership approval open | Clinic owner: approved channel and staffed end-to-end test |
| G06-02 | 6 | Retention, patient export and deletion | High | Partial (code & UI complete): patient export (GET /patients/me/export), anonymizing delete (DELETE /patients/me), policy-configurable retention purge (POST /staff/ops/retention-purge), bilingual React portal UI, and admin staff-console purge control implemented/tested; clinic-approved retention durations open | Clinic owner/privacy: approved policy and verified lifecycle tests |
| G05-01 | 5 | Real clinic-approved knowledge and schedule | High | Partial (synthetic demo kit verified): deployment/demo_data holds 32 bilingual synthetic FAQ entries and 2,960 fictional slots verified by tests; real clinic-approved FAQ and authorized schedule remain open | Clinic owner: approved source, review date, authorized schedule; demo data is not real |
| G04-01 | 4 | Live Gemini tool-calling round trip | High | Verified on gemini-3.5-flash-lite: live smoke passed (structured output, tool-call round trip, 3072-dim embeddings) in 18s after updating default from 504-prone gemini-3.8-flash; owner approval of full live booking workflow still recommended | Engineering: live smoke pass recorded 2026-12-25 |
| G04-02 | 4 | Relative dates, doctor aliases, multi-turn appointment details and replay safeguards | Medium | Implemented & tested: EN/AR relative dates, Arabic doctor aliases with normalization, trailing multi-turn context (resets on completion), and replay window guard in pending_actions (182 pytest passed) | Engineering: deterministic ambiguity, confirmation and replay tests |
| G08-01 | 8 | Owner bilingual UI acceptance and actual browser-to-live-model flow | High | Partial: real browser/auth API passed; live model and owner approval open | Owner/engineering: documented acceptance and live synthetic flow |
| G08-02 | 8 | Staging target, deployment verification and production release approval | High | Partial: disposable hosted staging passed; approved persistent target and release open | Operations/owner: named target, health, load/security tests, restore, rollback and explicit approval |

Review this register at each milestone. Close a gap only with dated evidence,
not merely because a later phase has begun. Never publish real patient data or
configure a public deployment while high-priority release gaps remain.
