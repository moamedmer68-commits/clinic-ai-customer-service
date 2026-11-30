# CareDesk — Approved Development Plan (2026-11-29)

**Repository:** doctor-appoitment-multiagent  
**Working branch:** feat/phase-2-5-gemini-ui-redesign  
**Baseline branch:** chore/organize-project-structure  
**Status:** Active — plan recorded; implementation begins with baseline test repair and the new patient-facing frontend.  
**Owner decisions:** Arabic + English; direct patient self-registration; preserve patient bearer sessions and server-side authorization; redesign login/register to match the My Clinic reference; migrate runtime LLM and embeddings from OpenAI to Gemini.

## 1. Decisions that supersede older documents

This plan is the latest approved product direction and supersedes the older OpenAI-only decision in the historical development plan.

- **Chat model:** use the currently supported Gemini Flash model. The previously approved `gemini-2.5-flash` is deprecated/restricted for new projects; the implementation default is `gemini-3.8-flash`, configurable through environment variables.
- **Embedding model:** use `gemini-embedding-001`. The previously approved `text-embedding-004` is deprecated and is not a safe new integration target.
- **API key:** `GEMINI_API_KEY`, obtained from Google AI Studio. It must remain server-side and must never be exposed to browser code.
- **Patient registration:** self-registration is direct; no OTP or staff approval. Successful registration creates a unique Patient ID and an authenticated bearer session.
- **Authentication:** keep password hashing, session expiry/revocation, login throttling, and patient-to-session authorization. Never trust a Patient ID supplied by the browser without matching it to the bearer session.
- **UI:** Sign In and Create Account share one coherent design system based on the supplied My Clinic reference.
- **Git:** no commit, push, merge, or deployment without explicit approval.

### Model compatibility note

The user's earlier model choices are retained here as decision history, not as deployable defaults:
- `gemini-2.5-flash`: Google now limits 2.5 model access to projects that actively used them previously; Google announced the 2.5 Flash shutdown/routing change effective 2026-12-01. Use `gemini-3.8-flash` for new work.
- `text-embedding-004`: deprecated; use `gemini-embedding-001` for this text-only FAQ RAG workflow.

Official references:
- Gemini model catalogue: https://ai.google.dev/gemini-api/docs/models
- Gemini embedding API: https://ai.google.dev/api/embeddings
- Gemini deprecation announcements: https://ai.google.dev/gemini-api/docs/deprecations
- LangChain Google embeddings integration: https://docs.langchain.com/oss/python/integrations/embeddings/google_generative_ai

## 2. Actual repository baseline — 2026-11-29

- Correct repository opened by the owner's VS Code: `D:\\LLM\\doctor-appoitment-multiagent-main\\doctor-appoitment-multiagent`.
- New branch created from the clean `chore/organize-project-structure` branch: `feat/phase-2-5-gemini-ui-redesign`.
- Python: 3.12.13.
- Baseline full test run: **126 passed, 10 failed** (136 total).
- All 10 current failures are in `tests/test_patient_accounts.py` and expect the older staff-review registration flow (HTTP 202 and pending accounts). Current product code already implements the approved direct-registration flow (HTTP 201, unique Patient ID, automatic bearer session). Update the stale tests to the approved product decision; do not reintroduce staff approval to make old tests pass.
- Do not interpret the earlier 156/156 report from a different working tree as the baseline for this exact repository.

## 3. Implementation phases

### Phase 2.5-A — Baseline repair and authentication acceptance
1. Update the outdated patient-account tests to assert direct self-registration and automatic sign-in.
2. Retain tests for duplicate email, invalid credentials, login throttling, session expiry/revocation, Patient ID uniqueness, and cross-patient isolation.
3. Add tests for the patient-facing execution endpoint described in Phase 2.5-B.
4. Run the focused patient/auth tests, then the full suite; record actual results in `ROADMAP.md`.
5. Do not change product authentication behaviour simply to satisfy obsolete tests.

### Phase 2.5-B — My Clinic-inspired frontend
Reference source of truth: My Clinic Google Drive folder  
https://drive.google.com/drive/folders/1-7O4wTWKwHo65ufswCjiyVmvXnGfmYu3

Before finalizing the UI:
- Inspect all five reference screenshots and the interactive HTML prototype in the folder.
- Extract the actual design tokens, typography, spacing, colors, radii, cards, buttons, input styles, and layout.
- Build a single responsive React + TypeScript + Vite frontend under `frontend/`.
- Sign In and Create Account must share the same visual identity and components.
- Support Arabic RTL and English LTR, language switching, desktop/tablet/mobile layouts, keyboard navigation, visible focus, validation, loading, and error states.
- Preserve the existing backend registration/login/me/logout contracts.
- Do not fabricate clinic facts, appointment availability, staff pages, or patient records.

#### Secure frontend/API boundary
- The browser must never receive `API_ACCESS_TOKEN`, `STAFF_REVIEW_TOKEN`, or `GEMINI_API_KEY`.
- Keep the existing service-authenticated `POST /execute` route for trusted service clients.
- Add a separate patient-session endpoint (planned: `POST /patient/execute`) that requires a valid patient bearer session and verifies that the requested Patient ID matches that account.
- The patient endpoint must require authentication even when local-only test settings disable the legacy service-client gate.
- The Vite development proxy forwards same-origin `/api` requests to FastAPI without embedding secrets in browser JavaScript.
- Production static hosting/reverse-proxy configuration must preserve the same bearer-session boundary.

### Phase 2.5-C — Gemini LLM migration
- Replace every runtime OpenAI chat call, including the shared LLM factory used by Supervisor, Information Agent, Booking Agent, structured responses, and tool calls.
- Default model: `gemini-3.8-flash`; configurable as `GEMINI_CHAT_MODEL`.
- API key: `GEMINI_API_KEY`.
- Preserve LangGraph message/tool behaviour, confirmation gates, Arabic/English support, medical safety, and existing error boundaries.
- Use mocked provider tests in CI; live tests run only when a valid Gemini key is configured locally.
- Remove OpenAI runtime dependencies only after a repository-wide import and dependency audit proves they are unused.

### Phase 2.5-D — Gemini embeddings and RAG migration
- Replace OpenAI embeddings with `gemini-embedding-001`; configurable as `FAQ_EMBEDDING_MODEL`.
- Use the Google integration through `langchain-google-genai`; a dependency dry-run confirmed `langchain-google-genai==2.0.11` can coexist with the repository's current `langchain==0.3.18`, `langchain-core==0.3.45`, `langgraph==0.2.70`, and `protobuf==5.29.3`.
- Do not mix OpenAI and Gemini vectors. Use a new Gemini index directory or a verified model-aware rebuild; preserve the previous index as rollback until the new one passes retrieval tests.
- Rebuild only from a non-empty, clinic-approved FAQ corpus. The current canonical clinic FAQ is intentionally empty; do not invent content or use patient data.
- Test Arabic and English retrieval, empty corpus, missing answer, vector dimensions, metadata, and index rebuild behaviour.

### Phase 2.5-E — Synthetic demo accounts
- Create two synthetic patient accounts in a dedicated local demo database, isolated from production and real patient data.
- Use random strong passwords; verify login, logout, expiry, and account isolation.
- Keep credentials and the demo database out of Git, frontend bundles, logs, and tracked docs.
- Share the two credential pairs with the owner privately in the chat only after the accounts have been created and tested.
- Never use real patient data for demo accounts.

### Phase 2.5-F — Repository cleanup and dependency audit
- Audit imports, dependency manifests, Docker files, CI, and scripts before removing any package.
- Remove only proven-unused runtime dependencies and generated/cache artifacts.
- Keep source, tests, fixtures, migrations, and user-created research/experiment files unless individually reviewed and confirmed disposable.
- Organize UI/frontend assets under `frontend/`; keep backend modules and existing entrypoints working until a separate safe refactor is approved.
- Never delete databases, clinic data, user files, or untracked work by broad cleanup commands.

## 4. Acceptance criteria

- [x] All patient-account tests reflect direct registration; no stale staff-approval expectations remain.
- [x] Full pytest suite passes (141 passed on 2026-11-29).
- [ ] Sign In and Create Account visually match the supplied reference and each other.
- [ ] Arabic RTL and English LTR pass on desktop, tablet, and mobile.
- [ ] Patient frontend works through the secure bearer-session API boundary without service/API secrets in browser assets or requests.
- [ ] Two synthetic demo accounts work and cannot access each other's data.
- [x] All runtime chat/agent calls use the Gemini provider factory (`gemini-3.8-flash` default).
- [x] All semantic FAQ embeddings use Gemini (`gemini-embedding-001` default); the new index path is isolated from legacy vectors.
- [x] RAG tests pass using synthetic fixtures; real indexing remains blocked until approved FAQ content exists.
- [x] Python compile, dependency check, Docker Compose validation, and frontend typecheck/build pass. Git diff check remains to be run.
- [ ] A live Gemini smoke test passes after the owner supplies a valid Google AI Studio key.
- [ ] The owner reviews the UI before commit, push, merge, or deployment.

## 5. Execution rules

1. Work only on `feat/phase-2-5-gemini-ui-redesign`.
2. Inspect files and diffs before each change; preserve user data and untracked files.
3. Implement one subphase at a time, with tests alongside code.
4. Never print or copy secret values from `.env`.
5. Do not claim a live Gemini test without a valid key and a real successful request.
6. Do not create demo credentials until the isolated demo database and test flow are ready.
7. Do not commit, push, merge, or deploy without explicit approval.

## 6. Immediate next tasks

- [x] Identify the correct repository opened in VS Code.
- [x] Create the dedicated feature branch from the clean current branch.
- [x] Record this approved plan in the repository.
- [x] Run the actual repository's baseline test suite.
- [x] Repair the 10 stale patient-account tests; full suite now passes.
- [x] Inspect the five My Clinic reference assets and extract design tokens.
- [x] Scaffold and implement the shared React auth/chat frontend.
- [x] Add the secure patient execution endpoint.
- [x] Migrate chat and embedding provider factories/configuration to Gemini.
- [ ] Create and verify two isolated synthetic demo accounts.
- [ ] Complete cleanup and acceptance checks.


## Execution progress — 2026-11-29

- Full suite after auth-test repair and Gemini provider migration: **141 passed**.
- Focused auth/provider/RAG/API suite: **57 passed**.
- My Clinic screenshots (five pages) and interactive HTML were reviewed. Shared CareDesk React + TypeScript + Vite auth/chat UI is scaffolded under `frontend/`; it uses the reference palette (navy/teal/mint/white), shared Sign In/Create Account components, and Arabic RTL/English LTR.
- Patient browser API path `POST /patient/execute` now enforces a patient bearer session and Patient ID match without exposing the service API token. Legacy `POST /execute` remains service-token protected.
- Runtime chat and embeddings now use `langchain-google-genai`; `GEMINI_API_KEY` is backend-only. The old selected model names were replaced by currently supported defaults `gemini-3.8-flash` and `gemini-embedding-001`.
- Frontend build passes on Vite 6.4.6; `npm audit` reports 0 vulnerabilities.
- `pip check`, Python compileall, and Docker Compose config validation pass.
- The local `.env` was not read or modified. Add a valid `GEMINI_API_KEY` locally before any live Google API smoke test. No live Gemini call is claimed.
- The canonical clinic FAQ is empty, so no Gemini vector index was generated.
- Still open: manual owner UI review, two isolated synthetic demo accounts, live Gemini smoke test after key setup, dependency/repository cleanup, and final git diff check.


## Latest Phase 2.5 execution status — 2026-11-29

The six workstreams have been implemented locally. See [execution and acceptance report](PHASE_2_5_EXECUTION_REPORT_2026-11-29.md) for the authoritative current result. The previous 141-test and legacy SDK results are historical; the updated suite has 146 passing tests and the actual backend browser authentication check passed for both synthetic demo accounts. Runtime now uses langchain-google-genai 4.5.3 / google-genai 3.6.1 / LangGraph 1.2.24. Cleanup and isolated demo account creation are complete. Live Gemini generation/embeddings and approved-content indexing cannot be marked complete until a valid local GEMINI_API_KEY and approved FAQ content are supplied; owner visual acceptance is also pending. No commit, push, or deployment.
