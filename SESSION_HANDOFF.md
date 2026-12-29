# CareDesk session handoff

**2026-12-29 · local synthetic verification**

## Integration 013 and 014

`chore/integrate-013-014` starts at `chore/integrate-011-012` (`59b972c`). It fast-forwards to 013 (`2d7b782`) and merges 014 (`09d0826`) in `848c4d1`. The integration branch contains `16640f1` for the published clinic picker and direct fallback fixes and `bde6d40` for regression coverage.

- Alembic has one head at `012_ground_clinic_reception`. Revision 012 explicitly depends on `011_govern_support_cases`. A downgrade to 011 preserves support evidence. Empty databases complete `012 → 011 → 010 → 012`. The downgrade guard refuses removal of committed receptionist evidence.
- The receptionist reads the published bilingual clinic directory. It offers direct booking and support links and preserves the active conversation on language switch. With both features enabled, `/work/handoffs` belongs to support governance and `/work/assistant/handoffs` opens the assistant queue.
- Backend switches remain default-off. Set `SUPPORT_GOVERNANCE_ENABLED=true` or `AI_RECEPTIONIST_ENABLED=true` only in an authorized test environment with their existing booking or patient-portal prerequisites. The receptionist clinic picker uses the provider directory when `PROVIDER_DISCOVERY_ENABLED` and `VITE_PROVIDER_DISCOVERY_ENABLED` are enabled. The separate frontend switches are `VITE_SUPPORT_GOVERNANCE_ENABLED` and `VITE_AI_RECEPTIONIST_ENABLED`.

### Verification

| Check | Result |
| --- | --- |
| PostgreSQL 16 Features 006–014 plus integration 009/010, 011/012 and 013/014 | 95 passed, 0 failed, 0 skipped. Two existing Starlette/Pydantic warnings. |
| Migration and rollback, included in the PostgreSQL suite | Single head, forced RLS and denied direct runtime reads, clean round trip, retained support audit and guarded downgrade. |
| Frontend TypeScript and Vite | Both builds passed. The default-off build contained zero 013/014 feature chunks. Both lazy bundles appeared in the opt-in build. |
| Playwright on Edge | 18 UI regression tests and one live browser-to-PostgreSQL journey passed. |

The live journey uses a synthetic patient session and the deterministic receptionist adapter. It selects a published clinic, discovers a doctor and available time, confirms a booking through the booking authority, and records a support case. A separate staff session acknowledges the case. The API journey also verifies that Feature 013 can read the durable case.

Run the live browser journey from the repository root with `& .\tests\integration_013_014\run-browser.ps1` under PowerShell 5.1. It uses the existing disposable `caredesk-003-tests` network and `caredesk-001-test-runner:latest` image, Microsoft Edge, and the frontend's installed dependencies. The fixture creates a unique schema and restricted runtime role and removes its synthetic session on exit.

The live screenshots are saved locally under `frontend/test-results/reception-integration`.

- [Doctor and availability](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/01-doctor-availability-en.png)
- [Booking receipt](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/02-booking-receipt-en.png)
- [Support receipt in Arabic RTL](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/03-persisted-handoff-ar.png)
- [Staff acknowledgment](frontend/test-results/reception-integration/reception-journey-publishe-3d909-receipt-and-staffed-handoff/04-staff-acknowledgement-en.png)

### Rollback and acceptance

Disable the relevant backend switches and rebuild with the corresponding frontend switches disabled. Preserve committed visits, cases and audits. Use the guarded schema downgrade only on a validated empty disposable target.

The human review requirements remain open in [013 review](specs/013-govern-support-cases/review.md) and [014 review](specs/014-ground-clinic-reception/review.md). This includes independent reviewers, native Egyptian Arabic review, clinical wording sign-off, the sealed provider evaluation and staffed rehearsal. Feature 017 remains unstarted.

## Parallel feature worktrees

| Feature and branch | Implementation checkpoint | Verified locally |
| --- | --- | --- |
| 015 · `feature/015-deliver-queue-updates` · `.worktrees/015` | `f20ed5c` | 8 PostgreSQL 16 tests, 4 Edge tests, default-off and opt-in builds. Waitlist matching, private queue polling, preferences, simulated delivery and consent withdrawal. |
| 016 · `feature/016-reconcile-clinic-payments` · `.worktrees/016` | `d26c854` | 13 PostgreSQL 16 tests, 3 Edge tests, default-off and opt-in builds. Sandbox deposits, verified booking evidence, bounded refunds, and electronic settlement alongside the cash drawer. |

Both worktrees use the 013/014 merge as their base and have a single Alembic head when checked independently. Feature 015 automatic outbox processing and event-inbox replay remain open alongside the cursor-based stream. The Feature 016 parent needs to be pinned explicitly in a future combined integration. [015 handoff](.worktrees/015/specs/015-deliver-queue-updates/SESSION_HANDOFF.md) · [016 handoff](.worktrees/016/specs/016-reconcile-clinic-payments/SESSION_HANDOFF.md)
