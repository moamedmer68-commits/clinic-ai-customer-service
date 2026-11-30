# Phase 2.5 — UI Redesign, Authentication, and Gemini Migration

**Date:** 2026-11-29  
**Branch:** feat/phase-2-5-gemini-ui-redesign  
**Status:** Active

This document is the execution checklist for the next development cycle. The authoritative decisions, compatibility notes, actual baseline results, and approval constraints are in `DEVELOPMENT_PLAN_2026-11-29.md`.

## Workstream 1 — Test repair and auth
- [x] Update tests that still expect HTTP 202/pending-review registration.
- [x] Assert direct registration returns HTTP 201 with a unique Patient ID and bearer session.
- [x] Retain duplicate email, invalid login, expiry, logout/revocation, throttling, and cross-patient isolation tests.
- [x] Add tests for authenticated patient execution.
- [x] Run focused tests and the full suite (141 passed).

## Workstream 2 — Frontend
- [x] Review the five My Clinic reference screenshots and HTML prototype: https://drive.google.com/drive/folders/1-7O4wTWKwHo65ufswCjiyVmvXnGfmYu3
- [x] Extract design tokens and build shared React + TypeScript + Vite components.
- [x] Build Sign In and Create Account using one design system.
- [x] Add Arabic RTL and English LTR.
- [x] Add responsive desktop/tablet/mobile behaviour and accessible states (manual owner review remains pending).
- [x] Connect to the existing registration/login/me/logout APIs.
- [x] Add a secure patient-only execution endpoint; never expose service tokens to the browser.

## Workstream 3 — Gemini chat
- [x] Replace the shared OpenAI chat factory with the LangChain Google Gemini integration.
- [x] Default to gemini-3.8-flash (GEMINI_CHAT_MODEL override).
- [x] Read GEMINI_API_KEY only on the backend.
- [ ] Verify Supervisor, Information Agent, Booking Agent, tool calling, and structured output with mocks.
- [ ] Run a live smoke test only after a valid key is configured.

## Workstream 4 — Gemini embeddings / RAG
- [x] Replace OpenAIEmbeddings with GoogleGenerativeAIEmbeddings.
- [x] Default to gemini-embedding-001 (FAQ_EMBEDDING_MODEL override).
- [x] Use a new model-specific index; never mix provider vectors.
- [ ] Rebuild only from clinic-approved non-empty FAQ content.
- [x] Test Arabic/English retrieval and safe no-answer with deterministic test embeddings; live Gemini vector-dimension verification awaits the API key.

## Workstream 5 — Demo accounts and cleanup
- [ ] Create two synthetic accounts in a separate local demo database.
- [ ] Verify login, logout, expiry, and isolation before sharing credentials privately with the owner.
- [ ] Audit dependencies before removing any OpenAI packages.
- [ ] Remove only proven-unused packages and generated/cache files.
- [ ] Preserve real data, user files, fixtures, and untracked experiments.

## Exit gate
All tests pass; the new auth UI is accepted by the owner; both synthetic accounts work and remain isolated; all runtime LLM and embedding calls use Gemini; no secrets appear in browser code; frontend build and Docker checks pass. No commit/push/deploy without owner approval.


## Execution evidence — 2026-11-29

- Full pytest suite: **141 passed**.
- Focused provider/auth/RAG suite: **57 passed**.
- Frontend: TypeScript check and Vite production build passed with Vite 6.4.6.
- Frontend dependency audit: **0 vulnerabilities**.
- Python dependency check: no broken requirements.
- Python compileall: passed.
- Docker Compose config validation: passed using placeholder values; no container build or deployment is claimed.
- Gemini chat and embedding clients instantiate with fake test keys. No live Google API call has been made because the owner has not configured a Gemini key in the local environment.
- The clinic FAQ source remains empty; no live vector index was generated and no clinic facts were invented.
- UI manual review, demo-account creation, dependency cleanup, and owner acceptance remain open.


## Workstream 2 — Browser verification update (2026-11-29)

- Improved the light theme, contrast, mobile controls and Arabic typography; removed external font requests.
- Patient profile is no longer read from a browser cache. Restored sessions must pass /patients/me before the portal is displayed.
- Sign-out clears local state immediately and aborts outstanding chat requests; late responses are discarded. API requests have bounded timeouts. The backend contract is unchanged.
- Added accessible password labels, keyboard focus styling, IME-aware message submission and reduced-motion handling.
- Structured text blocks from Gemini-compatible API responses are rendered as text.
- Playwright browser tests in Microsoft Edge: 7 passed, including 1280/800/360px layouts, RTL/LTR, registration validation, mocked authentication/chat/logout, stale session removal, password visibility, and late response isolation.
- TypeScript and Vite production build: PASS. npm audit: 0 known vulnerabilities.
- Browser API calls were mocked with synthetic data; no live Gemini test or permanent demo-account creation occurred.
- Remaining gate: owner visual approval, real backend browser integration, and a live Gemini test in the corresponding later workstream.
- Run browser checks locally from frontend with npm run test:ui (Microsoft Edge installed). No commit or push.


## Latest Phase 2.5 execution status — 2026-11-29

The six workstreams have been implemented locally. See [execution and acceptance report](PHASE_2_5_EXECUTION_REPORT_2026-11-29.md) for the authoritative current result. The previous 141-test and legacy SDK results are historical; the updated suite has 146 passing tests and the actual backend browser authentication check passed for both synthetic demo accounts. Runtime now uses langchain-google-genai 4.5.3 / google-genai 3.6.1 / LangGraph 1.2.24. Cleanup and isolated demo account creation are complete. Live Gemini generation/embeddings and approved-content indexing cannot be marked complete until a valid local GEMINI_API_KEY and approved FAQ content are supplied; owner visual acceptance is also pending. No commit, push, or deployment.
