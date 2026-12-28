"""Create the disposable workplace directory with a restricted reader."""

import re
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "001_workplace_directory"
down_revision = None
branch_labels = None
depends_on = None

TENANT_TABLES = ("clinics", "branches", "clinic_memberships", "user_roles", "roles", "audit_logs")


def migration_target():
    attrs = op.get_context().config.attributes
    db = op.get_bind()
    schema, runtime = attrs["schema"], attrs["runtime_role"]
    if not re.fullmatch(r"(workplace|identity)_[a-f0-9]{32}", schema) or not re.fullmatch(
        r"runtime_[a-f0-9]{32}", runtime
    ):
        raise RuntimeError("Use isolated Feature 001/003 schema and role names")
    version, database, current_schema, owner = db.execute(sa.text(
        "SELECT current_setting('server_version_num')::int, current_database(), current_schema(), current_user"
    )).one()
    if not 160000 <= version < 170000 or database not in {"caredesk_001_test", "caredesk_003_test"} or current_schema != schema:
        raise RuntimeError("Migration requires a disposable PostgreSQL 16 test database")
    flags = db.execute(sa.text(
        "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolreplication, "
        "pg_has_role(rolname, current_user, 'MEMBER') FROM pg_roles WHERE rolname = :role"
    ), {"role": runtime}).one()
    if not re.fullmatch(r"migrate_[a-f0-9]{32}", owner) or runtime == owner or any(flags):
        raise RuntimeError("Runtime must be a separate non-owner without bypass privileges")
    return db, schema, runtime, owner


def upgrade() -> None:
    db, schema, runtime, owner = migration_target()
    db.exec_driver_sql(f"SET LOCAL search_path = {schema}, pg_catalog, public, pg_temp")
    ddl = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    db.exec_driver_sql(ddl.replace("@schema@", schema))
    for table in TENANT_TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(
            f'CREATE POLICY directory_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    db.exec_driver_sql(f"""
        GRANT USAGE ON SCHEMA {schema} TO {runtime};
        REVOKE ALL ON ALL FUNCTIONS IN SCHEMA {schema} FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION directory_identity(), directory_assignments(),
            selected_roster(), roster_scope_active() TO {runtime};
        GRANT SELECT ON clinics, branches, clinic_memberships, user_roles, roles TO {runtime};
        GRANT INSERT ON audit_logs TO {runtime};

        CREATE POLICY directory_clinics ON clinics FOR SELECT TO {runtime}
        USING (EXISTS (SELECT FROM directory_assignments() AS a WHERE a.clinic_id = clinics.id));
        CREATE POLICY directory_branches ON branches FOR SELECT TO {runtime}
        USING (EXISTS (SELECT FROM directory_assignments() AS a WHERE a.branch_id = branches.id));
        CREATE POLICY directory_members ON clinic_memberships FOR SELECT TO {runtime}
        USING (EXISTS (SELECT FROM directory_assignments() AS a WHERE a.membership_id = clinic_memberships.id)
            OR EXISTS (SELECT FROM selected_roster() AS r WHERE r.membership_id = clinic_memberships.id));
        CREATE POLICY directory_grants ON user_roles FOR SELECT TO {runtime}
        USING (EXISTS (SELECT FROM directory_assignments() AS a WHERE a.grant_id = user_roles.id)
            OR EXISTS (SELECT FROM selected_roster() AS r WHERE r.grant_id = user_roles.id));
        CREATE POLICY directory_roles ON roles FOR SELECT TO {runtime}
        USING (EXISTS (SELECT FROM directory_assignments() AS a WHERE a.role_id = roles.id)
            OR EXISTS (SELECT FROM selected_roster() AS r WHERE r.role_id = roles.id));
        CREATE POLICY directory_audit ON audit_logs FOR INSERT TO {runtime} WITH CHECK (
            (action IN ('discovery', 'roster') AND result = 'deny'
              AND clinic_id IS NULL AND branch_id IS NULL AND resource_id IS NULL)
            OR (actor_id = (SELECT actor_id FROM directory_identity()) AND (
                (action = 'discovery' AND result = 'allow'
                    AND current_setting('caredesk.purpose', true) = 'discovery')
                OR (action = 'roster' AND roster_scope_active()
                    AND clinic_id::text = current_setting('caredesk.clinic_id', true)
                    AND branch_id::text = current_setting('caredesk.branch_id', true)
                    AND resource_id = branch_id)
            ))
        );
    """)


def downgrade() -> None:
    db, schema, runtime, _ = migration_target()
    db.exec_driver_sql(f"SET LOCAL search_path = {schema}, pg_catalog, public, pg_temp")
    db.exec_driver_sql("""
        DROP TABLE audit_logs, user_roles, role_permissions, clinic_memberships, branches,
            clinics, permissions, roles, staff_links, sessions, users;
        DROP FUNCTION selected_roster(), roster_scope_active(), directory_assignments(), directory_identity(),
            directory_version(), protect_staff_link(), check_role_scope(), protect_audit();
    """)
    db.exec_driver_sql(f"REVOKE USAGE ON SCHEMA {schema} FROM {runtime}")
