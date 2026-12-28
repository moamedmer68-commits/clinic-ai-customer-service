# Feature 003 session handoff

**2026-12-28** · Branch `feature/003-secure-account-lifecycle` · Isolated worktree `.worktrees/003` · Synthetic local implementation and automated verification complete.

## Implementation status

- Completed and checked **33 of 34 tasks (97.1%)** in [tasks.md](tasks.md): T001–T032 and T034.
- **1 task remains explicitly OPEN** for human sign-off:
  - **T033 (`SC-003`)**: Two-reviewer independent walkthrough protocol is prepared in [review.md](review.md); actual human reviewer execution and sign-off remain pending.

## Architecture and key files

- **Migration (`migrations/versions/002_secure_account_lifecycle.py` & `.sql`)**: Additive revision chained off `001_workplace_directory` (single linear Alembic head `002_secure_account_lifecycle`). Expands `users`, `sessions`, and `audit_logs`, and creates `patients`, `auth_challenges`, `auth_factors`, `identity_login_throttles` (isolated from legacy `security_controls.login_throttles`), and `consents`. Enforces forced RLS on all 13 scoped/identity tables with `account_session_identity()` and atomic `SECURITY DEFINER` operations for the non-owner `runtime_<hex32>` role.
- **Identity service (`clinic_platform/identity/`)**:
  - `models.py` — SQLAlchemy metadata mappings for all 51 fields in [data-model.md](data-model.md).
  - `crypto.py` — PBKDF2-SHA256 hashing + legacy PBKDF2 rehash compatibility, normalized email and E.164 phone validation, TOTP, recovery codes and log redaction.
  - `throttles.py` & `audit.py` — Shared PostgreSQL abuse throttling (`429` + `Retry-After`) and independent-transaction fail-closed (`503`) audit logging.
  - `sessions.py` — Audience-scoped revocable sessions (30m/12h patient, 15m/8h privileged), rotation, CSRF + `Origin` validation, masked device listing and indistinguishable-`404` self-only removal.
  - `accounts.py` — Immediate patient self-registration with shared family phone isolation, `GET`/`PATCH /api/v1/me` (`If-Match` `412`, zero role grant), and preserved legacy `pending_review` state.
  - `recovery.py` — Neutral `202` recovery requests (fail-closed `503` when delivery is unconfigured), atomic `FOR UPDATE` single-use reset confirmation bumping `auth_version` and revoking all devices, and password change.
  - `mfa.py` — Optional patient MFA enrolment/confirmation/removal (wiping secrets), mandatory privileged step-up (`403 mfa_required` for password-only, `403 forbidden` for patient sessions), session rotation, stale-MFA expiry and single-use recovery codes.
  - `routes.py` & `main.py` — 14 versioned `/api/v1/auth/*` and `/api/v1/me*` endpoints strictly gated behind default-off `ACCOUNT_LIFECYCLE_ENABLED`, bilingual `ar-EG`/`en-EG` error envelopes, `Cache-Control: no-store`, mixed-credential rejection and access-log redaction.
- **Contracts & evidence**: [account-lifecycle.openapi.yml](contracts/account-lifecycle.openapi.yml), [entry.md](entry.md), [evidence.md](evidence.md), [review.md](review.md), and [tests/secure_account_lifecycle/README.md](../../tests/secure_account_lifecycle/README.md).

## Verified local results

- `tests/secure_account_lifecycle` (`caredesk-003-pg`, PostgreSQL 16): **17 passed, 0 failed, 0 skipped** (19.33 s), including all **20/20** paired concurrent recovery trials (`SC-002`) and second-replica immediate revocation checks.
- `tests/tenancy` (`caredesk-001-pg`, PostgreSQL 16, upgraded to `002_secure_account_lifecycle` head): **38 passed, 0 failed, 0 skipped** (73.47 s).
- `tests/test_transactional_appointments.py` + `tests/test_shared_stores_postgres.py`: **8 passed, 0 failed, 0 skipped** (2.18 s).
- Full non-PG backend baseline (`tests/` excluding `tenancy` and `secure_account_lifecycle`): **202 passed, 0 failed, 0 skipped** (30.22 s).

## Local reproduction

Run from `.worktrees/003`:

```powershell
# Spec Kit discovery
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/003-secure-account-lifecycle'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
& ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks

# Feature 003 suite against isolated caredesk-003-pg
docker run --rm --network caredesk-003-tests `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner pytest -v -o cache_dir=/tmp/pytest_cache tests/secure_account_lifecycle
```

Keep this branch local and unmerged until independent human review ([review.md](review.md)), programme D02/D04 approval, and Feature 004 (`004-manage-workplace-grants`) coordination are completed.
