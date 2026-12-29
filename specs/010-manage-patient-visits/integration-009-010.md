# Integration 009 + 010 over 001–008

**Date:** 2026-12-29 · **Branch:** `chore/integrate-009-010` (from `main` @ `a12de51`, `--no-ff` merges of `feature/009-reserve-and-move-visits` then `feature/010-manage-patient-visits`; no conflicts, no push, `main` untouched).

| Check | Environment | Result |
| --- | --- | --- |
| 009 + 010 suites | PG16 `caredesk-003-pg` | 20 passed |
| 006 + 007 + 008 | PG16 | 31 passed |
| 004 grants (excl. compat) | PG16 | 16 passed |
| 003 lifecycle | PG16 | 17 passed |
| 002 migration | PG16 | 29 passed |
| 004 compat + 001 tenancy at head `008_manage_patient_visits` | PG16 | 41 passed |
| **New** `tests/integration_009_010` full journey | PG16 | 1 passed |
| `npm run typecheck`, default-off build, enabled build | Node | pass |
| Playwright directory/discovery/scheduling/booking/patient-portal/workplace (Edge) | browser | 3+7+3+3+3+5 passed |

Journey covered: anonymous doctor discovery with live date filter → live slots → booking with exact terms → receipt → slot subtracted → `/visits/{id}` and verified `/me/appointments` → foreign patient gets empty list/404 → atomic move (old slot freed, one successor) → AI-offline support ticket → cancellation → past bucket, slot restored.

Open (unchanged): human acceptance T017 (SC-002/SC-003) for 010 and the 009 human gates; D01/D03/D04/D05; features remain default-off.
