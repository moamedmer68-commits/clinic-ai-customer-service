from sqlalchemy import text


def test_runtime_reuses_only_its_connection(directory_postgres):
    target = directory_postgres
    with target.migration.connect() as migration, target.writer.connect() as writer:
        assert migration.scalar(text("SELECT current_schema()")) == target.schema
        assert migration.scalar(text("SELECT pg_backend_pid()")) != writer.scalar(
            text("SELECT pg_backend_pid()")
        )
        with target.runtime.connect() as first:
            backend = first.scalar(text("SELECT pg_backend_pid()"))
            assert first.scalar(text("SELECT current_user")) == target.runtime_role
            assert first.execute(text(
                "SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles WHERE rolname = current_user"
            )).one() == (False, False, False)
            first.execute(text("SET LOCAL caredesk.test_context = 'first'"))

        with target.runtime.connect() as second:
            assert second.scalar(text("SELECT pg_backend_pid()")) == backend
            assert second.scalar(text("SELECT current_setting('caredesk.test_context', true)")) == ""
