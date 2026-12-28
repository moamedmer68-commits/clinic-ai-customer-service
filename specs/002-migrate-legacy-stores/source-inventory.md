# Synthetic source inventory and recovery baseline

The project owner authorized local synthetic data preparation, approved Workplace v1 as the 002 development baseline and accepted local recovery responsibility. This inventory identifies the exact local dataset produced for that exercise. Machine checksums record the contents of the snapshots. Per-run verification of the rehearsal manifest remains part of the protected application contract. Independent acceptance and any production use have their own approvals.

## Source authority and scope

All identifiers, names, addresses, authority evidence and row values come from [fixture revision 1](../../tests/migrate_legacy_stores/fixtures/rehearsal_cases.json). The fixture uses `Africa/Cairo` and reference instant `2026-04-20T09:00:00Z`. The appointment inventory contains April 19–28, 2026 inclusive, plus one deliberately invalid wall date that has no appointment authority. Review it as a rejected source row. Account and pending-intent rows represent the bounded snapshot at the reference instant.

| Installation and workplace suffix | Domain | Canonical source for this run | Key |
| --- | --- | --- | --- |
| `fixture-a`, clinic and branch `000001` | Appointments | `csv-a`, `appointment_schedule`, CSV | Original line number including the header at line 1 |
| `fixture-b`, clinic and branch `000002` | Appointments | `sqlite-b`, `appointment_slots`, SQLite | Exact doctor string and naive `starts_at` |
| `fixture-b`, clinic and branch `000002` | Accounts | `sqlite-b`, projected `patient_accounts`, SQLite | Account `id` and separate assigned `patient_id` |
| `fixture-b`, clinic and branch `000002` | Pending intents | `sqlite-b`, projected `pending_appointment_actions`, SQLite | `action_id` for the single expired record excluded from replay |

PostgreSQL is the alternate legacy backend for `fixture-b` and represents the same domain and period as its SQLite snapshot. Select one of the two per run. The reference restore exercised this PostgreSQL projection separately. The two installations use distinct clinic and branch UUIDs and share the fixture's `group-ab` scheduling group. The local project owner is accountable for the synthetic data and recovery. Record the operator names, checksums and keys for each run in its evidence.

## Legacy shapes and write boundaries

- `deployment/import_appointment_schedule.py` locks the CSV while reading, normalizes it with the existing toolkit and writes only on explicit `--apply` to a configured SQL store. The schedule importer and SQL constraints accept assigned identifiers from 1,000,000 through 99,999,999. The reference accounts use eight digits to match issuance in `patient_accounts.py`. The rehearsal preserves all CSV rows and original strings with a read-only reader, including the planned exception and alias. The legacy importer is unsuitable as the source accounting oracle because its known-doctor filter and datetime parser reject invented or deliberately invalid rows.
- `toolkit/appointment_store.py` writes using SQLAlchemy transactions. `appointment_slots` uses `(doctor_name, starts_at)` as its primary key, with required specialty and nullable numeric patient ownership. Preserve the four source fields and the primary key. SQLite reader connections are `mode=ro`; the alternate PostgreSQL snapshot uses a timestamp without time zone and explicit fixture-zone evidence.
- `patient_accounts.py` writes account lifecycle and authorization records. The fixture projects identity, account state and assigned identifier only. The original table also contains credential fields and account timestamps. No password, salt, hash, session, reset or credentials were exported or reactivated. `support/pending_actions.py` writes pending intent records, including payload and outcome. The reference stages only a synthetic action ID, status and expiration.

## Actual reference and restore evidence

Two separately materialized references were compared against the fixture, opened read-only and checked for SQLite integrity and foreign key consistency. A used bound values in a new SQLite database and `csv.DictWriter`. B ingested JSON with SQLite JSON1 in a separate memory database, captured it with the SQLite backup API and used `csv.writer`. Both matched **5 CSV rows, 3 SQL slots, 3 account rows and 1 expired intent**, with canonical SHA-256 `774f518449f2245665142dc43013520fa49104b1e811dba61df3716c39466724`. The SQLite file digests reflect the two materialization methods. The CSV files both hashed to `849d99b657b462ad1af39f54206f2c75f71d915eb187994c6f22a5956da84dac`. Per-file results are in the ignored `dev/test-artifacts/pytest/002-reference-verified/references.json`.

The Docker cluster used PostgreSQL 16, marked `caredesk.rehearsal=synthetic-002`. Its only Docker network was internal `caredesk-002-tests`, with zero published ports and no default route. In that cluster, `caredesk_002_legacy` was populated with the alternate source projection and dumped with `pg_dump -Fc`. A transactional, stop-on-error `pg_restore` to a distinct `caredesk_002_restore` database reproduced all seven ordered SQL rows exactly. Both reference databases ended with zero PUBLIC ACL entries. The custom dump SHA-256 was `fefa805b411c13bf3c877d65362d4c03285613622c54d37598c1ad10fe817f9c` and resides inside the disposable container only.

The application test target is a separate `caredesk_002_test` database. Its fixture creates a unique migration schema and independently generated migration, import, result and audit principals. It denies superuser, grant administration, database creation, role inheritance, replication and RLS bypass to these principals. The harness smoke test passed on PostgreSQL 16 and confirmed that only the migration principal can create objects in the test schema. The managed harness can bootstrap the trusted `btree_gist` extension. Expanded-schema constraints, migration outcomes, interrupted replay and erased-record recovery need the corresponding integration evidence from T009 onward, especially T039.

## Reproduce locally

Use a fresh ignored directory for each preparation and run from the 002 worktree root.

```powershell
& ../../.venv/Scripts/python.exe tests/migrate_legacy_stores/fixtures/reference_snapshots.py dev/test-artifacts/pytest/002-reference-new
```

The command writes the two raw references, an SQL export of the alternate projected schema and `references.json`. For the PostgreSQL check, allocate a dedicated `postgres:16` container called `caredesk-002-pg` on a new internal-only Docker network `caredesk-002-tests`. Set `POSTGRES_USER=caredesk_002_harness` and `POSTGRES_DB=caredesk_002_test`. Generate a fresh 32-character hexadecimal password into the ignored `.pytest-tmp-002-db/password` file and pass it as the bootstrap credential. Add the server flag `-c caredesk.rehearsal=synthetic-002`, confirm the marker and version through a query and verify the network is internal with no published ports. Use a separate new legacy source database for `reference-postgres.sql`. Revoke PUBLIC privileges there and in a separate empty restore database. Dump the former with `pg_dump -Fc`, restore into the latter with `pg_restore --exit-on-error --single-transaction`, and compare the scoped rows in primary key order. Keep all local artifacts outside Git.
