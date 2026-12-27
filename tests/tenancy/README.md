# Feature 001 tests

Use Python 3.12 and install `requirements-test.txt`. The existing runtime pins
SQLAlchemy 2.0.38 and psycopg 3.2.5. Alembic 1.14.1 is a test and migration tool
and remains outside the runtime manifest.

Run tenancy migrations and tests only on a disposable PostgreSQL 16 instance
containing synthetic data. Use separate migration and restricted runtime roles,
and keep the test service isolated from external systems.
