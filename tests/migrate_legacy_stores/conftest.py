"""Restricted roles for the disposable Feature 002 PostgreSQL rehearsal."""

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import re
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest
from sqlalchemy import Engine, URL, create_engine
from sqlalchemy.pool import NullPool


HOST = "caredesk-002-pg"
DATABASE = "caredesk_002_test"
ADMIN = "caredesk_002_harness"
PASSWORD_FILE = Path(__file__).resolve().parents[2] / ".pytest-tmp-002-db" / "password"


@dataclass(frozen=True)
class RehearsalPostgres:
    schema: str
    migration: Engine
    importer: Engine
    result: Engine
    audit: Engine
    migration_role: str
    import_role: str
    result_role: str
    audit_role: str


@pytest.fixture
def rehearsal_postgres(monkeypatch):
    """Allocate a unique schema and four roles on the fixed private test target."""
    for key in tuple(os.environ):
        if key.startswith("PG") or key.endswith(("DATABASE_URL", "API_KEY")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    with rehearsal_allocations_context() as target:
        yield target


@pytest.fixture
def rehearsal_allocations(rehearsal_postgres):
    return rehearsal_allocations_context


@contextmanager
def rehearsal_allocations_context():
    if not PASSWORD_FILE.is_file():
        pytest.fail("Start the isolated Feature 002 database described in source-inventory.md")
    password = PASSWORD_FILE.read_text(encoding="utf-8").strip()
    if re.fullmatch(r"[0-9a-f]{32}", password) is None:
        pytest.fail("Invalid disposable Feature 002 bootstrap credential")

    suffix = uuid4().hex
    schema = f"rehearsal_{suffix}"
    roles = {purpose: f"{purpose}_{suffix}" for purpose in ("migrate", "import", "result", "audit")}
    passwords = {role: uuid4().hex for role in roles.values()}
    engines = []

    def make_engine(purpose, **pool_options):
        role = roles[purpose]
        url = URL.create("postgresql+psycopg", role, passwords[role], HOST, 5432, DATABASE)
        engine = create_engine(
            url,
            hide_parameters=True,
            connect_args={
                "connect_timeout": 3,
                "sslmode": "disable",
                "options": f"-c search_path={schema},pg_catalog,public",
            },
            **pool_options,
        )
        engines.append(engine)
        return engine

    with psycopg.connect(
        host=HOST, port=5432, dbname=DATABASE, user=ADMIN, password=password,
        connect_timeout=3, sslmode="disable", application_name="caredesk-002-tests",
    ) as admin:
        version, database, role, marker = admin.execute(
            "SELECT current_setting('server_version_num')::int, current_database(), "
            "current_user, current_setting('caredesk.rehearsal', true)"
        ).fetchone()
        if not 160000 <= version < 170000 or (database, role, marker) != (DATABASE, ADMIN, "synthetic-002"):
            pytest.fail("Refusing a database outside the marked Feature 002 PostgreSQL 16 test target")
        admin.commit()
        with admin.transaction():
            admin.execute("SELECT pg_advisory_xact_lock(2002)")
            admin.execute("CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public")
            admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(DATABASE)))
            admin.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            for username, secret in passwords.items():
                principal = sql.Identifier(username)
                admin.execute(sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD {}"
                ).format(principal, sql.Literal(secret)))
                admin.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(DATABASE), principal,
                ))
                admin.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(principal))
            admin.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(
                sql.Identifier(schema), sql.Identifier(roles["migrate"]),
            ))
        try:
            yield RehearsalPostgres(
                schema=schema,
                migration=make_engine("migrate", poolclass=NullPool),
                importer=make_engine("import", poolclass=NullPool),
                result=make_engine("result", pool_size=1, max_overflow=0),
                audit=make_engine("audit", poolclass=NullPool),
                migration_role=roles["migrate"],
                import_role=roles["import"],
                result_role=roles["result"],
                audit_role=roles["audit"],
            )
        finally:
            for engine in engines:
                engine.dispose()
            with admin.transaction():
                admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
                principals = sql.SQL(", ").join(sql.Identifier(role) for role in roles.values())
                admin.execute(sql.SQL("DROP OWNED BY {}").format(principals))
                admin.execute(sql.SQL("DROP ROLE {}").format(principals))
