# Phase 10 — Production-readiness scaffold and release blockers

## Security configuration

The API requires a shared API_ACCESS_TOKEN for POST /execute by default. Tokens are compared in constant time and are never logged. Missing token configuration returns 503; invalid or missing credentials return 401. The explicit ALLOW_UNAUTHENTICATED_LOCAL_DEV=true switch exists only for local-only development and must remain false in deployment.

Generate a high-entropy token locally:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Place it in an untracked local .env file and share the same value with the API and Streamlit processes. Never commit .env or include the token in build arguments, logs, screenshots, or support tickets.

The /health/live endpoint reports process liveness. /health/ready and /health fail when model dependencies or required API security configuration are missing. Request IDs are restricted to a safe character set; all responses disable caching. Gemini requests have bounded timeout and retry configuration.

The shared API token is a prototype service credential, not patient authentication or role-based authorization. Do not expose the service to the public Internet without HTTPS via a reverse proxy, proper end-user authentication/authorization, rate limiting, and an operator-approved privacy/security design.

## Appointment mutation confirmation boundary

The booking agent receives read-only availability tools and `prepare_appointment_change`; it does not receive direct booking, cancellation, or rescheduling tools. That preparation tool stores a validated operation and exact details in the SQLite database configured by `PENDING_ACTION_DB_PATH` (15-minute expiry by default). The API claims the pending record once and executes only its stored payload after a standalone exact `YES` or `NO` (or supported exact Arabic equivalents) in the same hashed patient/session thread. Mixed or unrelated messages do not approve the action. A declined action is cancelled; expired or already claimed actions cannot be executed again.

This is a deterministic safety gate for the local prototype, not proof of patient identity or consent by itself. The API still uses a shared service token, appointment data remains CSV-backed, and production use still requires end-user authentication/authorization, a transactional database, audit/retention policy, and operational approval.

## Reproducible runtime dependencies

- requirements-runtime.txt contains the small pinned dependency set for the supported API/UI runtime.
- requirements-test.txt layers the pinned test runner and HTTP test client on top.
- The historical requirements.txt remains the broader research environment with optional ML/CV and integration packages; CI and the container build use the runtime-specific files to avoid unrelated heavy native dependencies.
- `CLINIC_FAQ_PATH` now selects the FAQ source explicitly. Compose points it at `/app/runtime-data/clinic_faq.json`; the default local path remains `data/clinic_faq.json`.
- GitHub Actions checks dependency consistency, compiles modules, runs the full test suite, and builds the container image.

## Local container scaffold

Required host setup before running docker compose up --build:

1. For a disposable local demo only, run `deployment/prepare_demo_data.ps1`. It copies clearly labelled fake FAQ and appointment slots into ignored `runtime-data/`, requires explicit confirmation, and refuses to overwrite an existing runtime-data directory. Read `deployment/demo_data/README.md` first.
2. For a real-clinic deployment, do not use the demo kit. Create runtime-data/clinic_faq.json from facts explicitly approved by the clinic owner, or copy deployment/clinic_faq.example.json and replace all placeholders with reviewed facts.
3. Provision runtime-data/doctor_availability.csv only from an approved, current clinic source. Do not copy the historical repository CSV or synthetic demo CSV into a real-clinic deployment.
4. Set GEMINI_API_KEY and a strong API_ACCESS_TOKEN in the local .env file or deployment secret store; never commit secrets.
5. Ensure the mounted runtime-data/ is writable by the container user and adequately backed up.

Compose binds the API and UI ports to 127.0.0.1 by default. The image excludes .env, tests, notebooks, scratch files, and appointment CSV data. It runs as an unprivileged user. Runtime data is mounted outside the image so it can be provisioned and persisted independently.

Start with:

```powershell
docker compose up --build
```

Open the Streamlit UI at http://127.0.0.1:8501. The API is bound locally on port 8003. The Compose readiness check fails until the API can initialize its model and security configuration.

Local validation: `docker compose config --quiet` passed with placeholder environment variables. A local image build was attempted, but Docker Desktop's Linux engine pipe was unavailable. The image build must succeed on the hosted CI runner before relying on the container scaffold.

## Operational limitations — do not call this production-clinic ready

The repository is still a prototype. Remaining release blockers include:

- No clinic-approved FAQ corpus has been supplied; data/clinic_faq.json is empty in source.
- No authorized current appointment schedule has been supplied for deployment. The committed schedule is historical and must not be treated as live data.
- Appointment storage remains CSV with local-file locking; conversation memory and handoffs are SQLite. Multi-host/multi-worker production should move operational data to a transactional database and a shared managed checkpointer/queue.
- Human escalation creates a local queue case only. It does not notify or connect a live human operator.
- The shared API key is not patient authentication, and there is no per-role access control or patient self-service access model. The new pending-action gate protects the mutation confirmation step but does not authenticate the patient.
- Automated retention/deletion, encryption-at-rest policy, audit access controls/retention, notification ownership, backups/restore rehearsal, edge/IP rate limiting, load testing, security testing, cloud deployment, TLS/reverse proxy, and rollback rehearsal remain environment-specific production work. A database-backed per-email-identifier login throttle (five invalid attempts then a 15-minute lock) and minimal security audit events are implemented, but they do not replace edge/IP controls or a full production audit policy.
- The browser layout and keyboard accessibility still require manual acceptance using docs/STREAMLIT_UI_ACCEPTANCE.md.

## Release checklist

- [ ] Clinic owner approves and dates all FAQ content.
- [ ] Data owner provisions an authorized current schedule without reusing the historical sample.
- [ ] Generate/store secrets outside source control and confirm API auth is enabled.
- [ ] Choose hosting, network exposure, TLS, identity/authentication, rate limiting, monitoring, retention, and incident ownership.
- [ ] Replace CSV/SQLite prototype stores where concurrency/multi-host operations require it.
- [ ] Run docker compose config, build, readiness check, API auth checks, full tests, failure tests, and manual UI acceptance.
- [ ] Rehearse backup/restore and release rollback with synthetic data.
- [ ] Obtain clinic security/privacy approval before real patient use.


## Patient account work (Phase 2 — in progress)

- Added patient registration with pending_review state, manual staff approval endpoints, post-approval 8-digit Patient ID generation, PBKDF2 password hashing, opaque hashed bearer-session storage, 12-hour expiry, logout revocation, and /patients/me.
- Compose now includes a PostgreSQL service and persistent volume for patient accounts. PATIENT_AUTH_REQUIRED=true is the default and Compose setting for /execute; the patient bearer session must match the requested patient ID. API_ACCESS_TOKEN remains service-to-service authentication only.
- Staff review is currently protected by a shared STAFF_REVIEW_TOKEN rather than individual staff accounts/RBAC. This is a development scaffold, not a production staff identity system. Configure a strong unique secret locally and never expose the review routes publicly.
- Streamlit now provides bilingual patient registration/sign-in and sends the patient bearer session for authenticated chat. Manual desktop/mobile, keyboard/accessibility, and live model acceptance remain outstanding. The staff review flow still uses a shared STAFF_REVIEW_TOKEN rather than individual staff identities/RBAC.
- Remaining before production: database migrations and managed PostgreSQL configuration, staff identity/RBAC, edge/IP rate limiting beyond the per-email login throttle, password reset/account recovery, email/phone verification of contact details as clinic policy requires, CSRF/browser-session considerations, privacy/retention/audit review, security/load testing, backups/restore, and clinic approval. No real patient data should be used for tests.


## 2026-11-29 update — patient portal and Gemini migration

This section supersedes the older Phase 2 status notes above where they conflict with the current product decision.

- Patient registration is direct self-registration: a successful registration creates an approved patient account, a unique 8-digit Patient ID, and a bearer session. There is no OTP or manual staff approval step in the patient sign-up flow.
- The existing `POST /execute` remains service-token protected for trusted clients. The browser-facing `POST /patient/execute` requires a valid patient bearer session and checks that the supplied Patient ID belongs to that session. It does not accept or expose the service API token.
- The new React + TypeScript + Vite patient UI is in `frontend/`. Streamlit remains a temporary fallback while the owner reviews the new UI.
- Runtime chat and semantic embeddings now use the Google Gemini LangChain integration. Defaults are `gemini-3.8-flash` and `gemini-embedding-001`, configured by `GEMINI_CHAT_MODEL` and `FAQ_EMBEDDING_MODEL`. The `GEMINI_API_KEY` is server-side only.
- Gemini vectors use a separate `faq_index_gemini` directory. The canonical FAQ file is still empty; no index is generated until clinic-approved content is supplied.
- Automated suite: 141 passed. Frontend build, npm audit (0 vulnerabilities), pip check, compileall, and Compose configuration validation passed.
- Not yet accepted: manual browser/accessibility review, live Gemini API call (the local environment still needs a valid Gemini key), synthetic demo accounts, and production security/privacy approval.
