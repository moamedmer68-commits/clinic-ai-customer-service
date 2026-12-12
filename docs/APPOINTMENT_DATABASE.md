# Phase 7 — Transactional appointment storage

The appointment tools now support a SQLAlchemy store compatible with PostgreSQL.
Set APPOINTMENT_DATABASE_URL explicitly to select it. An empty value preserves
the legacy CSV mode; a configured but inaccessible SQL store fails closed rather
than falling back to CSV. The isolated demo forces CSV mode.

The appointment_slots table has a composite primary key (doctor_name, starts_at).
A null patient_id means available. Conditional SQL updates prevent two bookings
of one slot; cancellation checks the owner. Rescheduling uses one transaction:
if the new slot cannot be reserved, the old booking is restored by rollback.
The first schema preserves the existing clinic-local wall-clock time semantics.
A production clinic timezone and DST rules must be approved before live cutover.

## Migration procedure (operator-controlled, not automatic)

1. Validate an authorized CSV without connecting to the destination:
   python deployment/import_appointment_schedule.py --csv PATH_TO_APPROVED_CSV
2. In an isolated staging database, configure APPOINTMENT_DATABASE_URL as a
   postgresql+psycopg URL. Keep credentials in the local environment, not Git.
3. Stop all booking writers, back up the source and destination, verify no other
   importer is active, then run the same command with --apply. The importer
   initializes the table and refuses a nonempty destination. Do not run two
   imports simultaneously.
4. Verify imported row count, owners, availability and concurrent bookings.
   Enable the same database URL for every API instance only after validation.
5. Rollback before new SQL bookings is possible by restoring CSV mode. After new
   bookings, reconcile/export SQL changes before switching; never silently
   return to a stale CSV. Production rollback/restore rehearsal is outstanding.

In Compose, pass APPOINTMENT_DATABASE_URL to the API service and use the
included import script against the authorized mounted schedule, with writers
stopped. Do not import the synthetic fixture into a production database.

Verification on 2026-12-12: isolated file-backed SQLite tests exercised all
appointment tools, concurrent booking, rollback, wrong-owner cancellation,
nonempty destination protection and failure without fallback. Validated the
2,960-row synthetic CSV. Docker Desktop's Linux engine was unavailable, so
actual PostgreSQL execution and deployment remain unverified.
