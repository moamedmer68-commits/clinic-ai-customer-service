"""Add privacy, consent, legal hold, context quarantine and restore gate constraints."""

from alembic import op

from deployment.rehearsal.database import check_connection, target_role


revision = "004_privacy_restore"
down_revision = "003_writer_fence"
branch_labels = None
depends_on = None


def target():
    schema = op.get_context().config.attributes["schema"]
    db = op.get_bind()
    check_connection(db, schema, "migrate")
    return db, schema, {kind: target_role(schema, kind) for kind in ("migrate", "import", "result", "audit")}


def upgrade() -> None:
    db, schema, roles = target()
    owner, importer, result = roles["migrate"], roles["import"], roles["result"]
    db.exec_driver_sql(f"""
        CREATE TABLE erasure_tombstone (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            subject_ref text NOT NULL CHECK (length(subject_ref) BETWEEN 1 AND 128),
            patient_id uuid,
            derivative_refs jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(derivative_refs) = 'array'),
            journal_revision integer NOT NULL CHECK (journal_revision > 0),
            applied_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (batch_id, clinic_id, branch_id, subject_ref),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
        );

        CREATE TABLE withdrawn_authority (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid,
            branch_id uuid,
            actor_id uuid NOT NULL,
            grant_ref text NOT NULL CHECK (length(grant_ref) BETWEEN 1 AND 128),
            journal_revision integer NOT NULL CHECK (journal_revision > 0),
            withdrawn_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (batch_id, actor_id, grant_ref),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace MATCH FULL
        );

        CREATE TABLE consent_projection (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid,
            branch_id uuid,
            patient_id uuid NOT NULL,
            actor_id uuid NOT NULL,
            purpose text NOT NULL CHECK (purpose IN ('care', 'handoff', 'export', 'platform')),
            policy_version text NOT NULL CHECK (length(policy_version) BETWEEN 1 AND 64),
            decision text NOT NULL CHECK (decision IN ('grant', 'withdraw')),
            effective_at timestamptz NOT NULL,
            proof_digest text NOT NULL CHECK (proof_digest ~ '^[0-9a-f]{{64}}$'),
            CHECK ((purpose = 'platform') = (clinic_id IS NULL AND branch_id IS NULL)),
            UNIQUE (batch_id, patient_id, purpose, effective_at),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace MATCH FULL
        );
        CREATE INDEX ix_consent_actor_effective ON consent_projection (actor_id, effective_at);

        CREATE TABLE legal_hold_projection (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            resource_type text NOT NULL CHECK (resource_type IN ('patient', 'visit', 'conversation', 'support_ticket', 'derivative', 'artifact')),
            resource_id uuid NOT NULL,
            resource_ref text NOT NULL CHECK (length(resource_ref) BETWEEN 1 AND 128),
            authority_ref text NOT NULL CHECK (length(authority_ref) BETWEEN 1 AND 128),
            authorized_by uuid NOT NULL,
            review_at timestamptz NOT NULL,
            released_at timestamptz,
            UNIQUE (batch_id, clinic_id, branch_id, resource_type, resource_id),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
        );
        CREATE INDEX ix_legal_hold_resource ON legal_hold_projection (resource_type, resource_id);
        CREATE INDEX ix_legal_hold_review ON legal_hold_projection (review_at);

        CREATE TABLE conversation_projection (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            user_id uuid NOT NULL,
            patient_id uuid,
            source_ref text NOT NULL CHECK (length(source_ref) BETWEEN 1 AND 128),
            locale text NOT NULL CHECK (locale IN ('en', 'ar')),
            title text NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
            status text NOT NULL CHECK (status IN ('active', 'handed_off', 'closed', 'expired')),
            last_active_at timestamptz NOT NULL,
            closed_at timestamptz,
            draft jsonb,
            draft_expires_at timestamptz,
            tombstoned boolean NOT NULL DEFAULT false,
            CHECK (status NOT IN ('closed', 'expired') OR (draft IS NULL AND draft_expires_at IS NULL)),
            CHECK ((status IN ('closed', 'expired')) = (closed_at IS NOT NULL)),
            UNIQUE (batch_id, clinic_id, branch_id, id),
            UNIQUE (batch_id, clinic_id, branch_id, source_ref),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
        );
        CREATE INDEX ix_conversation_user_active ON conversation_projection (user_id, last_active_at);
        CREATE INDEX ix_conversation_status_closed ON conversation_projection (status, closed_at);

        CREATE TABLE support_ticket_projection (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            conversation_id uuid,
            opened_by uuid,
            assigned_to uuid,
            kind text NOT NULL CHECK (kind IN ('handoff', 'complaint', 'help')),
            summary text NOT NULL CHECK (length(summary) BETWEEN 1 AND 240),
            status text NOT NULL CHECK (status IN ('pending', 'acknowledged', 'resolved', 'cancelled')),
            due_at timestamptz NOT NULL,
            closed_at timestamptz,
            CHECK ((status IN ('resolved', 'cancelled')) = (closed_at IS NOT NULL)),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace,
            FOREIGN KEY (batch_id, clinic_id, branch_id, conversation_id)
                REFERENCES conversation_projection (batch_id, clinic_id, branch_id, id)
        );
        CREATE INDEX ix_ticket_status_due ON support_ticket_projection (status, due_at);
        CREATE INDEX ix_ticket_assigned_status ON support_ticket_projection (assigned_to, status);
        CREATE INDEX ix_ticket_conversation ON support_ticket_projection (conversation_id);

        CREATE TABLE pending_action_projection (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            source_ref text NOT NULL CHECK (length(source_ref) BETWEEN 1 AND 128),
            conversation_id uuid,
            session_id uuid NOT NULL,
            actor_id uuid NOT NULL,
            patient_id uuid NOT NULL,
            operation text NOT NULL CHECK (operation IN ('book', 'cancel', 'move')),
            appointment_id uuid,
            slot_id uuid,
            payload_digest text CHECK (payload_digest ~ '^[0-9a-f]{{64}}$'),
            expected_version integer NOT NULL CHECK (expected_version >= 0),
            expires_at timestamptz NOT NULL,
            status text NOT NULL CHECK (status IN ('executed', 'failed', 'expired', 'cancelled')),
            outcome_ref text,
            pricing_id uuid,
            price_version integer,
            policy_version integer NOT NULL CHECK (policy_version >= 1),
            quote jsonb,
            conversation_version integer NOT NULL CHECK (conversation_version >= 0),
            CHECK ((status = 'executed') = (outcome_ref IS NOT NULL)),
            CHECK (
                (operation = 'book' AND slot_id IS NOT NULL)
                OR (operation = 'cancel' AND appointment_id IS NOT NULL)
                OR (operation = 'move' AND slot_id IS NOT NULL AND appointment_id IS NOT NULL)
            ),
            UNIQUE (batch_id, clinic_id, branch_id, source_ref),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
        );
        CREATE INDEX ix_pending_status_expires ON pending_action_projection (status, expires_at);

        CREATE TABLE restored_derivative (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid NOT NULL,
            branch_id uuid NOT NULL,
            kind text NOT NULL CHECK (kind IN ('thread', 'index_entry', 'attachment', 'artifact')),
            source_ref text NOT NULL CHECK (length(source_ref) BETWEEN 1 AND 128),
            patient_id uuid,
            content_digest text NOT NULL CHECK (content_digest ~ '^[0-9a-f]{{64}}$'),
            suppressed boolean NOT NULL DEFAULT false,
            UNIQUE (batch_id, clinic_id, branch_id, source_ref),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
        );

        CREATE TABLE context_quarantine (
            id uuid PRIMARY KEY,
            batch_id uuid NOT NULL REFERENCES rehearsal_batch(id),
            clinic_id uuid,
            branch_id uuid,
            artifact_kind text NOT NULL CHECK (artifact_kind IN (
                'unscoped_thread', 'unscoped_ticket', 'session', 'password_reset',
                'credential', 'uncertain_intent', 'outbound_delivery', 'tombstoned_subject'
            )),
            source_ref text NOT NULL CHECK (length(source_ref) BETWEEN 1 AND 128),
            disposition text NOT NULL CHECK (disposition IN ('quarantined', 'excluded', 'invalidated', 'suppressed', 'tombstoned')),
            reason_code text NOT NULL CHECK (length(reason_code) BETWEEN 1 AND 64),
            reconciled boolean NOT NULL DEFAULT false,
            UNIQUE (batch_id, artifact_kind, source_ref),
            FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace MATCH FULL
        );

        CREATE TABLE restore_privacy_gate (
            batch_id uuid PRIMARY KEY REFERENCES rehearsal_batch(id),
            snapshot_revision integer NOT NULL CHECK (snapshot_revision >= 1),
            applied_journal_revision integer NOT NULL CHECK (applied_journal_revision >= snapshot_revision),
            tombstones_applied boolean NOT NULL DEFAULT false,
            withdrawals_applied boolean NOT NULL DEFAULT false,
            holds_applied boolean NOT NULL DEFAULT false,
            intents_reconciled boolean NOT NULL DEFAULT false,
            outbound_deliveries integer NOT NULL DEFAULT 0 CHECK (outbound_deliveries = 0),
            replayable_intents integer NOT NULL DEFAULT 0 CHECK (replayable_intents = 0),
            cleared boolean GENERATED ALWAYS AS (
                tombstones_applied AND withdrawals_applied AND holds_applied AND intents_reconciled
            ) STORED
        );

        CREATE TRIGGER immutable_tombstone BEFORE UPDATE OR DELETE OR TRUNCATE ON erasure_tombstone
            FOR EACH STATEMENT EXECUTE FUNCTION protect_evidence();
        CREATE TRIGGER immutable_withdrawal BEFORE UPDATE OR DELETE OR TRUNCATE ON withdrawn_authority
            FOR EACH STATEMENT EXECUTE FUNCTION protect_evidence();
        CREATE TRIGGER immutable_consent BEFORE UPDATE OR DELETE OR TRUNCATE ON consent_projection
            FOR EACH STATEMENT EXECUTE FUNCTION protect_evidence();

        CREATE OR REPLACE FUNCTION permitted(required_purpose text) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM scope_grant
                WHERE role_name = session_user AND active AND purpose = required_purpose
                  AND actor_id::text = current_setting('rehearsal.actor', true)
                  AND clinic_id::text = current_setting('rehearsal.clinic', true)
                  AND branch_id::text = current_setting('rehearsal.branch', true)
                  AND revision = current_setting('rehearsal.revision', true)
                  AND NOT EXISTS (
                      SELECT 1 FROM withdrawn_authority w
                      WHERE w.actor_id = scope_grant.actor_id
                        AND (w.clinic_id IS NULL OR (w.clinic_id = scope_grant.clinic_id AND w.branch_id = scope_grant.branch_id))
                  )
            )
        $$;

        CREATE FUNCTION is_tombstoned_patient(batch uuid, target_patient uuid) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM erasure_tombstone
                WHERE batch_id = batch AND patient_id = target_patient
            )
        $$;

        CREATE FUNCTION is_tombstoned_account(batch uuid, target_account uuid) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM erasure_tombstone t
                JOIN patient_projection p ON p.batch_id = t.batch_id AND p.id = t.patient_id
                WHERE t.batch_id = batch AND p.account_id = target_account
            )
        $$;

        CREATE FUNCTION is_tombstoned_ref(batch uuid, ref text) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM erasure_tombstone
                WHERE batch_id = batch AND (subject_ref = ref OR derivative_refs ? ref)
            )
        $$;

        CREATE FUNCTION is_held(batch uuid, rtype text, rid uuid) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM legal_hold_projection
                WHERE batch_id = batch AND resource_type = rtype AND resource_id = rid AND released_at IS NULL
            )
        $$;

        CREATE FUNCTION is_held_ref(batch uuid, ref text) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM legal_hold_projection
                WHERE batch_id = batch AND resource_ref = ref AND released_at IS NULL
            )
        $$;

        CREATE FUNCTION privacy_gate_cleared(batch uuid) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM restore_privacy_gate WHERE batch_id = batch AND cleared
            )
        $$;

        REVOKE ALL ON erasure_tombstone, withdrawn_authority, consent_projection, legal_hold_projection,
            conversation_projection, support_ticket_projection, pending_action_projection,
            restored_derivative, context_quarantine, restore_privacy_gate FROM PUBLIC;
        REVOKE ALL ON FUNCTION is_tombstoned_patient(uuid, uuid), is_tombstoned_account(uuid, uuid),
            is_tombstoned_ref(uuid, text), is_held(uuid, text, uuid), is_held_ref(uuid, text),
            privacy_gate_cleared(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION is_tombstoned_patient(uuid, uuid), is_tombstoned_account(uuid, uuid),
            is_tombstoned_ref(uuid, text), is_held(uuid, text, uuid), is_held_ref(uuid, text),
            privacy_gate_cleared(uuid) TO {importer}, {result};

        GRANT SELECT, INSERT ON erasure_tombstone, consent_projection, pending_action_projection TO {importer};
        GRANT SELECT, INSERT, UPDATE ON legal_hold_projection, conversation_projection,
            support_ticket_projection, restored_derivative, context_quarantine, restore_privacy_gate TO {importer};
        GRANT SELECT ON consent_projection, conversation_projection, support_ticket_projection,
            pending_action_projection, restored_derivative TO {result};

        ALTER TABLE erasure_tombstone ENABLE ROW LEVEL SECURITY;
        ALTER TABLE erasure_tombstone FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_tombstone ON erasure_tombstone FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_tombstone ON erasure_tombstone FOR ALL TO {importer}
            USING (permitted('import') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));

        ALTER TABLE withdrawn_authority ENABLE ROW LEVEL SECURITY;
        ALTER TABLE withdrawn_authority FORCE ROW LEVEL SECURITY;
        CREATE POLICY manage_withdrawal ON withdrawn_authority FOR ALL TO {owner} USING (true) WITH CHECK (true);

        ALTER TABLE consent_projection ENABLE ROW LEVEL SECURITY;
        ALTER TABLE consent_projection FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_consent ON consent_projection FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_consent ON consent_projection FOR ALL TO {importer}
            USING (permitted('import') AND (clinic_id IS NULL OR same_scope(clinic_id, branch_id)))
            WITH CHECK (permitted('import') AND (clinic_id IS NULL OR same_scope(clinic_id, branch_id)));
        CREATE POLICY read_consent ON consent_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND verified_batch(batch_id) AND privacy_gate_cleared(batch_id)
                AND clinic_id IS NOT NULL AND same_scope(clinic_id, branch_id)
                AND NOT is_tombstoned_patient(batch_id, patient_id)
            );

        ALTER TABLE legal_hold_projection ENABLE ROW LEVEL SECURITY;
        ALTER TABLE legal_hold_projection FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_hold ON legal_hold_projection FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_hold ON legal_hold_projection FOR ALL TO {importer}
            USING (permitted('import') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));

        ALTER TABLE conversation_projection ENABLE ROW LEVEL SECURITY;
        ALTER TABLE conversation_projection FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_conversation ON conversation_projection FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_conversation ON conversation_projection FOR ALL TO {importer}
            USING (permitted('import') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));
        CREATE POLICY read_conversation ON conversation_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id)
                AND verified_batch(batch_id) AND privacy_gate_cleared(batch_id)
                AND NOT tombstoned AND NOT is_tombstoned_ref(batch_id, source_ref)
                AND (patient_id IS NULL OR NOT is_tombstoned_patient(batch_id, patient_id))
                AND NOT is_held(batch_id, 'conversation', id)
            );

        ALTER TABLE support_ticket_projection ENABLE ROW LEVEL SECURITY;
        ALTER TABLE support_ticket_projection FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_ticket ON support_ticket_projection FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_ticket ON support_ticket_projection FOR ALL TO {importer}
            USING (permitted('import') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));
        CREATE POLICY read_ticket ON support_ticket_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id)
                AND verified_batch(batch_id) AND privacy_gate_cleared(batch_id)
                AND NOT is_held(batch_id, 'support_ticket', id)
            );

        ALTER TABLE pending_action_projection ENABLE ROW LEVEL SECURITY;
        ALTER TABLE pending_action_projection FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_pending ON pending_action_projection FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_pending ON pending_action_projection FOR ALL TO {importer}
            USING (permitted('import') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));
        CREATE POLICY read_pending ON pending_action_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id)
                AND verified_batch(batch_id) AND privacy_gate_cleared(batch_id)
                AND NOT is_tombstoned_patient(batch_id, patient_id)
            );

        ALTER TABLE restored_derivative ENABLE ROW LEVEL SECURITY;
        ALTER TABLE restored_derivative FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_derivative ON restored_derivative FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_derivative ON restored_derivative FOR ALL TO {importer}
            USING (permitted('import') AND same_scope(clinic_id, branch_id))
            WITH CHECK (permitted('import') AND same_scope(clinic_id, branch_id));
        CREATE POLICY read_derivative ON restored_derivative FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id)
                AND verified_batch(batch_id) AND privacy_gate_cleared(batch_id)
                AND NOT suppressed AND NOT is_tombstoned_ref(batch_id, source_ref)
                AND (patient_id IS NULL OR NOT is_tombstoned_patient(batch_id, patient_id))
                AND NOT is_held(batch_id, 'artifact', id)
                AND NOT is_held(batch_id, 'derivative', id)
                AND NOT is_held_ref(batch_id, source_ref)
            );

        ALTER TABLE context_quarantine ENABLE ROW LEVEL SECURITY;
        ALTER TABLE context_quarantine FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_quarantine ON context_quarantine FOR SELECT TO {owner} USING (true);
        CREATE POLICY load_quarantine ON context_quarantine FOR ALL TO {importer}
            USING (permitted('import') AND (clinic_id IS NULL OR same_scope(clinic_id, branch_id)))
            WITH CHECK (permitted('import') AND (clinic_id IS NULL OR same_scope(clinic_id, branch_id)));

        ALTER TABLE restore_privacy_gate ENABLE ROW LEVEL SECURITY;
        ALTER TABLE restore_privacy_gate FORCE ROW LEVEL SECURITY;
        CREATE POLICY inspect_gate ON restore_privacy_gate FOR SELECT TO {owner} USING (true);
        CREATE POLICY manage_gate ON restore_privacy_gate FOR ALL TO {importer}
            USING (permitted('import')) WITH CHECK (permitted('import'));

        DROP POLICY read_verified ON account_projection;
        CREATE POLICY read_verified ON account_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id)
                AND NOT is_tombstoned_account(batch_id, id)
            );

        DROP POLICY read_verified ON patient_projection;
        CREATE POLICY read_verified ON patient_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id)
                AND NOT is_tombstoned_patient(batch_id, id)
            );

        DROP POLICY read_verified ON visit_projection;
        CREATE POLICY read_verified ON visit_projection FOR SELECT TO {result}
            USING (
                permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id)
                AND NOT is_tombstoned_patient(batch_id, patient_id)
            );
    """)


def downgrade() -> None:
    db, schema, roles = target()
    result = roles["result"]
    db.exec_driver_sql(f"""
        DROP POLICY read_verified ON account_projection;
        CREATE POLICY read_verified ON account_projection FOR SELECT TO {result}
            USING (permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id));

        DROP POLICY read_verified ON patient_projection;
        CREATE POLICY read_verified ON patient_projection FOR SELECT TO {result}
            USING (permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id));

        DROP POLICY read_verified ON visit_projection;
        CREATE POLICY read_verified ON visit_projection FOR SELECT TO {result}
            USING (permitted('read') AND same_scope(clinic_id, branch_id) AND verified_batch(batch_id));

        CREATE OR REPLACE FUNCTION permitted(required_purpose text) RETURNS boolean
            STABLE SECURITY DEFINER LANGUAGE sql SET search_path = {schema}, pg_catalog, pg_temp AS $$
            SELECT EXISTS (
                SELECT 1 FROM scope_grant
                WHERE role_name = session_user AND active AND purpose = required_purpose
                  AND actor_id::text = current_setting('rehearsal.actor', true)
                  AND clinic_id::text = current_setting('rehearsal.clinic', true)
                  AND branch_id::text = current_setting('rehearsal.branch', true)
                  AND revision = current_setting('rehearsal.revision', true)
            )
        $$;

        DROP TABLE support_ticket_projection, pending_action_projection, conversation_projection,
            restored_derivative, context_quarantine, legal_hold_projection, consent_projection,
            erasure_tombstone, withdrawn_authority, restore_privacy_gate;
        DROP FUNCTION is_tombstoned_patient(uuid, uuid), is_tombstoned_account(uuid, uuid),
            is_tombstoned_ref(uuid, text), is_held(uuid, text, uuid), is_held_ref(uuid, text),
            privacy_gate_cleared(uuid);
    """)
