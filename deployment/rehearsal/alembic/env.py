"""Alembic configuration isolated from application startup and Feature 001."""

from alembic import context

from deployment.rehearsal.database import check_connection
from deployment.rehearsal.schema import metadata


def run() -> None:
    connection = context.config.attributes.get("connection")
    schema = context.config.attributes.get("schema")
    if context.is_offline_mode() or connection is None or not schema:
        raise ValueError("isolated_target_required")
    check_connection(connection, schema, "migrate")
    context.configure(
        connection=connection,
        target_metadata=metadata,
        version_table_schema=schema,
        version_table="rehearsal_versions",
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()


run()
