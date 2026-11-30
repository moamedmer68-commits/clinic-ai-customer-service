# Phase 3 — Bilingual patient experience (2026-11-29)

Branch: feat/phase-3-bilingual-patient-experience

Scope: complete the independent UI work in Phase 3 of docs/DEVELOPMENT_PLAN.md while Phase 2.5 live Gemini acceptance awaits a key. The existing React frontend supersedes the historical Streamlit implementation for primary patient UI.

- Persist only the non-sensitive language preference in localStorage.
- Translate recognized API errors and validation messages using stable codes; unknown server error details are not rendered.
- Mask patient IDs by default; authenticated patients can deliberately reveal their own ID. Reset visibility at logout.
- Use automatic message direction and left-to-right email and telephone fields.
- Keep conversation content intact during language changes and clear it on logout.
- Preserve direct registration, patient bearer authorization and server-side appointment confirmation.

Verification: nine Playwright browser tests passed with mocked API responses (including language persistence, translated errors and ID masking); TypeScript/Vite build passed; full Python suite 146 passed, two existing LangGraph deprecation warnings; pip check passed; git diff --check passed with LF/CRLF notices.

Remaining acceptance: manual owner review, real UI/API/Gemini interaction after key setup. No new real backend browser test was run in this phase. Production readiness is not claimed.

Git: switched to a new branch with prior uncommitted Phase 2.5 changes intact. The branch does not constitute a separate committed snapshot. No commit, push or merge performed.

Next planned phase: Phase 4 — Core agent workflows and conversation safety.
