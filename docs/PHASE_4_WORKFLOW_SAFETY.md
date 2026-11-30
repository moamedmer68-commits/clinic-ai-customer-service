# Phase 4 — Agent workflow safety hardening

Date: 2026-11-29
Branch: feat/phase-4-workflow-safety-hardening

Scope: Phase 4 in docs/DEVELOPMENT_PLAN.md. Prior uncommitted Phase 2.5 and Phase 3 changes remain in the working tree.

Implemented:
- Remove automatic patient ID injection into supervisor and worker prompts. Redact the current numeric ID from string message content sent to the model. Server-side patient identity and checkpoint state remain unchanged.
- Require an unambiguous doctor from the existing roster and explicit complete numeric dates and times before dispatching appointment mutations. Normalize Arabic-Indic digits; reject invalid dates and ambiguous alternatives. The prepare tool independently checks the routed operation, doctor and exact ordered appointment slots.
- The booking node renders confirmation details from the stored proposal rather than trusting model success claims. No proposal means no claim of mutation.
- Exact standalone YES/NO or supported Arabic equivalents without a pending action never trigger a new model invocation when the graph is available. Pending confirmations are scoped to the patient/session; failures in model generation cancel proposals before the error response.
- Localize clarification, fallback, pending confirmation, rejection, completion and medical refusal responses; detect Arabic handoff and complaint signals. Urgent medical signals interrupt pending confirmations and provide immediate emergency guidance without needing a model. Queue persistence does not imply human contact.
- Suppress exception tracebacks in selected execution paths; preserve safe error codes.
- Add 13 regression cases and adjust two earlier assertions to enforce the hardened behavior.

Verification: 159 Python tests passed in 12.45 seconds, including mocked Gemini adapter and actual isolated appointment mutation tests; compileall, pip check and git diff --check passed. Two existing LangGraph deprecation warnings and line-ending notices. No live model request was made.

Limitations: the strict mutation parser deliberately asks for a complete restatement when the user supplies relative dates, Arabic transliterated doctor names not in the roster, or details split across turns; support for richer natural-language date parsing remains open. Patient IDs remain in server-side graph state; redaction is not a general-purpose PII filter. Medical signal detection is heuristic and not clinically validated. Live Gemini behavior, true staffed escalation, action-specific replay protection across distinct proposals, transactional multi-host booking and production readiness remain open. No commit, push, merge or deployment.

Next: Phase 5 — Approved clinic knowledge and appointment data, using synthetic fixtures until approved data is supplied.
