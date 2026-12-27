"""Disposable PostgreSQL 16 fixtures for the private directory."""

import os
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from sqlalchemy import Engine, URL, create_engine
from sqlalchemy.pool import NullPool


DATABASE = "caredesk_001_test"
ADMIN = "caredesk_001_harness"
HOST = "caredesk-001-pg"
PORT = 5432
PASSWORD_FILE = Path(__file__).resolve().parents[2] / ".pytest-tmp-001-db" / "password"


@dataclass(frozen=True)
class PostgresFixture:
    schema: str
    migration: Engine
    runtime: Engine
    writer: Engine
    migration_role: str
    runtime_role: str


@pytest.fixture
def directory_postgres(monkeypatch):
    """Give each test an empty, separately owned schema and a one-slot runtime pool."""
    for key in tuple(os.environ):
        if key.startswith("PG") or key.endswith("_DATABASE_URL") or key in {
            "DATABASE_URL", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
        }:
            monkeypatch.delenv(key)
    if not PASSWORD_FILE.is_file():
        pytest.fail("Start the disposable Feature 001 PostgreSQL service in tests/tenancy/README.md")
    password = PASSWORD_FILE.read_text(encoding="utf-8").strip()
    if len(password) != 32 or any(char not in "0123456789abcdef" for char in password):
        pytest.fail("Missing generated disposable PostgreSQL password")

    suffix = uuid4().hex
    schema = f"workplace_{suffix}"
    migration_role = f"migrate_{suffix}"
    runtime_role = f"runtime_{suffix}"
    migration_password = uuid4().hex
    runtime_password = uuid4().hex
    engines = []

    def make_engine(role, secret, **pool_options):
        url = URL.create("postgresql+psycopg", role, secret, HOST, PORT, DATABASE)
        engine = create_engine(url, hide_parameters=True, connect_args={
            "connect_timeout": 3, "sslmode": "disable",
            "options": f"-c search_path={schema},pg_catalog",
        }, **pool_options)
        engines.append(engine)
        return engine

    with psycopg.connect(
        host=HOST, port=PORT, dbname=DATABASE, user=ADMIN, password=password,
        connect_timeout=3, sslmode="disable", application_name="caredesk-001-tests",
    ) as admin:
        server_version, database, role = admin.execute(
            "SELECT current_setting('server_version_num')::int, current_database(), current_user"
        ).fetchone()
        if not 160000 <= server_version < 170000 or (database, role) != (DATABASE, ADMIN):
            pytest.fail("Feature 001 requires the disposable PostgreSQL 16 target")
        admin.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        admin.commit()
        with admin.transaction():
            for username, secret in [
                (migration_role, migration_password), (runtime_role, runtime_password),
            ]:
                admin.execute(sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD {}"
                ).format(sql.Identifier(username), sql.Literal(secret)))
            admin.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(
                sql.Identifier(schema), sql.Identifier(migration_role),
            ))
        admin.commit()
        try:
            yield PostgresFixture(
                schema=schema,
                migration=make_engine(migration_role, migration_password, poolclass=NullPool),
                runtime=make_engine(runtime_role, runtime_password, pool_size=1, max_overflow=0),
                writer=make_engine(migration_role, migration_password, poolclass=NullPool),
                migration_role=migration_role,
                runtime_role=runtime_role,
            )
        finally:
            for engine in engines:
                engine.dispose()
            with admin.transaction():
                admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
                admin.execute(sql.SQL("DROP ROLE {}, {}").format(
                    sql.Identifier(runtime_role), sql.Identifier(migration_role),
                ))


def migrate(postgres, command_name, revision):
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    with postgres.migration.begin() as connection:
        config.attributes.update(
            connection=connection, schema=postgres.schema, runtime_role=postgres.runtime_role,
        )
        getattr(command, command_name)(config, revision)


@pytest.fixture
def directory(directory_postgres, monkeypatch):
    from tests.tenancy.fixtures.directory import seed_directory

    migrate(directory_postgres, "upgrade", "head")
    return seed_directory(directory_postgres, monkeypatch)


@pytest.fixture
def directory_client(directory, monkeypatch):
    from fastapi.testclient import TestClient

    from main import create_app

    target = directory.postgres
    legacy_url = target.migration.url.update_query_dict({"options": f"-c search_path={target.schema},pg_catalog"})
    monkeypatch.setenv("PATIENT_DATABASE_URL", legacy_url.render_as_string(hide_password=False))
    monkeypatch.setenv("WORKPLACE_DATABASE_URL", target.runtime.url.render_as_string(hide_password=False))
    monkeypatch.setenv("WORKPLACE_DATABASE_SCHEMA", target.schema)
    monkeypatch.setenv("WORKPLACE_CURSOR_KEY", uuid4().hex)
    monkeypatch.setenv("WORKPLACE_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("STAFF_AUTH_MODE", "named")
    monkeypatch.setenv("API_ACCESS_TOKEN", "synthetic_execute_key")
    with TestClient(create_app()) as client:
        assert client.app.state.workplace_directory is not None
        yield client
