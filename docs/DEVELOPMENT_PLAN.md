# Clinic AI Customer Service â€” Development Plan

**Document purpose:** The current agreed plan and working log for the next development cycle.
**Last updated:** 2026-10-15
**Repository:** moamedmer68-commits/clinic-ai-customer-service
**Working branch:** ci/fix-github-actions
**Current baseline:** ddd8b5854cb7084f26cf9ed83b11fed8f018e5f9
**Related source of truth:** ROADMAP.md remains the repository-wide record of implementation status and verification. This file records the newly agreed product direction and execution sequence.

## 1. Agreed decisions â€” do not change without approval

1. **Historical LLM decision (superseded 2026-11-29):** The earlier plan kept OpenAI. The owner has now approved a Gemini migration. Follow `docs/DEVELOPMENT_PLAN_2026-11-29.md`: `gemini-3.8-flash` for chat and `gemini-embedding-001` for text embeddings because the earlier selected Gemini 2.5 Flash / text-embedding-004 models are no longer safe targets for a new integration.
2. **New patients:** A first-time user can register through the application.
3. **Patient ID:** The system generates a unique Patient ID only after the registration/identity-verification flow succeeds. Typing an arbitrary number is not identity verification.
4. **Identity verification:** The product owner explicitly chose NO identity verification for self-registration (2026-10-24). No email/SMS OTP or staff approval is required. This decision is recorded, but implementation is INCOMPLETE until the API, UI, and tests support direct registration, unique Patient ID issuance, and automatic sign-in. Authentication, password hashing, session controls, and per-patient authorization remain mandatory.
5. **Target:** Move toward production readiness, not just a local demo.
6. **Languages:** Support both Arabic and English in the user experience and conversations.
7. **Development discipline:** Work one phase at a time. Inspect the current repository state first, preserve user work, add/update tests, run verification, and summarize the evidence at each phase exit.
8. **Git:** Do not commit or push without explicit user approval. Avoid blanket-staging the whole repository. Never commit .env, credentials, scratch files, or isolated test files.
9. **Data safety:** Do not treat the committed historical appointment CSV or synthetic demo data as current real-clinic availability. Do not place real patient data in demo fixtures.
10. **Scope control:** Do not change unrelated files or rewrite working architecture without a documented reason and approval.

## 2. Current situation and Phase 0 findings

### Repository baseline and working-tree caution

- Current branch: ci/fix-github-actions.
- Local HEAD and origin/ci/fix-github-actions both report ddd8b5854cb7084f26cf9ed83b11fed8f018e5f9 at the time of inspection.
- The working tree reports tests/test_tools.py and toolkit/toolkits.py as modified, plus untracked isolated_test.py through isolated_test6.py, scratch.py, and scratch2.py. The ordinary diff showed no textual changes for the two tracked files during this inspection; do not reset, delete, stage, or otherwise alter these paths without re-inspecting and confirming what they represent.
- No unresolved Git merge conflict was reported by git diff --name-only --diff-filter=U during the inspection.
- Do not infer that a clean-looking diff permits cleanup of the files above.

### Local runtime / actual API error

- Streamlit responds locally at http://127.0.0.1:8501.
- FastAPI /health/ready returned 200 OK after the API was restarted and the graph initialized.
- The configured OPENAI_API_KEY is present in local .env; its value must remain private.
- A direct OpenAI model smoke test failed with HTTP 429 / insufficient_quota / credit_balance_exhausted and the response states the account has no credits remaining.
- Therefore the observed â€œThe clinic service is not readyâ€ message has been traced to the LLM call being unable to run due to OpenAI API credit/quota, not to Gemini configuration or a need to replace the provider.
- Resolution dependency: add API credits / resolve the account's API billing limit, or configure a valid OpenAI API key whose account/project has usable quota. Keep the provider OpenAI. Do not expose keys in logs, messages, screenshots, or Git.
- Focused API and memory test run: 19 passed. A Windows pytest temporary-directory cleanup callback emitted a PermissionError after pytest completed with exit code 0; note it and investigate only if it recurs or impacts verification.
- Last checked listeners: the UI was listening on loopback port 8501 and API on loopback port 8003. Re-check before assuming processes are still running.

### Phase 0 status

**Status: Diagnosis complete; end-to-end model test blocked by OpenAI quota.**

Phase 0 is not considered fully accepted until an actual request from the UI succeeds after valid OpenAI quota is available, or a reproducible service error is documented with logs/request ID. Do not claim that health/readiness 200 OK proves the model has sufficient credits.

## 3. Agreed development phases

The phases below are the execution order for the next development cycle. Existing implementation should be reused where it meets the acceptance criteria; do not rebuild completed components merely to match the new numbering. Production claims require security and operational evidence, not only passing unit tests.

### Phase 0 â€” Repository audit and unblock the current runtime
**Status: In progress â€” root cause found; waiting on OpenAI API quota.**

- [x] Confirm branch and compare local HEAD with its upstream.
- [x] Inspect Git conflict state and identify modified/untracked local files to preserve.
- [x] Check Streamlit and FastAPI local endpoints.
- [x] Test OpenAI model invocation without printing credentials.
- [x] Identify HTTP 429 insufficient_quota / credit_balance_exhausted as the current model-call blocker.
- [ ] Restore usable OpenAI API quota/credentials without changing provider/model configuration.
- [ ] Restart the API after quota is available.
- [ ] Send a genuine chat request from Streamlit and confirm a valid agent response.
- [ ] Record final smoke-test result and any remaining error/request ID.
**Exit criteria:** the UI-to-API-to-OpenAI-to-agent flow succeeds, or an exact reproducible blocker is documented. Health endpoint success alone is insufficient.

### Phase 1 â€” Patient registration and identity requirements
**Status: INCOMPLETE — product decision approved 2026-10-24; implementation and acceptance tests remain open.**

- [x] Decision: do not require identity verification, email/SMS OTP, or staff approval for self-registration.
- [ ] Register using full name, email, password, and optional phone; minimize collected personal data.
- [ ] Generate a unique Patient ID during successful account creation and return it to the newly authenticated patient.
- [ ] Establish an authenticated session automatically after successful registration; no pending-review step.
- [ ] Keep duplicate-email handling, password hashing, session expiry/revocation, login throttling, and server-side validation.
- [ ] Ensure patient-specific endpoints authorize the bearer session, not a typed Patient ID; test cross-patient isolation.
- [ ] Update Arabic/English UI copy and forms to remove staff-approval/pending-review instructions and sign the patient in directly.
- [ ] Define password recovery, privacy notice/consent, retention/deactivation, and account deletion responsibilities; do not invent a clinic policy.
- [ ] Add tests for registration success/failure, duplicate email, unique Patient ID, automatic session, login/logout, and cross-patient isolation.
- [ ] Verify existing pending-review accounts are not automatically granted access by an unreviewed migration.
**Exit criteria:** direct registration, unique Patient ID, automatic sign-in, and authorization tests pass in both API and UI. This is account creation, not proof of real-world identity.

### Phase 2 â€” Secure patient accounts and Patient ID
**Status: In progress; core account/session API implementation exists. Security verification is underway; account recovery, individual staff identities/RBAC, and live PostgreSQL runtime verification remain open.**

- Build registration and verification as explicit application flows, with server-side validation.
- Create the patient record and assign a unique Patient ID only after the chosen verification succeeds.
- Require authentication and authorization for patient-specific appointment reads and mutations.
- Keep service-to-service API authentication separate from end-user patient authentication.
- Scope conversation memory and pending appointment actions to an authenticated patient and session; prevent patient-ID guessing from granting access.
- Add tests for registration success/failure, duplicate identities, invalid/expired verification, unauthorized access, cross-patient isolation, ID uniqueness, and account recovery.
**Exit criteria:** account and identity flows pass security-focused tests and never reveal or mutate another patient's data.

### Phase 3 â€” Bilingual user journey and frontend
**Status: In progress; Streamlit registration/login and authenticated chat integration implemented locally. Manual desktop/mobile, keyboard/accessibility, and live API acceptance remain open.**

- Add a clear first-time-user registration entry point and a returning-patient sign-in path.
- Decide the user experience for users who have not completed registration; do not silently invent a registration bypass.
- Support Arabic and English in forms, validation, loading/error messages, conversation prompts, and empty states.
- Review Arabic right-to-left rendering, English left-to-right rendering, switching language mid-session, mobile layout, keyboard navigation, and accessibility.
- Keep patient identifiers masked where appropriate and never show secrets in the UI.
**Exit criteria:** manual browser acceptance scenarios pass in both languages and the onboarding flow is understandable without developer assistance.

### Phase 4 â€” Core agent workflows and conversation safety
**Status: Existing prototype capability; revalidate after account/authentication changes.**

- Verify FAQ, doctor availability, booking, cancellation, rescheduling, fallback, and human-escalation intent routing.
- Keep FAQ/RAG knowledge separate from transactional appointment state.
- Ensure incomplete requests cause clarification and never trigger an inferred appointment mutation.
- Preserve the server-side pending-action confirmation boundary: the API executes only the validated stored action after a separate exact confirmation.
- Confirm Arabic and English prompts/responses are consistent and safe; do not invent clinic facts or claim an action succeeded before the API confirms it.
- Ensure an unknown/unverified user cannot perform patient-specific actions.
**Exit criteria:** agent/API integration tests pass for supported intents, ambiguity, unsupported questions, pending confirmations, and patient/session isolation.

### Phase 5 â€” Approved clinic knowledge and appointment data
**Status: Blocked for real-clinic use until data owners approve sources.**

- Keep FAQ content in its dedicated source and appointment availability in its operational data store.
- Obtain clinic-owner approval, effective date, source owner, and review/expiry process for each real FAQ/policy fact.
- Provision a verified current appointment schedule from an authorized source; never label historical or synthetic demo rows as live availability.
- Validate import schema, duplicate/conflicting slots, time zone and date semantics, backup/rollback, and concurrent updates.
- Keep demo fixtures fake, clearly labeled, and isolated from real data.
**Exit criteria:** source ownership/approval is documented; import/retrieval tests pass; unsupported questions and stale/missing data fail safely.

### Phase 6 â€” Human escalation and conversation lifecycle
**Status: Local queue exists; production handoff and lifecycle controls remain open.**

- Choose a staffed support channel and responsible operational owner; do not claim a human was notified until the integration confirms it.
- Define queue states, retries, failure handling, service-level expectations, and what information can be transferred.
- Define retention/deletion rules for conversations, patient accounts, pending actions, and handoff cases.
- Provide safe account deactivation and appropriate patient-data deletion/export workflows subject to approved policy.
**Exit criteria:** an end-to-end staffed-handoff test and lifecycle/retention tests pass in a controlled environment.

### Phase 7 â€” Production storage, security, and operations
**Status: Not production ready.**

- Select and implement a transactional operational database appropriate for concurrent appointment booking; do not assume local CSV locks provide multi-host transaction safety.
- Design production persistence for patient accounts, appointments, conversation checkpoints, pending actions, and handoff cases, including migrations and restore procedures.
- Implement end-user authentication/authorization, role-based access, least privilege, secret management, rate limiting, HTTPS/TLS, and secure deployment configuration.
- Define privacy notice/consent where applicable, data minimization, encryption/access policy, audit events, and retention/deletion with the responsible owner.
- Add monitoring, structured non-sensitive logs, alerting, backups, restore rehearsal, incident ownership, load/security testing, and rollback procedures.
- Keep API_ACCESS_TOKEN as service authentication only; never treat it as patient identity.
**Exit criteria:** security/privacy/operations review is approved, data recovery is demonstrated, and release-blocking risks have owners and evidence-based closure.

### Phase 8 â€” Full verification, deployment, and release decision
**Status: Not started for the new product direction.**

- Add/update tests for every new registration, authentication, authorization, bilingual, database, and end-to-end behavior.
- Run the focused tests, full pytest suite, compile checks, dependency checks, Compose validation, and container build.
- Review changes for secrets and accidental staging of .env, real data, scratch files, or isolated tests.
- Perform manual UI acceptance in Arabic and English, responsive layouts, keyboard accessibility, error recovery, and service restart scenarios.
- Deploy first to an isolated staging environment with synthetic data; verify health, authentication, migration, monitoring, backup/restore, and rollback.
- Release for real-patient use only after clinic data, identity/security, privacy, data storage, human escalation, and operational approvals are complete.
**Exit criteria:** all release checklist items have named owners and evidence; no unresolved critical/high risk remains; user explicitly approves the release.

## 4. Rules for phase execution

For each phase:

1. Inspect current files, Git status, and this plan before editing.
2. State the exact scope, affected files, assumptions, risks, and acceptance tests.
3. Make only changes belonging to the selected phase; preserve existing user changes.
4. Add/update tests alongside implementation.
5. Run focused tests first, then the full suite and applicable compile/dependency/build checks.
6. Inspect diffs and ensure secrets, .env, scratch files, isolated test files, and real patient data are not staged.
7. Update DEVELOPMENT_PLAN.md and ROADMAP.md with verified status, commands, pass/fail results, warnings, and blocked dependencies.
8. Report the result and wait for approval before starting the next phase.
9. Never commit, push, delete or reset local work without explicit approval.

## 5. Immediate next action

**First task:** resolve OpenAI API quota/billing outside the repository, while keeping the OpenAI provider unchanged. Then rerun a real Streamlit-to-API chat smoke test. Do not implement new registration or unrelated code during this unblock step.

After Phase 0 passes, start Phase 1 by agreeing the registration fields and identity-verification method. Production patient registration must not be implemented by inventing verification channels or relying on a patient-entered number alone.

## 6. Progress log

| Date | Phase | Result | Next dependency |
|---|---|---|---|
| 2026-10-15 | Phase 0 | Branch/upstream baseline matched; no unresolved Git conflicts reported; API readiness returned 200; targeted API/memory tests passed 19/19; direct OpenAI call returned 429 insufficient_quota / credit_balance_exhausted. | Restore usable OpenAI API quota and rerun full UI-to-agent chat smoke test. |
| 2026-10-15 | Plan | User confirmed OpenAI stays, patient self-registration creates a Patient ID after identity verification, production-readiness target, Arabic and English. | Confirm identity-verification method and registration fields in Phase 1. |

## 7. Links and existing project documents

- ROADMAP.md â€” repository-wide phase history and implementation evidence.
- docs/PRODUCTION_READINESS.md â€” current production limitations and operational/security checklist.
- docs/STREAMLIT_UI_ACCEPTANCE.md â€” manual UI acceptance cases.
- deployment/demo_data/README.md â€” isolation and limitations of synthetic demo fixtures.
- Repository: https://github.com/moamedmer68-commits/clinic-ai-customer-service

**Important:** This plan is an execution guide, not evidence that its phases are implemented or that the application is production ready. Change a phase to Completed only after its acceptance criteria have been tested and the evidence recorded.


### 2026-10-18 - Phase 10 verification checkpoint
- Reviewed this execution plan, `ROADMAP.md`, `docs/PRODUCTION_READINESS.md`, and `docs/CI_CD.md` before verification.
- Commit `71e76568fd4f4eb68d248670a0827d5f9d316d95` has a successful hosted GitHub Actions run #18, including the CI container image build: https://github.com/moamedmer68-commits/clinic-ai-customer-service/actions/runs/39129199285
- Local verification on the same working tree: full suite 120 passed in 7.74s; compileall passed; `pip check` found no broken requirements; `docker compose config --quiet` passed; `git diff --check` passed.
- Docker Desktop's Linux engine pipe was unavailable during this checkpoint, so local Compose runtime smoke could not be repeated. Hosted CI image build is confirmed; local service startup is not claimed for this run.
- Phase 10 is not complete: the production release checklist still requires clinic-approved FAQ/current schedule, end-user identity/authentication and authorization, operational privacy/security/retention decisions, transactional production persistence, a staffed escalation channel, backup/restore, security/load testing, manual UI accessibility/responsive acceptance, and an approved deployment/TLS/rollback plan. The known OpenAI quota blocker also prevents claiming a successful real UI-to-agent model smoke test.
- User changes and scratch/isolated files were preserved. No secrets or patient data were staged; no commit/push performed.


### 2026-10-18 â€” Repository organization checkpoint
- Moved eight local exploratory scripts (`isolated_test.py` through `isolated_test6.py`, `scratch.py`, and `scratch2.py`) from the repository root into `dev/experiments/`; added a README clarifying these are exploratory scripts, not maintained automated tests. Their contents were preserved.
- Kept runtime/import entrypoints (`agent.py`, `main.py`, `streamlit_ui.py`, `knowledge_base.py`, `ui_helpers.py`) at the root because the current Dockerfile, tests, and documented commands depend on those paths. A broader `src/` migration is deferred until it can be handled as a dedicated refactor.
- Verification after the move: full pytest suite â€” 120 passed in 7.45s; compile check passed; `docker compose config --quiet` passed; `git diff --check` passed (only existing LF/CRLF warnings).
- Existing modifications in `ROADMAP.md`, this plan, `tests/test_tools.py`, and `toolkit/toolkits.py`, plus `.vscode/` and the phase audit, were preserved. No secrets were read; no commit or push performed.
- Next execution dependency remains Phase 0: restore usable OpenAI API quota and complete a real Streamlit-to-API-to-agent chat smoke test before implementing registration/authentication phases.


### 2026-10-18 â€” Phase 0 runtime recheck
- Re-read the Phase 0 acceptance criteria before acting. Rebuilt and started the local Compose stack with `docker compose up -d --build`; both API and UI images built successfully.
- Runtime evidence: API container reached Docker `healthy`; `GET /health/live` returned HTTP 200; `GET /health/ready` returned HTTP 200; Streamlit root `GET /` returned HTTP 200 after startup.
- This confirms the containers and web endpoints start, but it does **not** prove the UI-to-agent OpenAI call succeeds. The previously recorded direct OpenAI smoke test failed with HTTP 429 `insufficient_quota` / `credit_balance_exhausted`. No real model response is claimed in this recheck.
- Phase 0 remains **blocked on usable OpenAI API quota**. Once the account/project has quota, rerun a genuine chat request through the UI and record the response or sanitized error/request ID. Keep the OpenAI provider unchanged.
- No application code, `.env`, or secrets were read or changed. Existing local modifications and untracked files were preserved. No commit, push, or merge performed.


### 2026-10-18 â€” Phase 0 genuine API-to-agent smoke test
- Rebuilt/started Compose and verified API readiness and Streamlit root as recorded above.
- Sent a synthetic, non-patient smoke request from inside the UI container to the API using the configured service credential without displaying or reading secret values: `POST /execute`, message `Hello, I need help with an appointment`, synthetic ID `9123456`, session `phase0-smoke-20261018`.
- Result: HTTP 500, request ID `d96182df-a964-458b-94cb-a05ce2445b12`, safe API error `agent_execution_failed`. Sanitized API logs for that request show three OpenAI Chat Completions HTTP 429 responses and the explicit cause `insufficient_quota` / `credit_balance_exhausted` (â€œno credits remainingâ€). This is a reproduced end-to-end blocker, not a health-check failure.
- Phase 0 remains blocked until OpenAI API billing/quota is restored. No provider/model change or fallback was introduced. The API and UI containers remain running.
- No app code, `.env`, or secret values were read/changed; the test used only synthetic input. Existing local modifications preserved; no commit/push/merge.


### 2026-10-18 â€” Phase 2 patient-account implementation checkpoint
- Implemented patient_accounts.py using SQLAlchemy models for patient accounts and opaque sessions. Passwords are salted and PBKDF2-HMAC-SHA256 hashed; raw session tokens are returned only at login and only their SHA-256 hashes are stored. Sessions expire after 12 hours and logout revokes the token.
- Added API flows: POST /patients/register (creates pending_review account; no Patient ID), staff-only pending queue and approval routes, POST /patients/login, GET /patients/me, and POST /patients/logout. An 8-digit Patient ID is generated only after approval; duplicate email registration is rejected.
- Added authenticated-patient enforcement to POST /execute when PATIENT_AUTH_REQUIRED=true (default and enabled in Compose). Requests without a valid patient session receive 401; a supplied patient ID that differs from the authenticated account receives 403. API_ACCESS_TOKEN remains a separate service credential.
- Added PostgreSQL service and persistent named volume to Compose, PATIENT_DATABASE_URL, pinned SQLAlchemy/PostgreSQL driver dependencies, .env.example settings, and ignored local account DB path. Existing application storage for appointments and conversations is not migrated by this phase.
- Added 5 focused tests for pending approval, Patient ID issuance timing, duplicate registration, staff authorization, login/me/logout/revocation, invalid credentials, and rejecting unauthenticated or mismatched patient access.
- Important limitation: staff approval currently uses a separately configured STAFF_REVIEW_TOKEN shared secret, not individual staff accounts/roles. Do not expose the review endpoints publicly; replacing this with authenticated staff identity/RBAC, rate limiting, lockout, database migrations, privacy review, and operational controls remains required before production.
- Phase 2 remains IN PROGRESS, not production-ready. The existing Streamlit UI has not yet been updated to provide registration/login and send the patient bearer token; this is Phase 3 work, so chat through the current UI will be denied by the Compose API until that integration is implemented. OpenAI provider/model unchanged. No commit or push.


### Phase 2 verification result â€” 2026-10-18
- Focused patient-account suite: 5 passed in 7.51s.
- Full suite with pinned SQLAlchemy 2.0.38 and psycopg 3.2.5 installed: 125 passed in 19.15s.
- compileall passed; pip check reported no broken requirements; docker compose config --quiet passed; git diff --check passed (only existing LF/CRLF warnings).
- Container image rebuild was attempted, but the build remained at Docker Hub metadata retrieval for python:3.12-slim without further output and was stopped; container build/runtime against PostgreSQL is therefore not verified in this checkpoint.
- Phase 2 remains in progress because the UI is not integrated with patient login, staff review still uses a shared token, and production security/operational criteria remain open.


### 2026-10-20 - Phase 2 security verification checkpoint
- Inspected the current branch (fix/phase-0-openai-quota-smoke-test), clean baseline commit 61a2641, account/session implementation, API authorization boundary, Compose PostgreSQL service, and existing account tests before editing.
- Baseline focused account tests: 5 passed in 3.12s.
- Added tests proving expired bearer sessions are rejected, two approved patients receive distinct 8-digit IDs and cannot submit each other's IDs to /execute, and conversation checkpoint keys differ for two patients even when they use the same client-provided session ID.
- Focused account/auth suite after changes: 8 passed in 4.21s.
- Full test suite: 128 passed in 15.31s.
- Test artifacts were kept under dev/test-artifacts/pytest/; added that path to .gitignore so local test output stays in the project but out of Git.
- Phase 2 remains IN PROGRESS, not production-ready. Account recovery is not implemented; staff approval still uses a shared STAFF_REVIEW_TOKEN instead of individual staff identities/RBAC; actual PostgreSQL container/runtime verification remains outstanding; and the frontend registration/login journey is Phase 3.
- No commit, push, reset, or deletion performed. No secrets or real patient data were read or used.


### 2026-10-20 - Phase 3 patient onboarding checkpoint
- Created and switched to branch feat/phase-3-patient-onboarding before starting Phase 3; existing local Phase 2 work remains present and uncommitted.
- Updated streamlit_ui.py with bilingual registration and sign-in forms using the existing /patients/register and /patients/login API endpoints. Registration explicitly tells the patient that clinic staff must approve the request before a Patient ID is issued.
- Removed the manually entered patient ID from the chat journey. The UI now uses only the Patient ID returned with a successful approved-account login, sends the bearer token with /execute, and calls /patients/logout when signing out.
- Added sign-out handling and kept language selection available before authentication. Authentication tokens stay in Streamlit server-side session state; they are not rendered into the page.
- Updated Streamlit AppTest coverage for unauthenticated onboarding, registration payload, successful login/session setup, bearer-authenticated chat using the server-issued patient ID, sign-out/new-session controls, and language switching.
- Focused verification: tests/test_streamlit_ui.py tests/test_ui_helpers.py tests/test_patient_accounts.py - 26 passed. Full suite after the final UI auth-expiry handling change: 130 passed in 11.25s.
- Phase 3 remains IN PROGRESS: manual browser acceptance at desktop/mobile sizes, keyboard/accessibility review, and a live API/model interaction have not been completed. OpenAI quota remains a previously documented dependency for a real agent response. Registration identity review still relies on the existing staff approval mechanism; shared staff-token/RBAC hardening is a security blocker, not resolved by this UI work.
- No commit or push performed. No secrets or real patient data were read or used.

### 2026-10-20 - Phase 4 workflow safety revalidation
- Created branch `feat/phase-4-agent-workflow-safety` while preserving all uncommitted Phase 2/3 changes; no commit or push.
- Reviewed existing routing, appointment specialist, API confirmation gate, pending-action persistence, FAQ fallback, handoff, and patient-session isolation tests before changing behavior. Existing safeguards already require a separately stored pending action and an exact confirmation before appointment mutation; patient/session thread scoping and cancellation of declined actions are covered.
- Focused Phase 4 regression: `pytest tests/test_appointment_agent.py tests/test_api.py tests/test_pending_actions.py tests/test_routing.py tests/test_faq.py tests/test_handoff.py tests/test_patient_accounts.py -q -p no:cacheprovider` - 66 passed in 8.75s.
- Full test suite: `pytest -q -p no:cacheprovider` - 130 passed in 11.13s.
- No workflow implementation change was justified by this test-only revalidation. Phase 4 remains IN PROGRESS because a real OpenAI-powered Arabic/English end-to-end acceptance run is blocked by the documented 429 insufficient_quota issue; clinic-approved data and a staffed human handoff are also not available. Tests use synthetic data and do not establish production readiness.
- No secrets or real patient data accessed. No commit/push.

### 2026-10-20 - Phase 5 approved clinic data readiness
- Created `feat/phase-5-approved-clinic-data` while preserving all existing uncommitted changes.
- Stopped the local demo UI/API processes. Removed the temporary `CARE_DESK_LOCAL_DEMO_MODE` bypass from `streamlit_ui.py`; normal patient onboarding and bearer-session enforcement are restored in source. The API defaults `PATIENT_AUTH_REQUIRED` to `true`; demo bypass settings were only per-process environment variables and were not written to `.env`.
- Reviewed `data/clinic_faq.json`: it is empty (`[]`), so there are no clinic-approved FAQ facts to ingest. Kept it empty rather than inventing clinic hours, fees, policies, or medical answers.
- Reviewed the configured appointment CSV and existing synthetic fixtures. The repository demo schedule is synthetic/historical and must not be represented as live clinic availability. No real schedule was supplied, so it was not replaced or relabeled as approved data.
- Existing strict FAQ source validation/index preflight and appointment CSV schema/state validation were re-tested. Focused suite (`test_knowledge_base.py`, `test_faq.py`, `test_demo_data.py`): 21 passed in 7.22s. Full suite: 130 passed in 11.38s.
- Phase 5 remains BLOCKED for real-clinic activation pending an authorized owner, clinic-approved bilingual FAQ content and source metadata, and an authorized current appointment schedule with timezone, slot ownership, conflict and update semantics. These are external approvals/data requirements and cannot safely be fabricated by code.
- Docker Desktop Linux engine is unavailable on this machine at this check; Compose runtime was not started. No secrets or real patient records were accessed; no commit/push.

### 2026-10-20 - Phase 6 handoff lifecycle hardening
- Created `feat/phase-6-handoff-lifecycle`; no commit/push yet because Phase 5 has external approval blockers and a source-encoding regression in `streamlit_ui.py` must be repaired before publishing.
- Implemented an explicit handoff status transition graph: pending -> acknowledged/cancelled; acknowledged -> resolved/cancelled; resolved/cancelled are terminal. Updates now use a SQLite immediate transaction and reject invalid transitions; idempotent same-state updates remain allowed and unknown case IDs return false.
- Added regression tests for illegal pending->resolved transition, reopening a resolved case, and unknown case updates. Handoff-focused suite: 10 passed. Full suite: 132 passed in 12.30s.
- Existing queue still only stores local cases; there is no staffed notification channel or authenticated staff dashboard/API for case management. No claim of real human notification is made. Retention/deletion rules need clinic/privacy owner decisions and are not invented here.
- Temporary local demo UI/API processes remain stopped; temporary onboarding bypass was removed from source. Docker Desktop engine unavailable. No secrets or real patient records accessed.

### 2026-10-20 - Phase 7 initial account security lifecycle
- Started `feat/phase-7-storage-security-ops` after pushing the current Phase 6 branch.
- Added staff-authenticated `POST /staff/accounts/{account_id}/deactivate`. Deactivation changes account status and revokes every active patient session in one SQLAlchemy transaction; unknown IDs return 404 and missing/invalid staff credentials are rejected.
- Added tests proving active sessions stop working after deactivation, deactivated accounts cannot log in, and staff authorization is required.
- Patient account tests: 10 passed. Full suite: 134 passed in 15.48s. Compile checks and dependency checks pass.
- Phase 7 remains in progress: production database migrations, role-based staff identities, login rate limiting, password recovery, audit trail, retention/deletion workflows, HTTPS/secret rotation, backups/restore, and load/security validation are not complete. The shared staff review token remains a prototype control and is not production RBAC.
- No `.env` secrets or real patient data accessed. No Docker runtime verification due unavailable Docker Desktop engine.


### 2026-10-23 — Phase 7/8 security and verification checkpoint
- Added persistent login throttling and minimal security audit events in security_controls.py; wired them into patient login and staff account approval/deactivation. Five invalid-credential attempts for the same normalized email identifier trigger a 15-minute lockout; successful login clears the failed-attempt record.
- Added tests for lockout, HTTP 429 response, audit-event data minimization, and clearing failures after successful login.
- Updated Dockerfile and GitHub Actions compile step to include security_controls.py.
- Verification: patient account tests 12 passed; full pytest suite 136 passed in 18.82s; compileall passed; pip check passed; docker compose config --quiet passed; git diff --check passed with an LF/CRLF warning.
- Phase 7 remains in progress. This per-identifier lockout is not a substitute for edge/IP rate limiting; shared staff token/RBAC, database migrations, account recovery, privacy/retention controls, TLS/secret rotation, backups/restore, and security/load testing remain open.
- Phase 8 remains in progress. Docker Compose image build could not execute because Docker Desktop's Linux engine pipe is unavailable. No push/commit was performed to trigger hosted CI. PostgreSQL runtime, manual bilingual/responsive/accessibility acceptance, real OpenAI model smoke test, staging, backup/restore and rollback rehearsal, and explicit release approval remain outstanding.
- No secrets or real patient data were accessed. No commit, push, reset, or deletion performed.


### 2026-10-23 — Phase 9/10 validation and project report
- Revalidated existing frontend behavior and production-readiness controls; no broad UI rewrite was needed because the current UI already includes bilingual onboarding/chat, session controls, validation, loading/errors and escalation status.
- Focused UI/API/handoff tests: 44 passed in 3.31s. Full suite: 136 passed in 15.18s. Compileall passed; pip check passed; Compose configuration passed; git diff --check passed with LF/CRLF notices.
- Docker image/runtime verification remains blocked because Docker Desktop's Linux engine pipe is unavailable. No hosted CI run was triggered because no push was authorized.
- Added docs/PROJECT_COMPLETION_REPORT_2026-10-23.md and updated README's test count to 136. The report distinguishes prototype functionality from production release blockers.
- Phase 9 manual browser/accessibility/live API acceptance and Phase 10 operational/security/clinic approval gates remain open. No secrets or real patient data accessed; no commit, push, or deployment.


### 2026-10-24 - Phase 0 restart and readiness recheck
- Re-read this development plan and checked the current working tree before acting. Preserved the existing uncommitted streamlit_ui.py changes and both untracked development-plan reports; no cleanup, reset, staging, commit, or push.
- Started the local FastAPI service on 127.0.0.1:8003 and Streamlit UI on 127.0.0.1:8501 using the existing virtual environment and local configuration; did not print or modify .env secrets.
- Verification: GET /health/ready returned HTTP 200 (status=ok, API auth enabled); Streamlit root / returned HTTP 200.
- Phase 0 is still BLOCKED for acceptance: this recheck did not establish a successful OpenAI-backed chat. The last documented real model request returned HTTP 429 insufficient_quota / credit_balance_exhausted. The next required action is to restore usable OpenAI API quota, then rerun the genuine UI-to-API-to-agent smoke test. Keep OpenAI as the provider.
- As required by the phase gate, Phase 1 registration/identity implementation was not started while Phase 0 remains blocked; its identity-verification method and registration requirements also require explicit agreement. No real patient data was used.

### 2026-10-24 - Phase 1 identity design prepared; implementation gated
- Created docs/REGISTRATION_IDENTITY_DESIGN.md after inspecting the existing registration/login/approval endpoints, patient account model, and Compose database configuration.
- The design documents the existing pending-review flow, minimum-data field proposal, and three identity-verification options (clinic staff review, email verification plus clinic approval, or SMS verification plus clinic approval), along with acceptance criteria and required clinic-owner decisions.
- No identity-verification code or new PII collection was added because the plan explicitly requires the verification method and required fields to be agreed first. Staff approval currently relies on a shared token and must be replaced by named staff identities/RBAC before production exposure.
- Phase 0 remains blocked by the previously reproduced OpenAI insufficient_quota / credit_balance_exhausted error. In this run, API readiness and Streamlit root both returned HTTP 200, but no successful real OpenAI chat was demonstrated. OpenAI provider unchanged.
- Existing local edits and untracked reports preserved. No .env values printed or changed; no real patient data used; no commit/push.
- Next action: restore usable OpenAI quota and perform the real UI-to-agent smoke test; product/clinic owner must choose the identity-verification method and confirm whether phone is mandatory before Phase 1 implementation can pass its design gate.


### 2026-10-24 — Self-registration decision and partial implementation
- Product owner explicitly confirmed: no identity verification. Phase 1 plan now records that decision as approved but INCOMPLETE until code and tests pass. Required behavior: register with name/email/password and optional phone, immediately issue unique Patient ID, establish bearer session automatically, and preserve password hashing, session controls, rate limiting, and per-patient authorization.
- Updated the /patients/register API route to return HTTP 201, approve the newly created account without an identity-check step, create a session, and return the patient profile plus bearer token. This affects new registrations only; no migration was run to automatically grant access to existing pending-review accounts.
- Updated the English onboarding copy and the Streamlit registration handler to accept the 201 response, store the issued token/profile server-side, and sign the patient in. Updated the UI test to expect the new direct-registration contract.
- Verification currently FAILS: the focused account/UI suite reports 11 failed and 7 passed because tests/test_patient_accounts.py and related tests still assert the previous pending-review/staff-approval workflow. These tests must be rewritten to verify the new approved product decision before this phase can be accepted. Do not mark Phase 1 complete.
- Arabic onboarding strings in streamlit_ui.py are already mojibake in the current file; this change did not attempt a broad encoding rewrite. Repair Arabic copy safely as a separate targeted edit.
- The API/UI service health is not evidence of a working OpenAI response. Phase 0 remains blocked by the documented OpenAI 429 insufficient_quota / credit_balance_exhausted issue. No .env secrets or real patient data accessed; no commit/push/reset.


### 2026-11-29 - Phase 3 React bilingual patient experience
- Branch: `feat/phase-3-bilingual-patient-experience`; prior uncommitted Phase 2.5 changes preserved.
- Language persistence, localized safe errors, masked patient ID and mixed-direction chat implemented.
- Verified: 9 mocked browser tests, 146 Python tests, frontend build, pip check and git diff check passed. Two existing LangGraph deprecation warnings; CRLF notices only.
- Manual owner acceptance and real Gemini acceptance remain pending. See `docs/PHASE_3_BILINGUAL_PATIENT_EXPERIENCE.md`. No commit or push. Next planned phase: Phase 4 agent workflow safety.


### 2026-11-29 - Phase 4 workflow safety hardening
- Branch: `feat/phase-4-workflow-safety-hardening`; prior uncommitted changes retained.
- Added deterministic doctor/date/operation checks, stored-proposal confirmation, no-proposal rejection, unseen-proposal cancellation, prompt identity minimization, Arabic clarification and urgent escalation handling.
- Full pytest: 159 passed, 2 existing deprecation warnings; compileall, pip check and git diff check passed.
- Live Gemini and clinical/production acceptance remain pending. See `docs/PHASE_4_WORKFLOW_SAFETY.md` for limitations and verification. No commit or push. Next: Phase 5 approved data.


## 2026-12-12 — Phase 5 synthetic data and Phase 6 internal support API

- Expanded the isolated phase25 synthetic schedule to 2,960 slots, preserving existing rows, with 10 fictional doctors and seven specialties. The bilingual FAQ fixture has 32 records. The local demo copy was extended without replacing the production data source.
- Live Gemini structured routing succeeded; embedding query and index build succeeded (32 records, dimension 3072). Live tool calling failed twice; the second diagnostic returned HTTP 504 from the provider. Live end-to-end acceptance remains open.
- Fixed the FAQ unknown-answer regression test to select the isolated empty corpus rather than inherit local runtime configuration. Added a regression for the expanded synthetic schedule, availability, booking, double-booking protection, reschedule and cancellation.
- Phase 6: added protected staff queue list, detail and lifecycle update endpoints; omitted thread references, enforced the existing shared staff token and wrote minimal status audit events. Added a staff API lifecycle/authorization regression.
- Verification: 161 pytest tests passed (two existing LangGraph deprecation warnings); pip check passed; git diff --check passed with line-ending notices only.
- Remaining: clinic-approved production data (synthetic demo is not real data), live Gemini tool calling, staff dashboard and named identities/RBAC, staffed notification channel, retention policy, transactional storage/migrations, account recovery, production security and deployment verification. No claim of production readiness.


### Phase 6 continuation — internal staff console
Implemented the internal, same-origin staff queue console with active-case filters, terminal-case lookup, status actions, in-memory access key and lock. It is opt-in for the isolated demo via --staff-console with a dedicated DEMO_STAFF_REVIEW_TOKEN. Staff API remains protected; patient proxy remains unchanged. Focused backend tests: 12 passed; mocked Playwright staff console workflow: 1 passed. Real staffed notification, individual staff identity/RBAC, retention and patient data export/deletion policies and end-to-end operational acceptance remain open. No automatic deletion or external notification was enabled.


### Phase 7 start — transactional appointments (2026-12-12)
Added an opt-in SQLAlchemy appointment store, atomic conditional booking and cancellation, transactional rescheduling with rollback, validated initial CSV import and fail-closed SQL selection. The demo remains isolated in CSV mode. Compose and the environment example support the new URL. The synthetic 2,960-slot fixture passed validation; 18 focused tests passed on SQLite, including the concurrent booking race. Docker Desktop's engine was unavailable, so real PostgreSQL testing and migration are still pending. See docs/APPOINTMENT_DATABASE.md. No live data migration performed. Staff RBAC, shared checkpoint/pending/handoff storage, account recovery, retention, monitoring, backups and release acceptance are still open.


### Phase 8 start — final verification (2026-12-12)
Recorded 13 open gaps in docs/GAPS.md per owner direction. Local checks: 166 Python tests passed (2 warnings), pip check and compileall passed, Compose config passed, frontend build passed, 10 browser tests passed and 1 real-backend test skipped. CI extended with PostgreSQL 16 integration and frontend build/browser/image jobs; focused SQLite tests still pass (4). Actual PostgreSQL/hosted CI/image results, live Gemini workflow, owner UI acceptance, staging and release remain unverified or blocked. See docs/PHASE_8_VERIFICATION_2026-12-12.md. Advancing Phase 8 does not waive prior release gates.


### Phase 8 continuation — verified hosted CI and browser/auth flow
CI run 48985097545 for 80a44c8 passed: 169 Python tests including PostgreSQL 16, 10 mocked browser tests (1 opt-in skipped), both Docker image builds. A disposable real browser/FastAPI authentication and patient isolation test was added and passed locally; its new CI step awaits verification. Latest live Gemini smoke failed with GoogleAPIError; production migration and release are not approved. GAPS.md and the Phase 8 report were updated.


### Phase 8 continuation — isolated staging and recovery
Hosted CI run 48997183548 for 00ab70a passed, including actual browser-to-backend authentication. Project-local synthetic recovery rehearsal passed for five SQLite stores and two source files, including 2,960 appointment slots, login/session, audit, handoff, pending action and checkpoint. Corruption and overwrite protection passed. Standalone internal staging Compose validated; CI now includes disposable PostgreSQL migration, API restart and dump/restore checks. Hosted staging execution is pending. See docs/STAGING_RECOVERY.md. No existing runtime data, machine settings or other project files were changed; no production deployment.


### Continuation — staging evidence and staff security
Hosted CI run 48998174914 for e6e2612 passed all jobs, including disposable PostgreSQL staging import of 2,960 synthetic slots, frontend proxy authentication, API restart/persistence and database dump/restore. Named staff accounts, three backend-enforced roles, revocable hashed sessions, identity audit, staff login throttling and admin-only per-process metrics added. Local full Python suite 167 passed (two existing warnings), focused staff backend 3 passed, mocked staff browser suite 2 passed. See docs/STAFF_SECURITY.md. New revision hosted CI pending. Legacy mode retained for backward-compatible local demos; named rollout, production security/privacy, centralized alerting and real-data deployment remain open. No machine settings or existing .env changed.
