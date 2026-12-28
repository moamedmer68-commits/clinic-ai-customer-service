"""Database boundary for the offline synthetic rehearsal."""

import re
from pathlib import Path
from uuid import UUID

from sqlalchemy import Connection, Engine, text


HOST = "caredesk-002-pg"
DATABASE = "caredesk_002_test"
SCHEMA_PATTERN = re.compile(r"rehearsal_([0-9a-f]{32})")
ROLE_KINDS = ("migrate", "import", "result", "audit")


def target_role(schema: str, kind: str) -> str:
    match = SCHEMA_PATTERN.fullmatch(schema)
    if match is None or kind not in ROLE_KINDS:
        raise ValueError("isolated_target_required")
    return f"{kind}_{match[1]}"


def check_url(engine: Engine, schema: str, kind: str) -> None:
    url = engine.url
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != HOST
        or url.port not in (None, 5432)
        or url.database != DATABASE
        or url.username != target_role(schema, kind)
        or url.query
    ):
        raise ValueError("isolated_target_required")


def check_connection(connection: Connection, schema: str, kind: str) -> None:
    check_url(connection.engine, schema, kind)
    version, database, user, schema_in_use, marker, restricted = connection.execute(text("""
        SELECT current_setting('server_version_num')::int,
            current_database(), current_user, current_schema(),
            current_setting('caredesk.rehearsal', true),
            NOT (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls OR rolinherit)
        FROM pg_roles WHERE rolname = current_user
    """)).one()
    if (
        not 160000 <= version < 170000
        or database != DATABASE
        or user != target_role(schema, kind)
        or (kind == "migrate" and schema_in_use != schema)
        or marker != "synthetic-002"
        or not restricted
    ):
        raise ValueError("isolated_target_required")
    if kind != "migrate" and connection.scalar(text("""
        SELECT pg_has_role(current_user, :owner, 'MEMBER')
    """), {"owner": target_role(schema, "migrate")}):
        raise ValueError("isolated_target_required")
    # Schema syntax has already been restricted to hexadecimal allocation names.
    connection.exec_driver_sql(f"SET LOCAL search_path TO {schema}, pg_catalog, public, pg_temp")


def inferred_schema(engine: Engine, kind: str) -> str:
    role = engine.url.username or ""
    match = re.fullmatch(rf"{re.escape(kind)}_([0-9a-f]{{32}})", role)
    if match is None:
        raise ValueError("isolated_target_required")
    schema = f"rehearsal_{match[1]}"
    check_url(engine, schema, kind)
    return schema


def set_scope(connection: Connection, actor: UUID, clinic: UUID, branch: UUID, revision: str) -> None:
    connection.execute(text("""
        SELECT set_config('rehearsal.actor', :actor, true),
            set_config('rehearsal.clinic', :clinic, true),
            set_config('rehearsal.branch', :branch, true),
            set_config('rehearsal.revision', :revision, true)
    """), {"actor": str(actor), "clinic": str(clinic), "branch": str(branch), "revision": revision})


def migrate(engine: Engine, schema: str, *, downgrade: bool = False) -> None:
    """Apply or remove only the explicitly named disposable allocation."""
    from alembic import command
    from alembic.config import Config

    check_url(engine, schema, "migrate")
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).with_name("alembic")))
    with engine.begin() as connection:
        check_connection(connection, schema, "migrate")
        config.attributes.update(connection=connection, schema=schema)
        if downgrade:
            command.downgrade(config, "base")
        else:
            command.upgrade(config, "head")
