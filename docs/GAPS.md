# Open development gaps — 2026-12-12

Owner decision: proceed with Phase 8 verification while recording unfinished work.
A gap is not a waiver or a passed release gate. No production release is approved.
Owner assignments below are proposed roles, not confirmed people.

| ID | Phase | Gap | Priority | Status | Proposed owner / closure evidence |
|---|---|---|---|---|---|
| G07-01 | 7 | Actual PostgreSQL appointment integration and cutover | High | Partial: synthetic PostgreSQL staging import and restart passed; approved real cutover open | Engineering: staging import and reconciliation; CI evidence run 48985097545 |
| G07-02 | 7 | Shared durable checkpoint, pending actions and handoff storage | High | Open | Engineering: multi-instance persistence and migration tests |
| G07-03 | 7 | Named staff accounts and RBAC | High | Partial: named accounts and roles implemented/tested; rollout and approval open | Engineering: identity, role and negative authorization tests; replace shared token |
| G07-04 | 7 | Secure account recovery | High | Open | Engineering/clinic owner: verified delivery, token expiry and abuse tests |
| G07-05 | 7 | Security and privacy hardening | High | Partial: named sessions, identity audit and staff throttling tested; TLS/privacy/distributed controls open | Security/clinic owner: TLS, rate limiting, secrets, least privilege, audit and privacy approval |
| G07-06 | 7 | Monitoring, alerts, backups, restore and rollback | High | Partial: synthetic SQLite and PostgreSQL recovery passed; process metrics added; centralized alerts and production operations open | Operations: alert and recovery rehearsal with evidence |
| G06-01 | 6 | Actual staffed handoff, notification, SLA and ownership | High | Open | Clinic owner: approved channel and staffed end-to-end test |
| G06-02 | 6 | Retention, patient export and deletion | High | Open | Clinic owner/privacy: approved policy and verified lifecycle tests |
| G05-01 | 5 | Real clinic-approved knowledge and schedule | High | Open | Clinic owner: approved source, review date, authorized schedule; demo data is not real |
| G04-01 | 4 | Live Gemini tool-calling round trip | High | Blocked: previous HTTP 504; latest live smoke failed with GoogleAPIError (stage not confirmed) | Engineering: successful live synthetic workflow |
| G04-02 | 4 | Relative dates, doctor aliases, multi-turn appointment details and replay safeguards | Medium | Open | Engineering: deterministic ambiguity, confirmation and replay tests |
| G08-01 | 8 | Owner bilingual UI acceptance and actual browser-to-live-model flow | High | Partial: real browser/auth API passed; live model and owner approval open | Owner/engineering: documented acceptance and live synthetic flow |
| G08-02 | 8 | Staging target, deployment verification and production release approval | High | Partial: disposable hosted staging passed; approved persistent target and release open | Operations/owner: named target, health, load/security tests, restore, rollback and explicit approval |

Review this register at each milestone. Close a gap only with dated evidence,
not merely because a later phase has begun. Never publish real patient data or
configure a public deployment while high-priority release gaps remain.
