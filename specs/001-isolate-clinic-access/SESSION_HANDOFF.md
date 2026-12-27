# Feature 001 session handoff

**2026-12-27** · Branch `feature/001-isolate-clinic-access` · Owner-authorised synthetic local build.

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

- Completed tasks: T002–T015 and T036 (15/36). Remaining: T001 and T016–T035.
  The local owner sign-off is recorded. Independent human review remains pending.
- Spec Kit prerequisites passed after setting `SPECIFY_FEATURE_DIRECTORY` to the absolute
  Feature 001 directory for the process. Automatic discovery selected Feature 005.
  Requirements checklist: 16 checked, 0 unchecked. No extension hooks are configured.
- Python 3.12.13 is installed. `requirements-runtime.txt` pins SQLAlchemy 2.0.38 and
  psycopg 3.2.5. The test manifest pins Alembic 1.14.1. All three versions imported
  in the local environment. The frozen HTTP fixtures parsed as JSON.
- Existing staff and patient tests: **14 passed, 0 failed, 0 skipped** on the rerun with a
  fresh workspace-local pytest temp directory. The first attempt had 1 pass and 13 setup
  errors because Windows denied access to the default pytest temp directory.
- Docker context `desktop-linux` works with Docker access. The dedicated PostgreSQL 16
  container reports ready on the internal network. The Windows host timed out connecting
  through the published port. Running the tests on that same internal network succeeded.
  `test_harness.py`: 1 passed in 0.11s, with a restricted role, separate writer and
  transaction-local state cleared on reuse. See [test setup](../../tests/tenancy/README.md).
- PostgreSQL foundation suite: **18 passed, 0 failed, 0 skipped** in 10.33 seconds.
  The first wired run found two failures in audit insert permissions and a duplicate-link
  test expression. Both were corrected before the passing run. The suite covers empty
  migration and seeded recovery, linked sessions, cross-branch isolation, live window
  revision, pool rollback and append-only evidence.

To reproduce the existing regression check from the repository root in PowerShell:

```powershell
$testScratch = Join-Path (Get-Location) ('.pytest-tmp-001-baseline-' + [guid]::NewGuid().ToString('N'))
.venv/Scripts/python.exe -m pytest -q --tb=short -p no:cacheprovider --basetemp $testScratch tests/test_staff_auth.py tests/test_patient_accounts.py
```

## Design and database

The [plan](plan.md), [projection](data-model.md) and [contract](contracts/workplaces.md)
specify additive PostgreSQL 16 schema, forced row policies under a restricted runtime
role, a reviewed named credential bridge, per-page live authorisation and durable
audit before disclosure. The initial isolated revision is `001_workplace_directory`
under `migrations/versions/`. The programmatic Alembic helper in
`tests/tenancy/conftest.py` applies it only to the dedicated PostgreSQL database and
fixture schema. A verified test downgrades to base, re-applies the revision, and checks
that the synthetic legacy staff tables are preserved. HTTP registration and the
router disable and privilege-withdrawal rehearsal remain pending.

## Resume

The project owner accepted synthetic fixture and rollback accountability in [the entry record](entry.md).
Keep the independent reviewer assignment pending. Follow the task order through
T035, including two independent bilingual representatives for T027 and measured evidence
for SC-001–004.

Once Feature 001 passes and the owner approves further work, Feature 002 can use the
projection for synthetic migration rehearsal. Feature 003 owns account and session
lifecycle, and 004 owns grant changes. Neither is required for the synthetic Feature 001
validation. The [feature index](../../FEATURE_INDEX.md) records the dependencies.
