# Feature 001 session handoff

**2026-12-27** · Branch `feature/001-isolate-clinic-access` · Synthetic local verification complete.

## Tasks and outstanding decisions

- Completed and checked **33 of 36** tasks: T002–T026, T028–T034 and T036.
- **T001** remains open for the independent reviewer assignment. The owner signed off
  on local development and accepted rollback, revocation and synthetic data accountability.
  See [the entry record](entry.md).
- **T027 / SC-004** await two independent bilingual clinic representatives. Use the
  [label review exercise](label-review.md) and attach actual results.
- **T035** has automated rehearsal evidence for SC-001–003. Complete it once SC-004
  is verified and record the final readiness decision.

## Implementation and files

- `clinic_platform/identity/` verifies the existing named legacy bearer against the
  reviewed one-to-one staff link, live projected session and current user revision.
- `clinic_platform/tenancy/` implements self-only workplace discovery and the
  explicit clinic/branch roster, SQL-scoped queries, bilingual projections, signed
  keyset pagination, permission revisions and live rechecks around audit and release.
- `clinic_platform/audit/writer.py` and the PostgreSQL schema enforce append-only
  evidence. Denials use a fresh transaction after a failed lookup. If evidence
  cannot be stored, both reads fail closed.
- `main.py` registers the two GET operations behind the default-off
  `WORKPLACE_DIRECTORY_ENABLED` flag. `Dockerfile` includes the new package. See
  [the typed OpenAPI additions](contracts/workplaces.openapi.yml).
- `requirements-test.txt` pins Alembic. `tests/tenancy/` contains the PostgreSQL
  harness, synthetic fixtures and acceptance suites. Run the [test setup](../../tests/tenancy/README.md).
- For the complete changed file inventory, run
  `git diff --name-status a56a9c0..HEAD`. The untracked `scripts/setup_wizard.sh`
  is the user's existing file.

## Database and local reproduction

Revision `001_workplace_directory` under `migrations/versions/` creates users,
staff links, sessions, clinics, branches, memberships, roles, permission windows,
assignments and evidence in a disposable schema. It uses composite tenant foreign
keys, forced PostgreSQL row policies, restricted grants, live uniqueness constraints
and versioned identity and membership changes. The application does not apply this
migration at startup. Use the [quickstart](quickstart.md) and the programmatic Alembic
test helper for upgrade, downgrade and re-upgrade on synthetic databases. Tests
verified that the disposable downgrade preserves legacy staff tables.

The Docker Desktop context is `desktop-linux`. The dedicated server
`caredesk-001-pg` and test runner share the internal network `caredesk-001-tests`.
The Windows host connection timed out. Running the suite inside the internal network
worked. The generated password is kept in an ignored workspace scratch directory.
The separate `caredesk_ci` database was used for existing PostgreSQL regression cases.

## Evidence

- PostgreSQL Feature 001 suite: **38 passed, 0 failed, 0 skipped** in 72.25 seconds.
- Existing application regressions: **202 passed, 0 failed, 0 skipped** in 34.36 seconds
  with dotenv loading disabled and database/provider settings scrubbed.
- Existing PostgreSQL regression variants: **4 passed**, 4 SQLite variants deselected
  in that run. Those SQLite variants ran in the 202-test baseline.
- SC-001: 100 alternating requests, zero unauthorized rows or counts. SC-002: all
  40 first requests denied across 20 independent withdrawals. SC-003: 100/100 authorised
  reads within 300 ms, p95 189.8 ms, with 103 allow/deny audit decisions reconciled.
- Flag-off absence, audit outage, restricted privilege withdrawal and both in-flight
  revocation boundaries verified. See [evidence.md](evidence.md) for detailed results.

## Git and next step

| Revision | Purpose |
| --- | --- |
| `ca699d8` | Constitution 0.2.0 ratification on `planning/complete-feature-specifications` |
| `5ec3549` | Ratification carried to Feature 001 |
| `cc469b1` | Initial entry and handoff |
| `c3a8d55` | Local owner sign-off, Alembic pin and HTTP fixtures |
| `7281a8d` | Disposable PostgreSQL 16 harness |
| `99f17f9` | Scoped schema, identity, evidence and initial migration |
| `450a225` | Workplace endpoints, revocation and automated acceptance |

Complete independent review and update T001, T027 and T035 before closing Feature
001. Feature 002 is the proposed next implementation after owner approval and uses
the directory projection for synthetic migration rehearsal. Feature 003 owns account
and session lifecycle. Feature 004 owns grant effects and must preserve the live
revision and audit contracts. Those features remain outside this work.
