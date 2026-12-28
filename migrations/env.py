"""Isolated migration metadata for Feature 001."""

from alembic import context

from clinic_platform.audit.writer import audit_logs


def run() -> None:
    config = context.config
    connection = config.attributes.get("connection")
    schema = config.attributes.get("schema")
    if context.is_offline_mode() or connection is None or schema is None:
        raise RuntimeError("Use an explicit disposable connection and schema")
    context.configure(
        connection=connection,
        target_metadata=audit_logs.metadata,
        version_table_schema=schema,
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()


run()
