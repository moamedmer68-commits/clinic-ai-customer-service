"""Verify the harness before a rehearsal migration can use its roles."""

from sqlalchemy import text


def test_disposable_target_and_separate_roles(rehearsal_postgres):
    target = rehearsal_postgres
    roles = {
        target.migration_role: target.migration,
        target.import_role: target.importer,
        target.result_role: target.result,
        target.audit_role: target.audit,
    }
    assert len(roles) == 4
    for role, engine in roles.items():
        with engine.connect() as db:
            assert db.execute(text(
                "SELECT current_database(), current_user, current_setting('caredesk.rehearsal'), "
                "rolsuper, rolcreaterole, rolcreatedb, rolinherit, rolreplication, rolbypassrls "
                "FROM pg_roles WHERE rolname = current_user"
            )).one() == ("caredesk_002_test", role, "synthetic-002", *(False,) * 6)
            assert db.scalar(text("SELECT has_schema_privilege(:schema, 'CREATE')"), {
                "schema": target.schema,
            }) is (role == target.migration_role)
