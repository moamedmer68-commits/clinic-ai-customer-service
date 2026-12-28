# Feature 004 session handoff

**2026-12-28** · Branch `feature/004-manage-workplace-grants` · Isolated worktree `.worktrees/004` · Synthetic local implementation and automated verification complete.

## Implementation status

- Completed and checked **24 of 25 tasks (96.0%)** in [tasks.md](tasks.md): `T001`–`T023` and `T025`.
- **1 task remains explicitly OPEN** for human sign-off:
  - **T024 (`SC-003`)**: Two-reviewer independent bilingual walkthrough protocol is prepared in [review.md](review.md); actual execution and sign-off by two independent human reviewers (including native Arabic review) remain pending.

## Delivered scope and key files

- **Entry record & frozen OpenAPI (`T002`, `T003`)**: [entry.md](entry.md), updated [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/interface.md](contracts/interface.md), and frozen OpenAPI 3.1.0 contract [contracts/workplace-grants.openapi.yml](contracts/workplace-grants.openapi.yml) (8 versioned TEAM endpoints).
- **Database revision (`migrations/versions/003_workplace_grants.py` + `.sql` / `_downgrade.sql` / `_directory.sql` / `_directory_downgrade.sql`)**: Additive revision chained off `002_secure_account_lifecycle` (single linear head `003_workplace_grants`; separate from `deployment/rehearsal/alembic` head `004_privacy_restore`). Creates `workplace_verified_recipients`, `invitations`, and `workplace_command_receipts` with forced PostgreSQL 16 RLS, composite clinic/branch foreign keys, live `roles`/`permissions`/`role_permissions` checks, clinic-serialized `SECURITY DEFINER` command entry points (`workplace_execute`, `workplace_record_denial`), final-owner protection, idempotent command receipts (including `accept` retry reconciliation), independent fresh-MFA elevated approval, and verified staff-cookie support in `directory_identity()`.
- **Backend service & routes (`clinic_platform/workplace_grants/`, `clinic_platform/identity/principal.py`, `clinic_platform/tenancy/`, `main.py`)**:
  - `service.py` & `routes.py`: 8 `/api/v1/clinics/{clinic_id}/invitations*`, `/members*`, and `/invitations/{preview,accept,decline}` endpoints plus `check_access` second-replica handoff checkpoints, gated strictly behind default-off `WORKPLACE_GRANTS_ENABLED`, reusing Feature 003 staff cookie sessions, CSRF/Origin enforcement, `Idempotency-Key`, `If-Match`, bilingual `ar-EG`/`en-EG` error envelopes, `Cache-Control: no-store`, independent-transaction fail-closed auditing, and access-log redaction.
  - `principal.py` & `tenancy/`: Extends `/api/v1/me/workplaces` and branch roster reads to accept verified MFA staff cookies alongside named legacy bearer tokens when enabled while rejecting mixed credentials (`401`) and preserving unchanged flag-off behavior.
- **Bilingual frontend (`frontend/src/features/workplace-grants/`, `frontend/src/App.tsx`, `frontend/vite.config.ts`)**:
  - `Team.tsx`, `TeamPanel.tsx`, `InvitationReview.tsx`, `SignIn.tsx`, `api.ts`, `controls.tsx`, `messages.ts`, `workplace.css`: Built on Feature 005 primitives (`Brand`, `Button`, `Field`, `Select`, `Password`, `Feedback`, `Dialog`, `LocaleProvider`), lazy-loaded strictly behind `VITE_WORKPLACE_GRANTS_ENABLED=1` (excluded from default production bundle). Enforces manager receptionist-only role ceiling in C05, destination preview before acceptance in I06, Cairo-time expiry formatting, keyboard/focus restoration, stale-revision reset, and full clearing of withdrawn workplace state on return/refresh.
- **Automated tests & docs**:
  - Backend: `tests/manage_workplace_grants/` (8 suites + `conftest.py` + [README.md](../../tests/manage_workplace_grants/README.md)) and updated `tests/secure_account_lifecycle/test_migrations.py`.
  - Frontend: Disjoint Playwright config `frontend/playwright.workplace.config.ts` and `frontend/workplace-tests/workplace-grants.spec.ts` (kept separate from Feature 005's `frontend/shell-tests/`).
  - Evidence & review: [evidence.md](evidence.md) and [review.md](review.md).

## Verified local results

| Suite | Result | Duration |
| --- | --- | ---: |
| `tests/manage_workplace_grants` (excluding compat, `caredesk-003-pg`, PG 16) | **16 passed, 0 failed, 0 skipped** (incl. 20/20 acceptance races + ambiguous retry) | 18.78 s |
| `tests/manage_workplace_grants/test_identity_compatibility.py` (`caredesk-001-pg`, PG 16) | **3 passed, 0 failed, 0 skipped** | 5.34 s |
| `tests/secure_account_lifecycle` (Feature 003 regression, `caredesk-003-pg`) | **17 passed, 0 failed, 0 skipped** | 21.36 s |
| `tests/migrate_legacy_stores` (Feature 002 regression, `caredesk-002-pg`) | **29 passed, 0 failed, 0 skipped** | 23.22 s |
| `tests/tenancy` (Feature 001 regression at head `003_workplace_grants`, `caredesk-001-pg`) | **38 passed, 0 failed, 0 skipped** | 84.46 s |
| Non-PG backend baseline (`tests/` excluding PG suites) | **202 passed, 0 failed, 0 skipped** | 34.51 s |
| Frontend `npm run typecheck` + default-off & enabled `npm run build` | **Passed** (default-off excludes `Team-*`) | 1.75 s / 1.69 s |
| Frontend Feature 004 Playwright (`playwright.workplace.config.ts`) | **5 passed, 0 failed, 0 skipped** (0 WCAG 2.2 AA violations) | 6.4 s |
| Frontend Feature 005 shell regression (`playwright.shell.config.ts`) | **49 passed, 0 failed, 0 skipped** | 20.2 s |

### Local synthetic screenshot evidence (ignored under `frontend/test-results/`)

- `frontend/test-results/workplace-grants/workplace-grants-exact-rec-8e306-out-replay-and-accepts-once/review-ar-EG-360.png`
- `frontend/test-results/workplace-grants/workplace-grants-branch-ma-bffcf-hoose-raised-roles-in-ar-EG/team-ar-EG.png`
- `frontend/test-results/workplace-grants/workplace-grants-branch-ma-4f251-hoose-raised-roles-in-en-EG/team-en-EG.png`
- `frontend/test-results/workplace-grants/workplace-grants-owner-rev-cfdf3-nd-approves-when-authorised/owner-approval-en-EG.png`

## Local reproduction & rollback

See [tests/manage_workplace_grants/README.md](../../tests/manage_workplace_grants/README.md) for the exact Docker PostgreSQL 16 test commands. For frontend verification from `.worktrees/004/frontend`:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = (Resolve-Path "../../ci-postgresql-integration/.pytest-tmp-ci-tools/browsers").Path
npm run typecheck
npm run build
# Optional: set CAREDESK_WORKPLACE_MANUAL_SERVER=1 + CAREDESK_WORKPLACE_PORT=5178 with an explicit Vite server on Windows
node node_modules/@playwright/test/cli.js test --config=playwright.workplace.config.ts --reporter=line
```

**Rollback procedure**: Set `WORKPLACE_GRANTS_ENABLED=false` (and omit `VITE_WORKPLACE_GRANTS_ENABLED`) to immediately disable Feature 004 routes and UI while preserving committed membership, grant and audit records. `alembic downgrade 002_secure_account_lifecycle` is intentionally guarded to succeed only on empty/synthetic 004 state; any committed grant or audit history requires reconciliation before rollback.

## Outstanding gates before merge or release

1. **T024 / SC-003 (OPEN)**: Complete the two-reviewer independent bilingual walkthrough in [review.md](review.md) and record actual signed results.
2. **Programme approvals**: Risk Register decisions **D02** and **D04**, real identity-verification/mail-delivery provisioning, and downstream A04/stream/export integrations remain separately governed.
3. Keep `feature/004-manage-workplace-grants` local and unmerged until independent review and integration approval.
