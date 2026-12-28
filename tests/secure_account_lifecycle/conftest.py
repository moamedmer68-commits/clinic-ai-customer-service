"""Disposable PostgreSQL 16 fixtures for Feature 003 (Secure account lifecycle)."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest
from sqlalchemy import Engine, URL, create_engine
from sqlalchemy.pool import NullPool


DATABASE = "caredesk_003_test"
ADMIN = "caredesk_003_harness"
HOST = "caredesk-003-pg"
PORT = 5432
PASSWORD_FILE = Path(__file__).resolve().parents[2] / ".pytest-tmp-003-db" / "password"
TRUSTED_ORIGIN = "https://app.caredesk.example"


@dataclass(frozen=True)
class IdentityPostgres:
    schema: str
    migration: Engine
    runtime: Engine
    replica: Engine
    writer: Engine
    migration_role: str
    runtime_role: str


@dataclass
class SyntheticDeliverySink:
    """Offline synthetic delivery recorder; can be toggled unavailable to test fail-closed 503."""

    enabled: bool = True
    deliveries: list[dict[str, str | int]] = field(default_factory=list)

    def send_reset(self, email: str, raw_token: str, expires_in_seconds: int) -> None:
        if not self.enabled:
            raise RuntimeError("delivery_provider_unavailable")
        self.deliveries.append({
            "kind": "reset",
            "email": email,
            "token": raw_token,
            "expires_in_seconds": expires_in_seconds,
        })

    def last_token(self, email: str) -> str | None:
        normalized = email.strip().lower()
        for entry in reversed(self.deliveries):
            if entry["email"] == normalized:
                return str(entry["token"])
        return None


@pytest.fixture
def identity_postgres(monkeypatch):
    """Allocate a unique isolated schema, non-owner runtime role, and separate replica pool."""
    for key in tuple(os.environ):
        if key.startswith("PG") or key.endswith("_DATABASE_URL") or key in {
            "DATABASE_URL", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
        }:
            monkeypatch.delenv(key)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    if not PASSWORD_FILE.is_file():
        pytest.fail("Start the disposable Feature 003 PostgreSQL service in tests/secure_account_lifecycle/README.md")
    password = PASSWORD_FILE.read_text(encoding="utf-8").strip()
    if len(password) != 32 or any(char not in "0123456789abcdef" for char in password):
        pytest.fail("Missing generated disposable Feature 003 PostgreSQL password")

    suffix = uuid4().hex
    schema = f"identity_{suffix}"
    migration_role = f"migrate_{suffix}"
    runtime_role = f"runtime_{suffix}"
    migration_password = uuid4().hex
    runtime_password = uuid4().hex
    engines: list[Engine] = []

    def make_engine(role: str, secret: str, **pool_options) -> Engine:
        url = URL.create("postgresql+psycopg", role, secret, HOST, PORT, DATABASE)
        engine = create_engine(
            url,
            hide_parameters=True,
            connect_args={
                "connect_timeout": 3,
                "sslmode": "disable",
                "options": f"-c search_path={schema},pg_catalog",
            },
            **pool_options,
        )
        engines.append(engine)
        return engine

    with psycopg.connect(
        host=HOST, port=PORT, dbname=DATABASE, user=ADMIN, password=password,
        connect_timeout=3, sslmode="disable", application_name="caredesk-003-tests",
    ) as admin:
        server_version, database, role, marker = admin.execute(
            "SELECT current_setting('server_version_num')::int, current_database(), "
            "current_user, current_setting('caredesk.env', true)"
        ).fetchone()
        if not 160000 <= server_version < 170000 or (database, role, marker) != (DATABASE, ADMIN, "synthetic-003"):
            pytest.fail("Feature 003 requires the marked disposable PostgreSQL 16 target")
        admin.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        admin.commit()
        with admin.transaction():
            for username, secret in (
                (migration_role, migration_password),
                (runtime_role, runtime_password),
            ):
                admin.execute(sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD {}"
                ).format(sql.Identifier(username), sql.Literal(secret)))
            admin.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(
                sql.Identifier(schema), sql.Identifier(migration_role),
            ))
        admin.commit()
        try:
            yield IdentityPostgres(
                schema=schema,
                migration=make_engine(migration_role, migration_password, poolclass=NullPool),
                runtime=make_engine(runtime_role, runtime_password, pool_size=4, max_overflow=4),
                replica=make_engine(runtime_role, runtime_password, pool_size=2, max_overflow=2),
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


def migrate(postgres: IdentityPostgres, command_name: str, revision: str) -> None:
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
def migrated_identity(identity_postgres: IdentityPostgres) -> IdentityPostgres:
    migrate(identity_postgres, "upgrade", "head")
    return identity_postgres


@pytest.fixture
def delivery_sink() -> SyntheticDeliverySink:
    return SyntheticDeliverySink(enabled=True)


@pytest.fixture
def identity_client(migrated_identity: IdentityPostgres, delivery_sink: SyntheticDeliverySink, monkeypatch):
    from fastapi.testclient import TestClient

    from main import create_app

    target = migrated_identity
    legacy_url = target.migration.url.update_query_dict({"options": f"-c search_path={target.schema},pg_catalog"})
    monkeypatch.setenv("PATIENT_DATABASE_URL", legacy_url.render_as_string(hide_password=False))
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("ACCOUNT_DATABASE_URL", target.runtime.url.render_as_string(hide_password=False))
    monkeypatch.setenv("ACCOUNT_DATABASE_SCHEMA", target.schema)
    monkeypatch.setenv("ACCOUNT_TRUSTED_ORIGINS", TRUSTED_ORIGIN)
    monkeypatch.setenv("ACCOUNT_COOKIE_SECURE", "true")
    monkeypatch.delenv("WORKPLACE_DIRECTORY_ENABLED", raising=False)

    app = create_app()
    with TestClient(app, base_url=TRUSTED_ORIGIN) as client:
        service = client.app.state.account_lifecycle
        assert service is not None
        service.set_reset_notifier(delivery_sink.send_reset)
        yield client
