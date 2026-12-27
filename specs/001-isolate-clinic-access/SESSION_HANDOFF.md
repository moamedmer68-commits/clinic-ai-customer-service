# Feature 001 session handoff

**2026-12-27** · Branch `feature/001-isolate-clinic-access` · Implementation awaiting T001.

## Completed work

- Verified the feature started at `a56a9c0` with 36 tasks. Ratified the constitution as
  0.2.0 with D01 and D02 approved for this development slice.
- On `planning/complete-feature-specifications`, `ca699d8` records ratification.
  Its cherry-pick on the feature branch is `5ec3549`. Local `main` is `a231288`.
- The ratification changed `.specify/memory/constitution.md`,
  `docs/master/OWNER_RATIFICATION_0.2.0.md`, `docs/master/RISK_REGISTER.md` and
  `specs/PLANNING_VALIDATION.md`. The follow-up documentation adds this handoff and
  [the entry record](entry.md). The user's untracked `scripts/setup_wizard.sh` was preserved.

## Task and test status

- Completed tasks: none (0/36). Remaining: T001–T036. See [the dependency order](tasks.md).
- Spec Kit prerequisites passed after setting `SPECIFY_FEATURE_DIRECTORY` to the absolute
  Feature 001 directory for the process. Automatic discovery selected Feature 005.
  Requirements checklist: 16 checked, 0 unchecked. No extension hooks are configured.
- Python 3.12.13 is installed. `requirements-runtime.txt` pins SQLAlchemy 2.0.38 and
  psycopg 3.2.5. The reviewed Alembic test pin is pending T002.
- Existing staff and patient tests: **14 passed, 0 failed, 0 skipped** on the rerun with a
  fresh workspace-local pytest temp directory. The first attempt had 1 pass and 13 setup
  errors because Windows denied access to the default pytest temp directory.
- Feature tenancy, PostgreSQL isolation, permission revocation, migration and rollback
  tests were not run. The entry gate is pending sign-off, no feature test suite exists
  yet, and the local Docker engine did not respond to `docker info`.

To reproduce the existing regression check from the repository root in PowerShell:

```powershell
$testScratch = Join-Path (Get-Location) ('.pytest-tmp-001-baseline-' + [guid]::NewGuid().ToString('N'))
.venv/Scripts/python.exe -m pytest -q --tb=short -p no:cacheprovider --basetemp $testScratch tests/test_staff_auth.py tests/test_patient_accounts.py
```

## Design and database

The [plan](plan.md), [projection](data-model.md) and [contract](contracts/workplaces.md)
specify additive PostgreSQL 16 schema, forced row policies under a restricted runtime
role, a reviewed named credential bridge, per-page live authorisation and durable
audit before disclosure. The worktree has no Feature 001 application or schema changes.
There is no migration to apply. Once implemented, follow the [disposable rehearsal](quickstart.md)
for migration, router disablement and runtime privilege withdrawal.

## Resume

Confirm the independent reviewer, synthetic withdrawal fixture owner and rollback owner,
then record their assignments and T001 sign-off in [the entry record](entry.md). Verify a
disposable PostgreSQL 16 service is available for T004. Follow the task order through
T035, including two independent bilingual representatives for T027 and measured evidence
for SC-001–004.

Once Feature 001 passes and the owner approves further work, Feature 002 can use the
projection for synthetic migration rehearsal. Feature 003 owns account and session
lifecycle, and 004 owns grant changes. Neither is required for the synthetic Feature 001
validation. The [feature index](../../FEATURE_INDEX.md) records the dependencies.
