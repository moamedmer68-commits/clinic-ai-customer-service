"""Add a transactional writer fence to the isolated rehearsal target."""

from alembic import op

from deployment.rehearsal.database import check_connection, target_role


revision = "003_writer_fence"
down_revision = "002_rehearsal"
branch_labels = None
depends_on = None


def target():
    schema = op.get_context().config.attributes["schema"]
    db = op.get_bind()
    check_connection(db, schema, "migrate")
    return db, schema, target_role(schema, "migrate"), target_role(schema, "import")


def upgrade() -> None:
    db, schema, owner, importer = target()
    db.exec_driver_sql(f"""
        CREATE TABLE writer_fence (
            id uuid PRIMARY KEY,
            owner text NOT NULL DEFAULT 'legacy' CHECK (owner IN ('legacy', 'target', 'frozen')),
            generation integer NOT NULL DEFAULT 0 CHECK (generation >= 0),
            watermarks jsonb NOT NULL CHECK (jsonb_typeof(watermarks) = 'object' AND watermarks <> '{{}}'),
            target_writes integer NOT NULL DEFAULT 0 CHECK (target_writes >= 0),
            verified_batch uuid REFERENCES rehearsal_batch(id),
            last_decision uuid UNIQUE
        );
        CREATE TABLE writer_member (
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            group_id uuid NOT NULL REFERENCES writer_fence(id),
            PRIMARY KEY (clinic_id, branch_id),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
        );
        CREATE TABLE writer_receipt (
            group_id uuid REFERENCES writer_fence(id),
            request_id uuid,
            actor_id uuid NOT NULL,
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            action text NOT NULL CHECK (action IN ('legacy', 'target', 'transfer', 'freeze', 'restore_legacy')),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace,
            PRIMARY KEY (group_id, request_id)
        );
        CREATE FUNCTION writer_scope_lock() RETURNS boolean
            SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM scope_grant
                WHERE role_name = session_user AND active AND purpose = 'handover'
                  AND actor_id::text = current_setting('rehearsal.actor', true)
                  AND clinic_id::text = current_setting('rehearsal.clinic', true)
                  AND branch_id::text = current_setting('rehearsal.branch', true)
                  AND revision = current_setting('rehearsal.revision', true)
                FOR SHARE
            )
        $$;
        CREATE FUNCTION writer_group_closed(batch uuid, members jsonb) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT NOT EXISTS (
                SELECT 1 FROM doctor_assignment present
                JOIN doctor_assignment other ON other.batch_id = present.batch_id AND other.doctor_id = present.doctor_id
                WHERE present.batch_id = batch
                  AND members ? (present.clinic_id::text || ':' || present.branch_id::text)
                  AND NOT (members ? (other.clinic_id::text || ':' || other.branch_id::text))
            ) AND NOT EXISTS (
                SELECT 1 FROM jsonb_object_keys(members) AS scope(key)
                WHERE NOT EXISTS (
                    SELECT 1 FROM row_disposition d WHERE d.batch_id = batch
                        AND scope.key = d.clinic_id::text || ':' || d.branch_id::text
                    UNION ALL
                    SELECT 1 FROM doctor_assignment d WHERE d.batch_id = batch
                        AND scope.key = d.clinic_id::text || ':' || d.branch_id::text
                )
            )
        $$;
        CREATE FUNCTION writer_guard_update() RETURNS trigger
            SECURITY DEFINER LANGUAGE plpgsql SET search_path = {schema}, pg_catalog, pg_temp AS $$
        BEGIN
            IF NEW.target_writes < OLD.target_writes OR NEW.generation < OLD.generation
                OR (NEW.owner = 'legacy' AND OLD.target_writes > 0)
                OR ARRAY(SELECT jsonb_object_keys(NEW.watermarks) ORDER BY 1)
                    <> ARRAY(SELECT jsonb_object_keys(OLD.watermarks) ORDER BY 1) THEN
                RAISE EXCEPTION 'writer fence cannot move backwards';
            END IF;
            IF NEW.owner IS DISTINCT FROM OLD.owner OR NEW.generation IS DISTINCT FROM OLD.generation
                OR NEW.verified_batch IS DISTINCT FROM OLD.verified_batch
                OR NEW.last_decision IS DISTINCT FROM OLD.last_decision THEN
                IF NEW.generation <> OLD.generation + 1
                    OR NEW.last_decision IS NOT DISTINCT FROM OLD.last_decision
                    OR NOT EXISTS (
                        SELECT 1 FROM audit_logs
                        WHERE request_id = NEW.last_decision AND result = 'allow' AND action = 'handover'
                            AND resource_id = NEW.verified_batch
                            AND actor_id::text = current_setting('rehearsal.actor', true)
                            AND same_scope(clinic_id, branch_id)
                            AND created_at > clock_timestamp() - interval '5 minutes'
                    ) OR EXISTS (SELECT 1 FROM writer_receipt WHERE request_id = NEW.last_decision) THEN
                    RAISE EXCEPTION 'current writer decision required';
                END IF;
            END IF;
            RETURN NEW;
        END
        $$;
        CREATE TRIGGER respect_writer_fence BEFORE UPDATE ON writer_fence
            FOR EACH ROW EXECUTE FUNCTION writer_guard_update();
        REVOKE ALL ON writer_fence, writer_member, writer_receipt FROM PUBLIC;
        REVOKE ALL ON FUNCTION writer_scope_lock(), writer_group_closed(uuid, jsonb) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION writer_scope_lock(), writer_group_closed(uuid, jsonb) TO {importer};
        ALTER TABLE writer_fence ENABLE ROW LEVEL SECURITY;
        ALTER TABLE writer_fence FORCE ROW LEVEL SECURITY;
        CREATE POLICY seed_writer_fence ON writer_fence FOR ALL TO {owner} USING (true) WITH CHECK (true);
        CREATE POLICY use_writer_fence ON writer_fence FOR ALL TO {importer}
            USING (permitted('handover') AND watermarks ? (
                current_setting('rehearsal.clinic', true) || ':' || current_setting('rehearsal.branch', true)
            ))
            WITH CHECK (permitted('handover') AND watermarks ? (
                current_setting('rehearsal.clinic', true) || ':' || current_setting('rehearsal.branch', true)
            ));
        GRANT SELECT, UPDATE(owner, generation, watermarks, target_writes, verified_batch, last_decision) ON writer_fence TO {importer};
        ALTER TABLE writer_receipt ENABLE ROW LEVEL SECURITY;
        ALTER TABLE writer_receipt FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_writer_receipt ON writer_receipt FOR SELECT TO {owner} USING (true);
        CREATE POLICY use_writer_receipt ON writer_receipt FOR ALL TO {importer}
            USING (permitted('handover') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('handover') AND same_scope(clinic_id, branch_id)
                AND actor_id::text = current_setting('rehearsal.actor', true));
        GRANT SELECT, INSERT ON writer_receipt TO {importer};
    """)


def downgrade() -> None:
    db, _, _, _ = target()
    db.exec_driver_sql("""
        DROP TABLE writer_receipt, writer_member, writer_fence;
        DROP FUNCTION writer_scope_lock(), writer_group_closed(uuid, jsonb), writer_guard_update();
    """)
