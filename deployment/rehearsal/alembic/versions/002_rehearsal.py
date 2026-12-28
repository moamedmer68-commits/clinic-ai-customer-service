"""Create the disposable synthetic rehearsal projection and evidence."""

from pathlib import Path

from alembic import op

from deployment.rehearsal.database import check_connection, target_role


revision = "002_rehearsal"
down_revision = None
branch_labels = None
depends_on = None

SCOPED_TABLES = (
    "row_disposition", "row_target", "account_projection", "patient_projection",
    "doctor_assignment", "slot_projection", "visit_projection", "visit_history",
)


def target():
    schema = op.get_context().config.attributes["schema"]
    connection = op.get_bind()
    check_connection(connection, schema, "migrate")
    return connection, schema, {kind: target_role(schema, kind) for kind in ("migrate", "import", "result", "audit")}


def upgrade() -> None:
    connection, schema, roles = target()
    owner, importer, result, auditor = (roles[kind] for kind in ("migrate", "import", "result", "audit"))
    ddl = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8").replace("@schema@", schema)
    connection.exec_driver_sql(ddl)
    connection.exec_driver_sql(f"""
        REVOKE ALL ON SCHEMA {schema} FROM PUBLIC;
        REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM PUBLIC;
        REVOKE ALL ON ALL FUNCTIONS IN SCHEMA {schema} FROM PUBLIC;
        GRANT USAGE ON SCHEMA {schema} TO {importer}, {result}, {auditor};
        GRANT EXECUTE ON FUNCTION permitted(text), same_scope(uuid, uuid) TO {importer}, {result}, {auditor};
        GRANT EXECUTE ON FUNCTION verified_batch(uuid) TO {result};
        GRANT EXECUTE ON FUNCTION authorized_auditor(uuid) TO {auditor};
        GRANT SELECT, INSERT, UPDATE ON rehearsal_batch TO {importer};
        GRANT INSERT ON audit_logs TO {auditor};
        ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
        ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_evidence ON audit_logs FOR SELECT TO {owner} USING (true);
        CREATE POLICY write_evidence ON audit_logs FOR INSERT TO {auditor} WITH CHECK (
            authorized_auditor(actor_id) AND (
                (result = 'deny' AND clinic_id IS NULL AND branch_id IS NULL AND resource_id IS NULL)
                OR (result = 'allow' AND actor_id::text = current_setting('rehearsal.actor', true)
                    AND permitted('audit') AND same_scope(clinic_id, branch_id))
            )
        );
    """)
    for table in SCOPED_TABLES:
        connection.exec_driver_sql(f"""
            ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
            GRANT SELECT, INSERT ON {table} TO {importer};
            GRANT SELECT ON {table} TO {result};
            CREATE POLICY inspect_rehearsal ON {table} FOR SELECT TO {owner} USING (true);
            CREATE POLICY load_rehearsal ON {table} FOR ALL TO {importer}
                USING (permitted('import') AND same_scope(clinic_id, branch_id))
                WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));
            CREATE POLICY read_verified ON {table} FOR SELECT TO {result}
                USING (permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id));
        """)


def downgrade() -> None:
    connection, schema, roles = target()
    all_tables = ", ".join((*reversed(SCOPED_TABLES), "audit_logs"))
    connection.exec_driver_sql(f"""
        DROP TABLE {all_tables};
        DROP FUNCTION permitted(text), same_scope(uuid, uuid), verified_batch(uuid), authorized_auditor(uuid), protect_evidence();
        DROP TABLE rehearsal_batch, scope_grant, workplace;
        REVOKE USAGE ON SCHEMA {schema} FROM {roles['import']}, {roles['result']}, {roles['audit']};
    """)
