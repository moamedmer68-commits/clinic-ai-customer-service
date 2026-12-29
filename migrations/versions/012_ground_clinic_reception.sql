-- Feature 014 (AI-01 + AI-02): Grounded clinic reception, versioned receptionist settings,
-- clinic-isolated knowledge governance & lexical/embedding RAG, scoped conversations,
-- server-staged bound pending actions, PII-free AI usage metering and durable handoffs.

-- =============================================================================
-- 1. Canonical Feature 014 tables (forced RLS, owner-only direct access)
-- =============================================================================

CREATE TABLE knowledge_bases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 120),
    locale text NOT NULL CHECK (locale IN ('ar-EG', 'en-EG')),
    active_revision integer CHECK (active_revision IS NULL OR active_revision > 0),
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'withdrawn')),
    published_at timestamptz,
    UNIQUE (clinic_id, name, locale),
    UNIQUE (clinic_id, id)
);
CREATE INDEX ix_knowledge_bases_status ON knowledge_bases (clinic_id, status);

CREATE TABLE receptionist_configs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid,
    revision integer NOT NULL CHECK (revision > 0),
    languages text[] NOT NULL CHECK (
        array_length(languages, 1) >= 1
        AND languages <@ ARRAY['ar-EG', 'en-EG']::text[]
    ),
    policy jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(policy) = 'object'),
    knowledge_base_id uuid NOT NULL,
    model_key text NOT NULL DEFAULT 'deterministic-only' CHECK (length(btrim(model_key)) BETWEEN 1 AND 64),
    handoff_target text NOT NULL CHECK (length(btrim(handoff_target)) BETWEEN 2 AND 120),
    enabled boolean NOT NULL DEFAULT false,
    approved_by uuid REFERENCES users (id),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, knowledge_base_id) REFERENCES knowledge_bases (clinic_id, id),
    CONSTRAINT uq_receptionist_configs_scope_rev UNIQUE NULLS NOT DISTINCT (clinic_id, branch_id, revision)
);
CREATE UNIQUE INDEX uq_receptionist_configs_enabled
    ON receptionist_configs (clinic_id, branch_id) NULLS NOT DISTINCT
    WHERE enabled;

CREATE TABLE knowledge_documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    knowledge_base_id uuid NOT NULL,
    file_id uuid REFERENCES files (id),
    revision integer NOT NULL CHECK (revision > 0),
    source_key text NOT NULL CHECK (source_key ~ '^[a-z0-9][a-z0-9._-]{1,63}$'),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 160),
    content text NOT NULL CHECK (length(btrim(content)) BETWEEN 1 AND 12000),
    checksum text NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
    drafted_by uuid NOT NULL REFERENCES users (id),
    approved_by uuid REFERENCES users (id),
    review_note text CHECK (review_note IS NULL OR length(btrim(review_note)) BETWEEN 1 AND 300),
    published_at timestamptz,
    expires_at timestamptz,
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'withdrawn', 'rejected')),
    branch_id uuid,
    audience text NOT NULL DEFAULT 'patient' CHECK (audience IN ('patient', 'public')),
    valid_from timestamptz,
    scan_findings jsonb NOT NULL DEFAULT '[]'::jsonb,
    CHECK (approved_by IS NULL OR approved_by <> drafted_by),
    CHECK (status <> 'published' OR (approved_by IS NOT NULL AND published_at IS NOT NULL)),
    CHECK (expires_at IS NULL OR valid_from IS NULL OR expires_at > valid_from),
    FOREIGN KEY (clinic_id, knowledge_base_id) REFERENCES knowledge_bases (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    UNIQUE (knowledge_base_id, revision, source_key),
    UNIQUE (clinic_id, id)
);
CREATE INDEX ix_knowledge_documents_status_expires ON knowledge_documents (clinic_id, status, expires_at);

CREATE TABLE knowledge_chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    document_id uuid NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal > 0),
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 4000),
    model_key text NOT NULL DEFAULT 'lexical-only' CHECK (length(btrim(model_key)) BETWEEN 1 AND 64),
    embedding double precision[],
    chunker_version text NOT NULL DEFAULT 'v1' CHECK (length(btrim(chunker_version)) BETWEEN 1 AND 32),
    source_digest text NOT NULL CHECK (source_digest ~ '^[0-9a-f]{64}$'),
    search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(body, ''))) STORED,
    FOREIGN KEY (clinic_id, document_id) REFERENCES knowledge_documents (clinic_id, id) ON DELETE CASCADE,
    UNIQUE (document_id, ordinal, model_key)
);
CREATE INDEX ix_knowledge_chunks_doc_model ON knowledge_chunks (document_id, model_key);
CREATE INDEX ix_knowledge_chunks_tsv ON knowledge_chunks USING gin (search_tsv);

CREATE TABLE conversations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid,
    user_id uuid NOT NULL REFERENCES users (id),
    patient_id uuid REFERENCES patients (id),
    locale text NOT NULL DEFAULT 'ar-EG' CHECK (locale IN ('ar-EG', 'en-EG')),
    title text NOT NULL DEFAULT '' CHECK (length(title) <= 160),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'handed_off', 'closed')),
    last_active_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    closed_at timestamptz,
    draft jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(draft) = 'object'),
    draft_expires_at timestamptz,
    CHECK ((status = 'closed' AND closed_at IS NOT NULL) OR (status <> 'closed' AND closed_at IS NULL)),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    UNIQUE (clinic_id, id)
);
CREATE INDEX ix_conversations_user_active ON conversations (user_id, last_active_at DESC);
CREATE INDEX ix_conversations_status_closed ON conversations (status, closed_at);

CREATE TABLE messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    conversation_id uuid NOT NULL,
    sequence integer NOT NULL CHECK (sequence > 0),
    role text NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 4000),
    client_ref text CHECK (client_ref IS NULL OR client_ref ~ '^[A-Za-z0-9._:-]{1,64}$'),
    source_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    FOREIGN KEY (clinic_id, conversation_id) REFERENCES conversations (clinic_id, id) ON DELETE CASCADE,
    UNIQUE (conversation_id, sequence)
);
CREATE UNIQUE INDEX uq_messages_conv_client_ref
    ON messages (conversation_id, client_ref)
    WHERE client_ref IS NOT NULL;

CREATE TABLE pending_actions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    session_id uuid NOT NULL REFERENCES sessions (id),
    actor_id uuid NOT NULL REFERENCES users (id),
    patient_id uuid NOT NULL REFERENCES patients (id),
    operation text NOT NULL CHECK (operation IN ('book', 'cancel', 'reschedule')),
    appointment_id uuid,
    slot_id uuid REFERENCES appointment_slots (id),
    payload_digest text CHECK (payload_digest IS NULL OR payload_digest ~ '^[0-9a-f]{64}$'),
    expected_version integer NOT NULL DEFAULT 1 CHECK (expected_version > 0),
    expires_at timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'executed', 'failed', 'expired', 'cancelled')),
    outcome_ref text CHECK (outcome_ref IS NULL OR length(btrim(outcome_ref)) BETWEEN 1 AND 128),
    pricing_id uuid,
    price_version integer CHECK (price_version IS NULL OR price_version > 0),
    policy_version integer NOT NULL DEFAULT 1 CHECK (policy_version > 0),
    quote jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(quote) = 'object'),
    conversation_version integer NOT NULL CHECK (conversation_version > 0),
    CHECK (
        (operation = 'book' AND slot_id IS NOT NULL)
        OR (operation = 'cancel' AND appointment_id IS NOT NULL)
        OR (operation = 'reschedule' AND appointment_id IS NOT NULL AND slot_id IS NOT NULL)
    ),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, conversation_id) REFERENCES conversations (clinic_id, id) ON DELETE CASCADE,
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments (clinic_id, branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, pricing_id) REFERENCES pricing (clinic_id, branch_id, id)
);
CREATE UNIQUE INDEX uq_pending_actions_active_conv
    ON pending_actions (conversation_id)
    WHERE status IN ('pending', 'processing');
CREATE INDEX ix_pending_actions_status_expires ON pending_actions (status, expires_at);

CREATE TABLE ai_usage (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    call_index integer NOT NULL CHECK (call_index > 0),
    model_key text NOT NULL CHECK (length(btrim(model_key)) BETWEEN 1 AND 64),
    input_tokens integer NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
    output_tokens integer NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
    cost_micros bigint NOT NULL DEFAULT 0 CHECK (cost_micros >= 0),
    currency char(3) NOT NULL DEFAULT 'USD' CHECK (length(currency) = 3 AND currency = upper(currency)),
    latency_ms integer NOT NULL DEFAULT 0 CHECK (latency_ms >= 0),
    result text NOT NULL CHECK (result IN (
        'ok', 'rejected', 'timeout', 'rate_limited', 'error', 'circuit_open', 'budget_exceeded', 'disabled'
    )),
    embedding_units integer NOT NULL DEFAULT 0 CHECK (embedding_units >= 0),
    rate_version text NOT NULL DEFAULT '2026-12-v1' CHECK (length(btrim(rate_version)) BETWEEN 1 AND 32),
    region text NOT NULL DEFAULT 'unapproved-local' CHECK (length(btrim(region)) BETWEEN 1 AND 64),
    UNIQUE (request_id, call_index)
);
CREATE INDEX ix_ai_usage_created_model ON ai_usage (created_at, model_key);

-- =============================================================================
-- 2. Collision-free shared CHECK constraints (010 + optional 013 + 014)
-- =============================================================================

DO $$
DECLARE
    v_has_support_gov boolean := (
        to_regclass('@schema@.support_grants') IS NOT NULL
        OR to_regclass('support_grants') IS NOT NULL
    );
BEGIN
    ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
    IF v_has_support_gov THEN
        ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
            operation IN (
                'booking_create', 'booking_hold', 'booking_confirm',
                'booking_cancel', 'booking_reschedule', 'booking_patient_register',
                'support_ticket_create', 'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_export_reissue',
                'shift_checkin', 'shift_transition', 'shift_queue_call',
                'shift_invoice_create', 'shift_cash_collect', 'shift_cash_refund',
                'shift_cash_expense', 'shift_close_submit', 'shift_close_approve',
                'support_case_create', 'support_case_update', 'support_case_reply',
                'support_case_escalate', 'support_grant_create', 'support_grant_revoke',
                'support_alert_ack', 'support_flag_update',
                'assistant_message', 'assistant_action_decision', 'assistant_handoff',
                'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_config_update'
            )
        );
    ELSE
        ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
            operation IN (
                'booking_create', 'booking_hold', 'booking_confirm',
                'booking_cancel', 'booking_reschedule', 'booking_patient_register',
                'support_ticket_create', 'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_export_reissue',
                'shift_checkin', 'shift_transition', 'shift_queue_call',
                'shift_invoice_create', 'shift_cash_collect', 'shift_cash_refund',
                'shift_cash_expense', 'shift_close_submit', 'shift_close_approve',
                'assistant_message', 'assistant_action_decision', 'assistant_handoff',
                'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_config_update'
            )
        );
    END IF;

    ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_action;
    IF v_has_support_gov THEN
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_action CHECK (
            action IN (
                'discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration',
                'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change',
                'reset_request', 'reset_confirm', 'session_list', 'session_revoke',
                'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle',
                'workplace_create', 'workplace_list_invitations', 'workplace_preview', 'workplace_accept',
                'workplace_decline', 'workplace_revoke', 'workplace_members', 'workplace_update',
                'workplace_approve', 'workplace_check_access',
                'directory_apply', 'directory_applications_read', 'directory_doctor_profile',
                'directory_file_register', 'directory_file_scan', 'directory_verify_submit',
                'directory_queue_read', 'directory_verify_decide', 'directory_clinic_control',
                'directory_branch_create', 'directory_branch_update', 'directory_assignment_create',
                'directory_service_create', 'directory_price_create', 'directory_import_preview',
                'directory_continuity_read', 'directory_preview_read',
                'booking_create', 'booking_hold', 'booking_confirm', 'booking_cancel',
                'booking_reschedule', 'booking_read', 'booking_lookup',
                'booking_patient_register', 'booking_expire',
                'patient_visits_list', 'support_ticket_create', 'support_ticket_read',
                'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_request_read', 'privacy_export_download',
                'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay',
                'privacy_audit_read',
                'shift_agenda_read', 'shift_patient_search', 'shift_checkin', 'shift_transition',
                'shift_queue_read', 'shift_queue_call', 'shift_invoice_create', 'shift_cash_collect',
                'shift_receipt_read', 'shift_cash_refund', 'shift_cash_expense', 'shift_close_read',
                'shift_close_submit', 'shift_close_approve',
                'support_case_create', 'support_case_read', 'support_case_update',
                'support_case_reply', 'support_case_escalate', 'support_grant_create',
                'support_grant_read', 'support_grant_revoke', 'support_activity_read',
                'support_inbox_read', 'support_inbox_ack', 'support_overview_read',
                'support_flag_update', 'support_health_read',
                'assistant_config_read', 'assistant_config_update', 'assistant_kb_draft',
                'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_conversation_create',
                'assistant_message_send', 'assistant_action_stage', 'assistant_action_decide',
                'assistant_handoff', 'assistant_conversation_delete'
            )
        );
    ELSE
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_action CHECK (
            action IN (
                'discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration',
                'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change',
                'reset_request', 'reset_confirm', 'session_list', 'session_revoke',
                'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle',
                'workplace_create', 'workplace_list_invitations', 'workplace_preview', 'workplace_accept',
                'workplace_decline', 'workplace_revoke', 'workplace_members', 'workplace_update',
                'workplace_approve', 'workplace_check_access',
                'directory_apply', 'directory_applications_read', 'directory_doctor_profile',
                'directory_file_register', 'directory_file_scan', 'directory_verify_submit',
                'directory_queue_read', 'directory_verify_decide', 'directory_clinic_control',
                'directory_branch_create', 'directory_branch_update', 'directory_assignment_create',
                'directory_service_create', 'directory_price_create', 'directory_import_preview',
                'directory_continuity_read', 'directory_preview_read',
                'booking_create', 'booking_hold', 'booking_confirm', 'booking_cancel',
                'booking_reschedule', 'booking_read', 'booking_lookup',
                'booking_patient_register', 'booking_expire',
                'patient_visits_list', 'support_ticket_create', 'support_ticket_read',
                'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_request_read', 'privacy_export_download',
                'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay',
                'privacy_audit_read',
                'shift_agenda_read', 'shift_patient_search', 'shift_checkin', 'shift_transition',
                'shift_queue_read', 'shift_queue_call', 'shift_invoice_create', 'shift_cash_collect',
                'shift_receipt_read', 'shift_cash_refund', 'shift_cash_expense', 'shift_close_read',
                'shift_close_submit', 'shift_close_approve',
                'assistant_config_read', 'assistant_config_update', 'assistant_kb_draft',
                'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_conversation_create',
                'assistant_message_send', 'assistant_action_stage', 'assistant_action_decide',
                'assistant_handoff', 'assistant_conversation_delete'
            )
        );
    END IF;

    ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
    IF v_has_support_gov THEN
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket',
                'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone',
                'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense',
                'support_grant', 'notification', 'feature_flag', 'operational_alert',
                'receptionist_config', 'knowledge_base', 'knowledge_document',
                'conversation', 'pending_action'
            )
        );
    ELSE
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket',
                'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone',
                'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense',
                'receptionist_config', 'knowledge_base', 'knowledge_document',
                'conversation', 'pending_action'
            )
        );
    END IF;
END
$$;

-- =============================================================================
-- 3. Internal assistant_* helpers
-- =============================================================================

CREATE FUNCTION assistant_resolve_staff(p_clinic uuid)
RETURNS TABLE(
    actor_id uuid,
    actor_name text,
    roles text[],
    can_manage boolean,
    can_draft boolean,
    can_handoff boolean
)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_name text;
    v_roles text[];
    v_can_manage boolean;
    v_can_draft boolean;
    v_can_handoff boolean;
BEGIN
    SELECT i.actor_id, i.audience, u.display_name
    INTO v_actor, v_audience, v_name
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience <> 'staff' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF NOT EXISTS (SELECT FROM clinics c WHERE c.id = p_clinic AND c.status = 'active') THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT array_agg(DISTINCT r.code ORDER BY r.code) INTO v_roles
    FROM user_roles g
    JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
      AND m.status = 'active'
    JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
    WHERE g.user_id = v_actor
      AND g.clinic_id = p_clinic
      AND g.revoked_at IS NULL;

    IF v_roles IS NULL OR array_length(v_roles, 1) IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    v_can_manage := v_roles && ARRAY['clinic_owner', 'clinic_manager'];
    v_can_draft := v_roles && ARRAY['clinic_owner', 'clinic_manager', 'doctor', 'receptionist'];
    v_can_handoff := v_roles && ARRAY['clinic_owner', 'clinic_manager', 'doctor', 'receptionist'];

    RETURN QUERY SELECT v_actor, v_name, v_roles, v_can_manage, v_can_draft, v_can_handoff;
END
$$;

CREATE FUNCTION assistant_resolve_patient()
RETURNS TABLE(actor_id uuid, session_id uuid, session_expires_at timestamptz, patient_id uuid, display_name text)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_session uuid;
    v_audience text;
    v_expires timestamptz;
    v_patient uuid;
    v_name text;
BEGIN
    SELECT i.actor_id, i.session_id, i.audience, s.expires_at, u.display_name
    INTO v_actor, v_session, v_audience, v_expires, v_name
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience <> 'patient' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT p.id INTO v_patient FROM patients p WHERE p.user_id = v_actor AND p.status = 'active';
    IF v_patient IS NULL THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    RETURN QUERY SELECT v_actor, v_session, v_expires, v_patient, v_name;
END
$$;

CREATE FUNCTION assistant_ensure_kb(p_clinic uuid, p_locale text)
RETURNS uuid
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_kb_id uuid;
    v_locale text := CASE WHEN p_locale IN ('ar-EG', 'en-EG') THEN p_locale ELSE 'ar-EG' END;
BEGIN
    SELECT id INTO v_kb_id
    FROM knowledge_bases
    WHERE clinic_id = p_clinic AND name = 'default' AND locale = v_locale;

    IF v_kb_id IS NULL THEN
        INSERT INTO knowledge_bases (clinic_id, name, locale, status)
        VALUES (p_clinic, 'default', v_locale, 'draft')
        RETURNING id INTO v_kb_id;
    END IF;
    RETURN v_kb_id;
END
$$;

CREATE FUNCTION assistant_format_config(p_cfg receptionist_configs)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_approver text;
BEGIN
    IF p_cfg.approved_by IS NOT NULL THEN
        SELECT display_name INTO v_approver FROM users WHERE id = p_cfg.approved_by;
    END IF;
    RETURN jsonb_build_object(
        'id', p_cfg.id,
        'version', p_cfg.version,
        'clinic_id', p_cfg.clinic_id,
        'branch_id', p_cfg.branch_id,
        'revision', p_cfg.revision,
        'languages', to_jsonb(p_cfg.languages),
        'policy', p_cfg.policy,
        'knowledge_base_id', p_cfg.knowledge_base_id,
        'model_key', p_cfg.model_key,
        'handoff_target', p_cfg.handoff_target,
        'enabled', p_cfg.enabled,
        'approved_by', p_cfg.approved_by,
        'approved_by_name', v_approver,
        'updated_at', to_char(p_cfg.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION assistant_format_document(p_doc knowledge_documents)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_kb knowledge_bases%ROWTYPE;
    v_drafter text;
    v_approver text;
    v_chunk_count integer;
    v_branch_labels jsonb;
BEGIN
    SELECT * INTO v_kb FROM knowledge_bases WHERE id = p_doc.knowledge_base_id;
    SELECT display_name INTO v_drafter FROM users WHERE id = p_doc.drafted_by;
    IF p_doc.approved_by IS NOT NULL THEN
        SELECT display_name INTO v_approver FROM users WHERE id = p_doc.approved_by;
    END IF;
    IF p_doc.branch_id IS NOT NULL THEN
        SELECT jsonb_build_object('ar', b.name_ar, 'en', b.name_en)
        INTO v_branch_labels
        FROM branches b WHERE b.id = p_doc.branch_id;
    END IF;
    SELECT count(*)::integer INTO v_chunk_count FROM knowledge_chunks WHERE document_id = p_doc.id;

    RETURN jsonb_build_object(
        'id', p_doc.id,
        'version', p_doc.version,
        'clinic_id', p_doc.clinic_id,
        'knowledge_base_id', p_doc.knowledge_base_id,
        'locale', v_kb.locale,
        'file_id', p_doc.file_id,
        'revision', p_doc.revision,
        'source_key', p_doc.source_key,
        'title', p_doc.title,
        'content', p_doc.content,
        'checksum', p_doc.checksum,
        'drafted_by', p_doc.drafted_by,
        'drafted_by_name', v_drafter,
        'approved_by', p_doc.approved_by,
        'approved_by_name', v_approver,
        'review_note', p_doc.review_note,
        'status', p_doc.status,
        'branch_id', p_doc.branch_id,
        'branch_labels', v_branch_labels,
        'audience', p_doc.audience,
        'valid_from', CASE WHEN p_doc.valid_from IS NOT NULL
            THEN to_char(p_doc.valid_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'expires_at', CASE WHEN p_doc.expires_at IS NOT NULL
            THEN to_char(p_doc.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'published_at', CASE WHEN p_doc.published_at IS NOT NULL
            THEN to_char(p_doc.published_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'scan_findings', p_doc.scan_findings,
        'chunk_count', v_chunk_count,
        'is_active_revision', (p_doc.status = 'published' AND v_kb.active_revision IS NOT NULL AND p_doc.revision <= v_kb.active_revision),
        'updated_at', to_char(p_doc.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION assistant_format_pending(p_act pending_actions)
RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object(
        'id', p_act.id,
        'version', p_act.version,
        'expected_version', p_act.expected_version,
        'clinic_id', p_act.clinic_id,
        'branch_id', p_act.branch_id,
        'conversation_id', p_act.conversation_id,
        'conversation_version', p_act.conversation_version,
        'operation', p_act.operation,
        'appointment_id', p_act.appointment_id,
        'slot_id', p_act.slot_id,
        'payload_digest', p_act.payload_digest,
        'pricing_id', p_act.pricing_id,
        'price_version', p_act.price_version,
        'policy_version', p_act.policy_version,
        'quote', p_act.quote,
        'status', p_act.status,
        'outcome_ref', p_act.outcome_ref,
        'expires_at', to_char(p_act.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'created_at', to_char(p_act.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    )
$$;

CREATE FUNCTION assistant_clinic_fallback_contact(p_clinic uuid, p_branch uuid)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_cfg receptionist_configs%ROWTYPE;
    v_branch branches%ROWTYPE;
    v_clinic clinics%ROWTYPE;
    v_phone text;
BEGIN
    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic;
    SELECT * INTO v_cfg
    FROM receptionist_configs
    WHERE clinic_id = p_clinic AND enabled
      AND (branch_id = p_branch OR branch_id IS NULL)
    ORDER BY (branch_id IS NOT NULL) DESC, revision DESC
    LIMIT 1;

    IF p_branch IS NOT NULL THEN
        SELECT * INTO v_branch FROM branches WHERE clinic_id = p_clinic AND id = p_branch AND status = 'active';
    END IF;
    IF v_branch.id IS NULL THEN
        SELECT * INTO v_branch FROM branches WHERE clinic_id = p_clinic AND status = 'active' ORDER BY created_at ASC LIMIT 1;
    END IF;

    v_phone := coalesce(nullif(btrim(v_cfg.policy->>'fallback_phone'), ''), v_branch.public_phone, '+20200000000');
    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
        'branch_id', v_branch.id,
        'branch_labels', CASE WHEN v_branch.id IS NOT NULL
            THEN jsonb_build_object('ar', v_branch.name_ar, 'en', v_branch.name_en) END,
        'phone', v_phone,
        'handoff_target', coalesce(v_cfg.handoff_target, 'clinic_reception'),
        'support_hours', coalesce(v_cfg.policy->>'support_hours', '09:00-21:00 Africa/Cairo')
    );
END
$$;

-- =============================================================================
-- 4. Runtime SECURITY DEFINER operations (granted to runtime role only)
-- =============================================================================

CREATE FUNCTION assistant_record_denial(
    p_action text, p_resource_type text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'assistant_config_read', 'assistant_config_update', 'assistant_kb_draft',
        'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_conversation_create',
        'assistant_message_send', 'assistant_action_stage', 'assistant_action_decide',
        'assistant_handoff', 'assistant_conversation_delete'
    ) THEN p_action ELSE 'assistant_config_read' END;
    v_resource text := CASE WHEN p_resource_type IN (
        'receptionist_config', 'knowledge_base', 'knowledge_document',
        'conversation', 'pending_action', 'support_ticket'
    ) THEN p_resource_type ELSE 'conversation' END;
    v_reason text := CASE WHEN p_reason IN (
        'unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable',
        'forbidden', 'conflict', 'expired', 'stale_revision', 'throttled', 'mfa_required', 'pending_review'
    ) THEN p_reason ELSE 'validation_error' END;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    INSERT INTO audit_logs (actor_id, request_id, action, resource_type, result, reason_code)
    VALUES (v_actor, p_request, v_action, v_resource, 'deny', v_reason);
END
$$;

CREATE FUNCTION assistant_get_config(p_clinic uuid, p_branch uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_active receptionist_configs%ROWTYPE;
    v_revisions jsonb;
    v_branches jsonb;
    v_clinic clinics%ROWTYPE;
    v_today_cost bigint;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_manage THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF p_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = p_branch AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic;

    SELECT * INTO v_active
    FROM receptionist_configs
    WHERE clinic_id = p_clinic
      AND ((p_branch IS NULL AND branch_id IS NULL) OR branch_id = p_branch)
      AND enabled
    ORDER BY revision DESC
    LIMIT 1;

    IF v_active.id IS NULL THEN
        SELECT * INTO v_active
        FROM receptionist_configs
        WHERE clinic_id = p_clinic
          AND ((p_branch IS NULL AND branch_id IS NULL) OR branch_id = p_branch)
        ORDER BY revision DESC
        LIMIT 1;
    END IF;

    SELECT coalesce(jsonb_agg(assistant_format_config(rc) ORDER BY rc.revision DESC), '[]'::jsonb)
    INTO v_revisions
    FROM receptionist_configs rc
    WHERE rc.clinic_id = p_clinic
      AND (p_branch IS NULL OR rc.branch_id = p_branch OR rc.branch_id IS NULL);

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', b.id, 'code', b.code, 'labels', jsonb_build_object('ar', b.name_ar, 'en', b.name_en),
        'public_phone', b.public_phone, 'tz', b.tz
    ) ORDER BY b.created_at ASC), '[]'::jsonb)
    INTO v_branches
    FROM branches b WHERE b.clinic_id = p_clinic AND b.status = 'active';

    SELECT coalesce(sum(cost_micros), 0)::bigint INTO v_today_cost
    FROM ai_usage
    WHERE clinic_id = p_clinic
      AND (created_at AT TIME ZONE 'Africa/Cairo')::date = (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date;

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_staff.actor_id, p_clinic, p_branch, p_request, 'assistant_config_read', 'receptionist_config', v_active.id, 'allow', 'authorized');

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
        'active', CASE WHEN v_active.id IS NOT NULL THEN assistant_format_config(v_active) END,
        'revisions', v_revisions,
        'branches', v_branches,
        'today_cost_micros', v_today_cost,
        'manual_booking_always_available', true
    );
END
$$;

CREATE FUNCTION assistant_upsert_config(p_clinic uuid, p_input jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_branch uuid := nullif(p_input->>'branch_id', '')::uuid;
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_expected_rev integer := nullif(p_input->>'expected_revision', '')::int;
    v_existing idempotency_keys%ROWTYPE;
    v_latest receptionist_configs%ROWTYPE;
    v_next_rev integer;
    v_kb_id uuid;
    v_langs text[];
    v_enabled boolean := coalesce((p_input->>'enabled')::boolean, false);
    v_model text := coalesce(nullif(btrim(p_input->>'model_key'), ''), 'deterministic-only');
    v_target text := btrim(coalesce(p_input->>'handoff_target', ''));
    v_policy jsonb := coalesce(p_input->'policy', '{}'::jsonb);
    v_created receptionist_configs%ROWTYPE;
    v_out jsonb;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_manage THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = v_branch AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_existing
    FROM idempotency_keys
    WHERE clinic_id = p_clinic AND actor_id = v_staff.actor_id
      AND operation = 'assistant_config_update' AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN v_existing.result || jsonb_build_object('replayed', true);
    END IF;

    SELECT array_agg(val::text) INTO v_langs
    FROM jsonb_array_elements_text(coalesce(p_input->'languages', '["ar-EG","en-EG"]'::jsonb)) val;
    IF v_langs IS NULL OR array_length(v_langs, 1) IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_latest
    FROM receptionist_configs
    WHERE clinic_id = p_clinic
      AND ((v_branch IS NULL AND branch_id IS NULL) OR branch_id = v_branch)
    ORDER BY revision DESC
    LIMIT 1
    FOR UPDATE;

    IF v_expected_rev IS NOT NULL AND coalesce(v_latest.revision, 0) <> v_expected_rev THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    v_next_rev := coalesce(v_latest.revision, 0) + 1;
    v_kb_id := assistant_ensure_kb(p_clinic, v_langs[1]);

    UPDATE receptionist_configs
    SET enabled = false, updated_at = clock_timestamp(), version = version + 1
    WHERE clinic_id = p_clinic
      AND ((v_branch IS NULL AND branch_id IS NULL) OR branch_id = v_branch)
      AND enabled;

    INSERT INTO receptionist_configs (
        clinic_id, branch_id, revision, languages, policy,
        knowledge_base_id, model_key, handoff_target, enabled, approved_by
    ) VALUES (
        p_clinic, v_branch, v_next_rev, v_langs, v_policy,
        v_kb_id, v_model, v_target, v_enabled, v_staff.actor_id
    ) RETURNING * INTO v_created;

    v_out := jsonb_build_object(
        'config', assistant_format_config(v_created),
        'manual_booking_always_available', true,
        'replayed', false
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, v_branch, v_staff.actor_id, 'assistant_config_update', v_key_digest, v_req_digest,
        v_created.id, 200, v_out, clock_timestamp() + interval '48 hours'
    );

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_staff.actor_id, p_clinic, v_branch, p_request, 'assistant_config_update', 'receptionist_config', v_created.id, 'allow', 'authorized');

    RETURN v_out;
END
$$;

CREATE FUNCTION assistant_list_knowledge(
    p_clinic uuid, p_branch uuid, p_status text, p_locale text, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_docs jsonb;
    v_bases jsonb;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_draft THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF p_status IS NOT NULL AND p_status NOT IN ('draft', 'published', 'withdrawn', 'rejected') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF p_locale IS NOT NULL AND p_locale NOT IN ('ar-EG', 'en-EG') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', kb.id, 'name', kb.name, 'locale', kb.locale,
        'active_revision', kb.active_revision, 'status', kb.status,
        'published_at', CASE WHEN kb.published_at IS NOT NULL
            THEN to_char(kb.published_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
    ) ORDER BY kb.locale ASC), '[]'::jsonb)
    INTO v_bases
    FROM knowledge_bases kb WHERE kb.clinic_id = p_clinic;

    SELECT coalesce(jsonb_agg(assistant_format_document(d) ORDER BY d.created_at DESC, d.revision DESC), '[]'::jsonb)
    INTO v_docs
    FROM knowledge_documents d
    JOIN knowledge_bases kb ON kb.id = d.knowledge_base_id
    WHERE d.clinic_id = p_clinic
      AND (p_branch IS NULL OR d.branch_id = p_branch OR d.branch_id IS NULL)
      AND (p_status IS NULL OR d.status = p_status)
      AND (p_locale IS NULL OR kb.locale = p_locale);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'can_publish', v_staff.can_manage,
        'actor_id', v_staff.actor_id,
        'knowledge_bases', v_bases,
        'documents', v_docs
    );
END
$$;

CREATE FUNCTION assistant_draft_knowledge(p_clinic uuid, p_input jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_locale text := coalesce(p_input->>'locale', 'ar-EG');
    v_branch uuid := nullif(p_input->>'branch_id', '')::uuid;
    v_file_id uuid := nullif(p_input->>'file_id', '')::uuid;
    v_kb_id uuid;
    v_next_rev integer;
    v_doc knowledge_documents%ROWTYPE;
    v_status text := coalesce(nullif(p_input->>'status', ''), 'draft');
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_draft THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = v_branch AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_status NOT IN ('draft', 'rejected') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    v_kb_id := assistant_ensure_kb(p_clinic, v_locale);
    SELECT coalesce(max(revision), 0) + 1 INTO v_next_rev
    FROM knowledge_documents
    WHERE knowledge_base_id = v_kb_id AND source_key = p_input->>'source_key';

    INSERT INTO knowledge_documents (
        clinic_id, knowledge_base_id, file_id, revision, source_key, title,
        content, checksum, drafted_by, status, branch_id, audience,
        valid_from, expires_at, scan_findings
    ) VALUES (
        p_clinic, v_kb_id, v_file_id, v_next_rev,
        p_input->>'source_key',
        btrim(p_input->>'title'),
        btrim(p_input->>'content'),
        p_input->>'checksum',
        v_staff.actor_id,
        v_status,
        v_branch,
        coalesce(nullif(p_input->>'audience', ''), 'patient'),
        nullif(p_input->>'valid_from', '')::timestamptz,
        nullif(p_input->>'expires_at', '')::timestamptz,
        coalesce(p_input->'scan_findings', '[]'::jsonb)
    ) RETURNING * INTO v_doc;

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_staff.actor_id, p_clinic, v_branch, p_request, 'assistant_kb_draft', 'knowledge_document', v_doc.id, 'allow', 'authorized');

    RETURN jsonb_build_object('document', assistant_format_document(v_doc));
END
$$;

CREATE FUNCTION assistant_publish_knowledge(
    p_clinic uuid, p_doc_id uuid, p_input jsonb, p_chunks jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_doc knowledge_documents%ROWTYPE;
    v_kb knowledge_bases%ROWTYPE;
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_expected_ver integer := (p_input->>'expected_version')::int;
    v_existing idempotency_keys%ROWTYPE;
    v_chunk jsonb;
    v_emb double precision[];
    v_max_rev integer;
    v_out jsonb;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_manage THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_existing
    FROM idempotency_keys
    WHERE clinic_id = p_clinic AND actor_id = v_staff.actor_id
      AND operation = 'assistant_kb_publish' AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN v_existing.result || jsonb_build_object('replayed', true);
    END IF;

    SELECT * INTO v_doc FROM knowledge_documents
    WHERE clinic_id = p_clinic AND id = p_doc_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_doc.version <> v_expected_ver THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_doc.drafted_by = v_staff.actor_id THEN
        RAISE EXCEPTION 'self_approval_forbidden';
    END IF;
    IF v_doc.status NOT IN ('draft') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    -- Withdraw any previously published revision of the same source_key inside this KB
    DELETE FROM knowledge_chunks kc
    USING knowledge_documents old_d
    WHERE kc.document_id = old_d.id
      AND old_d.knowledge_base_id = v_doc.knowledge_base_id
      AND old_d.source_key = v_doc.source_key
      AND old_d.id <> v_doc.id
      AND old_d.status = 'published';

    UPDATE knowledge_documents
    SET status = 'withdrawn', updated_at = clock_timestamp(), version = version + 1
    WHERE knowledge_base_id = v_doc.knowledge_base_id
      AND source_key = v_doc.source_key
      AND id <> v_doc.id
      AND status = 'published';

    UPDATE knowledge_documents
    SET status = 'published',
        approved_by = v_staff.actor_id,
        review_note = btrim(p_input->>'review_note'),
        published_at = clock_timestamp(),
        scan_findings = '[]'::jsonb,
        updated_at = clock_timestamp(),
        version = version + 1
    WHERE id = v_doc.id
    RETURNING * INTO v_doc;

    DELETE FROM knowledge_chunks WHERE document_id = v_doc.id;
    FOR v_chunk IN SELECT * FROM jsonb_array_elements(p_chunks)
    LOOP
        IF v_chunk ? 'embedding' AND jsonb_typeof(v_chunk->'embedding') = 'array' THEN
            SELECT array_agg(elem::double precision) INTO v_emb
            FROM jsonb_array_elements_text(v_chunk->'embedding') elem;
        ELSE
            v_emb := NULL;
        END IF;

        INSERT INTO knowledge_chunks (
            clinic_id, document_id, ordinal, body, model_key,
            embedding, chunker_version, source_digest
        ) VALUES (
            p_clinic, v_doc.id, (v_chunk->>'ordinal')::int,
            v_chunk->>'body',
            coalesce(nullif(v_chunk->>'model_key', ''), 'lexical-only'),
            v_emb,
            coalesce(nullif(v_chunk->>'chunker_version', ''), 'v1'),
            v_doc.checksum
        );
    END LOOP;

    SELECT max(revision) INTO v_max_rev
    FROM knowledge_documents
    WHERE knowledge_base_id = v_doc.knowledge_base_id AND status = 'published';

    UPDATE knowledge_bases
    SET active_revision = greatest(coalesce(active_revision, 0), v_doc.revision, coalesce(v_max_rev, v_doc.revision)),
        status = 'published',
        published_at = clock_timestamp(),
        updated_at = clock_timestamp(),
        version = version + 1
    WHERE id = v_doc.knowledge_base_id
    RETURNING * INTO v_kb;

    v_out := jsonb_build_object(
        'document', assistant_format_document(v_doc),
        'knowledge_base', jsonb_build_object(
            'id', v_kb.id, 'locale', v_kb.locale,
            'active_revision', v_kb.active_revision, 'status', v_kb.status
        ),
        'replayed', false
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, v_doc.branch_id, v_staff.actor_id, 'assistant_kb_publish', v_key_digest, v_req_digest,
        v_doc.id, 200, v_out, clock_timestamp() + interval '48 hours'
    );

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_staff.actor_id, p_clinic, v_doc.branch_id, p_request, 'assistant_kb_publish', 'knowledge_document', v_doc.id, 'allow', 'authorized');

    RETURN v_out;
END
$$;

CREATE FUNCTION assistant_withdraw_knowledge(
    p_clinic uuid, p_doc_id uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_doc knowledge_documents%ROWTYPE;
    v_kb knowledge_bases%ROWTYPE;
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_expected_ver integer := (p_input->>'expected_version')::int;
    v_existing idempotency_keys%ROWTYPE;
    v_purged integer;
    v_remaining_rev integer;
    v_out jsonb;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_manage THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_existing
    FROM idempotency_keys
    WHERE clinic_id = p_clinic AND actor_id = v_staff.actor_id
      AND operation = 'assistant_kb_withdraw' AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN v_existing.result || jsonb_build_object('replayed', true);
    END IF;

    SELECT * INTO v_doc FROM knowledge_documents
    WHERE clinic_id = p_clinic AND id = p_doc_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_doc.version <> v_expected_ver THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_doc.status = 'withdrawn' THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    DELETE FROM knowledge_chunks WHERE document_id = v_doc.id;
    GET DIAGNOSTICS v_purged = ROW_COUNT;

    UPDATE knowledge_documents
    SET status = 'withdrawn',
        review_note = btrim(p_input->>'reason'),
        updated_at = clock_timestamp(),
        version = version + 1
    WHERE id = v_doc.id
    RETURNING * INTO v_doc;

    SELECT max(revision) INTO v_remaining_rev
    FROM knowledge_documents
    WHERE knowledge_base_id = v_doc.knowledge_base_id AND status = 'published';

    UPDATE knowledge_bases
    SET active_revision = v_remaining_rev,
        status = CASE WHEN v_remaining_rev IS NULL THEN 'withdrawn' ELSE 'published' END,
        updated_at = clock_timestamp(),
        version = version + 1
    WHERE id = v_doc.knowledge_base_id
    RETURNING * INTO v_kb;

    v_out := jsonb_build_object(
        'document', assistant_format_document(v_doc),
        'purged_chunks', v_purged,
        'knowledge_base', jsonb_build_object(
            'id', v_kb.id, 'locale', v_kb.locale,
            'active_revision', v_kb.active_revision, 'status', v_kb.status
        ),
        'replayed', false
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, v_doc.branch_id, v_staff.actor_id, 'assistant_kb_withdraw', v_key_digest, v_req_digest,
        v_doc.id, 200, v_out, clock_timestamp() + interval '48 hours'
    );

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_staff.actor_id, p_clinic, v_doc.branch_id, p_request, 'assistant_kb_withdraw', 'knowledge_document', v_doc.id, 'allow', 'authorized');

    RETURN v_out;
END
$$;

CREATE FUNCTION assistant_search_chunks(
    p_clinic uuid,
    p_branch uuid,
    p_locale text,
    p_audience text,
    p_query text,
    p_limit integer
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 20), 50));
    v_items jsonb;
BEGIN
    SELECT i.actor_id INTO v_actor
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > v_now AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active';
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF NOT EXISTS (SELECT FROM clinics c WHERE c.id = p_clinic AND c.status = 'active') THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Filter scope, branch, audience, locale, published state, validity window and active KB revision BEFORE scoring.
    SELECT coalesce(jsonb_agg(row_obj ORDER BY branch_match DESC, ts_rank_score DESC, rev DESC, ord ASC), '[]'::jsonb)
    INTO v_items
    FROM (
        SELECT
            jsonb_build_object(
                'chunk_id', kc.id,
                'document_id', kd.id,
                'source_key', kd.source_key,
                'title', kd.title,
                'revision', kd.revision,
                'locale', kb.locale,
                'branch_id', kd.branch_id,
                'ordinal', kc.ordinal,
                'body', kc.body,
                'model_key', kc.model_key,
                'embedding', CASE WHEN kc.embedding IS NOT NULL THEN to_jsonb(kc.embedding) END,
                'published_at', to_char(kd.published_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'ts_rank', ts_rank_cd(kc.search_tsv, plainto_tsquery('simple', coalesce(p_query, '')))
            ) AS row_obj,
            CASE WHEN p_branch IS NOT NULL AND kd.branch_id = p_branch THEN 1 ELSE 0 END AS branch_match,
            ts_rank_cd(kc.search_tsv, plainto_tsquery('simple', coalesce(p_query, ''))) AS ts_rank_score,
            kd.revision AS rev,
            kc.ordinal AS ord
        FROM knowledge_chunks kc
        JOIN knowledge_documents kd ON (kd.clinic_id, kd.id) = (kc.clinic_id, kc.document_id)
        JOIN knowledge_bases kb ON (kb.clinic_id, kb.id) = (kd.clinic_id, kd.knowledge_base_id)
        WHERE kc.clinic_id = p_clinic
          AND kd.status = 'published'
          AND kb.status = 'published'
          AND kb.active_revision IS NOT NULL
          AND kd.revision <= kb.active_revision
          AND (p_locale IS NULL OR kb.locale = p_locale)
          AND (p_audience IS NULL OR kd.audience IN (p_audience, 'public'))
          AND (kd.branch_id IS NULL OR (p_branch IS NOT NULL AND kd.branch_id = p_branch))
          AND (kd.valid_from IS NULL OR kd.valid_from <= v_now)
          AND (kd.expires_at IS NULL OR kd.expires_at > v_now)
        LIMIT v_limit
    ) sub;

    RETURN jsonb_build_object('clinic_id', p_clinic, 'items', v_items);
END
$$;

CREATE FUNCTION assistant_list_conversations(p_clinic uuid, p_limit integer, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_limit integer := greatest(1, least(coalesce(p_limit, 25), 50));
    v_items jsonb;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', c.id,
        'version', c.version,
        'clinic_id', c.clinic_id,
        'clinic_labels', jsonb_build_object('ar', cl.name_ar, 'en', cl.name_en),
        'branch_id', c.branch_id,
        'branch_labels', CASE WHEN br.id IS NOT NULL THEN jsonb_build_object('ar', br.name_ar, 'en', br.name_en) END,
        'locale', c.locale,
        'title', c.title,
        'status', c.status,
        'last_active_at', to_char(c.last_active_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'closed_at', CASE WHEN c.closed_at IS NOT NULL
            THEN to_char(c.closed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'message_count', (SELECT count(*)::int FROM messages m WHERE m.conversation_id = c.id),
        'has_pending_action', EXISTS (
            SELECT FROM pending_actions pa
            WHERE pa.conversation_id = c.id AND pa.status = 'pending' AND pa.expires_at > clock_timestamp()
        )
    ) ORDER BY c.last_active_at DESC, c.id DESC), '[]'::jsonb)
    INTO v_items
    FROM (
        SELECT * FROM conversations
        WHERE user_id = v_pat.actor_id
          AND (p_clinic IS NULL OR clinic_id = p_clinic)
        ORDER BY last_active_at DESC, id DESC
        LIMIT v_limit
    ) c
    JOIN clinics cl ON cl.id = c.clinic_id
    LEFT JOIN branches br ON br.id = c.branch_id;

    RETURN jsonb_build_object('items', v_items);
END
$$;

CREATE FUNCTION assistant_create_conversation(p_clinic uuid, p_input jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_now timestamptz := clock_timestamp();
    v_branch uuid := nullif(p_input->>'branch_id', '')::uuid;
    v_locale text := coalesce(nullif(p_input->>'locale', ''), 'ar-EG');
    v_title text := left(btrim(coalesce(p_input->>'title', '')), 160);
    v_clinic clinics%ROWTYPE;
    v_conv conversations%ROWTYPE;
    v_invalidated integer;
    v_branches jsonb;
    v_cfg receptionist_configs%ROWTYPE;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();
    IF v_locale NOT IN ('ar-EG', 'en-EG') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Require a published active clinic for its receptionist.
    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic AND status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    BEGIN
        PERFORM directory_public_preview(p_clinic, v_locale, v_now);
    EXCEPTION WHEN raise_exception THEN
        RAISE EXCEPTION 'not_found';
    END;

    IF v_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = v_branch AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Clinic-switch isolation: invalidate any unexpired pending proposals and drafts from other clinics!
    UPDATE pending_actions pa
    SET status = 'cancelled',
        outcome_ref = 'invalidated_clinic_switch',
        updated_at = v_now,
        version = version + 1
    WHERE pa.actor_id = v_pat.actor_id
      AND pa.clinic_id <> p_clinic
      AND pa.status = 'pending';
    GET DIAGNOSTICS v_invalidated = ROW_COUNT;

    UPDATE conversations
    SET draft = '{}'::jsonb,
        draft_expires_at = NULL,
        updated_at = v_now,
        version = version + 1
    WHERE user_id = v_pat.actor_id
      AND clinic_id <> p_clinic
      AND status = 'active';

    INSERT INTO conversations (
        clinic_id, branch_id, user_id, patient_id, locale, title,
        status, last_active_at, draft, draft_expires_at
    ) VALUES (
        p_clinic, v_branch, v_pat.actor_id, v_pat.patient_id, v_locale,
        CASE WHEN v_title <> '' THEN v_title
             WHEN v_locale = 'ar-EG' THEN v_clinic.name_ar
             ELSE v_clinic.name_en END,
        'active', v_now, '{}'::jsonb, v_now + interval '30 minutes'
    ) RETURNING * INTO v_conv;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', b.id, 'code', b.code,
        'labels', jsonb_build_object('ar', b.name_ar, 'en', b.name_en),
        'public_phone', b.public_phone, 'tz', b.tz
    ) ORDER BY b.created_at ASC), '[]'::jsonb)
    INTO v_branches
    FROM branches b WHERE b.clinic_id = p_clinic AND b.status = 'active';

    SELECT * INTO v_cfg
    FROM receptionist_configs
    WHERE clinic_id = p_clinic AND enabled
      AND (branch_id = v_branch OR branch_id IS NULL)
    ORDER BY (branch_id IS NOT NULL) DESC, revision DESC
    LIMIT 1;

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_pat.actor_id, p_clinic, v_branch, p_request, 'assistant_conversation_create', 'conversation', v_conv.id, 'allow', 'authorized');

    RETURN jsonb_build_object(
        'conversation', jsonb_build_object(
            'id', v_conv.id,
            'version', v_conv.version,
            'clinic_id', v_conv.clinic_id,
            'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
            'branch_id', v_conv.branch_id,
            'locale', v_conv.locale,
            'title', v_conv.title,
            'status', v_conv.status,
            'last_active_at', to_char(v_conv.last_active_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ),
        'invalidated_prior_proposals', v_invalidated,
        'branches', v_branches,
        'fallback_contact', assistant_clinic_fallback_contact(p_clinic, v_branch),
        'receptionist_enabled', (v_cfg.id IS NOT NULL AND v_cfg.enabled),
        'proposals_enabled', coalesce((v_cfg.policy->>'proposals_enabled')::boolean, true),
        'messages', '[]'::jsonb,
        'pending_action', NULL
    );
END
$$;

CREATE FUNCTION assistant_get_conversation(p_clinic uuid, p_conv_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_now timestamptz := clock_timestamp();
    v_conv conversations%ROWTYPE;
    v_clinic clinics%ROWTYPE;
    v_msgs jsonb;
    v_pending pending_actions%ROWTYPE;
    v_branches jsonb;
    v_cfg receptionist_configs%ROWTYPE;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();

    SELECT * INTO v_conv FROM conversations
    WHERE clinic_id = p_clinic AND id = p_conv_id AND user_id = v_pat.actor_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Auto-expire any pending actions past expiry or whose session was revoked.
    UPDATE pending_actions pa
    SET status = 'expired',
        outcome_ref = 'expired',
        updated_at = v_now,
        version = version + 1
    WHERE pa.conversation_id = v_conv.id
      AND pa.status = 'pending'
      AND (
          pa.expires_at <= v_now
          OR NOT EXISTS (
              SELECT FROM sessions s
              WHERE s.id = pa.session_id AND s.revoked_at IS NULL AND s.expires_at > v_now
          )
      );

    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', m.id,
        'sequence', m.sequence,
        'role', m.role,
        'body', m.body,
        'client_ref', m.client_ref,
        'source_refs', m.source_refs,
        'created_at', to_char(m.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY m.sequence ASC), '[]'::jsonb)
    INTO v_msgs
    FROM messages m WHERE m.conversation_id = v_conv.id;

    SELECT * INTO v_pending
    FROM pending_actions
    WHERE conversation_id = v_conv.id AND status = 'pending'
    ORDER BY created_at DESC LIMIT 1;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', b.id, 'code', b.code,
        'labels', jsonb_build_object('ar', b.name_ar, 'en', b.name_en),
        'public_phone', b.public_phone, 'tz', b.tz
    ) ORDER BY b.created_at ASC), '[]'::jsonb)
    INTO v_branches
    FROM branches b WHERE b.clinic_id = p_clinic AND b.status = 'active';

    SELECT * INTO v_cfg
    FROM receptionist_configs
    WHERE clinic_id = p_clinic AND enabled
      AND (branch_id = v_conv.branch_id OR branch_id IS NULL)
    ORDER BY (branch_id IS NOT NULL) DESC, revision DESC
    LIMIT 1;

    RETURN jsonb_build_object(
        'conversation', jsonb_build_object(
            'id', v_conv.id,
            'version', v_conv.version,
            'clinic_id', v_conv.clinic_id,
            'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
            'branch_id', v_conv.branch_id,
            'locale', v_conv.locale,
            'title', v_conv.title,
            'status', v_conv.status,
            'draft', CASE WHEN v_conv.draft_expires_at IS NULL OR v_conv.draft_expires_at > v_now THEN v_conv.draft ELSE '{}'::jsonb END,
            'last_active_at', to_char(v_conv.last_active_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ),
        'messages', v_msgs,
        'pending_action', CASE WHEN v_pending.id IS NOT NULL THEN assistant_format_pending(v_pending) END,
        'branches', v_branches,
        'fallback_contact', assistant_clinic_fallback_contact(p_clinic, v_conv.branch_id),
        'receptionist_enabled', (v_cfg.id IS NOT NULL AND v_cfg.enabled),
        'proposals_enabled', coalesce((v_cfg.policy->>'proposals_enabled')::boolean, true)
    );
END
$$;

CREATE FUNCTION assistant_delete_conversation(p_clinic uuid, p_conv_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_conv conversations%ROWTYPE;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();

    SELECT * INTO v_conv FROM conversations
    WHERE clinic_id = p_clinic AND id = p_conv_id AND user_id = v_pat.actor_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Detach any support tickets referencing this conversation before deleting the transcript.
    UPDATE support_tickets SET conversation_id = NULL WHERE conversation_id = v_conv.id;

    DELETE FROM conversations WHERE id = v_conv.id;

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_pat.actor_id, p_clinic, v_conv.branch_id, p_request, 'assistant_conversation_delete', 'conversation', v_conv.id, 'allow', 'authorized');

    RETURN jsonb_build_object('deleted', true, 'conversation_id', v_conv.id);
END
$$;

CREATE FUNCTION assistant_clinic_context(
    p_clinic uuid, p_branch uuid, p_conv_id uuid, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_session uuid;
    v_session_expires timestamptz;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_clinic clinics%ROWTYPE;
    v_conv conversations%ROWTYPE;
    v_pending pending_actions%ROWTYPE;
    v_cfg receptionist_configs%ROWTYPE;
    v_visible jsonb;
    v_branches jsonb;
    v_offerings jsonb;
    v_slots jsonb;
    v_visits jsonb := '[]'::jsonb;
    v_recent_msgs jsonb := '[]'::jsonb;
    v_effective_branch uuid := p_branch;
BEGIN
    SELECT i.actor_id, i.audience, i.session_id, s.expires_at
    INTO v_actor, v_audience, v_session, v_session_expires
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > v_now AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;

    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic AND status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_audience = 'patient' THEN
        SELECT p.id INTO v_patient FROM patients p WHERE p.user_id = v_actor AND p.status = 'active';
        IF v_patient IS NULL THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        IF p_conv_id IS NOT NULL THEN
            SELECT * INTO v_conv FROM conversations
            WHERE clinic_id = p_clinic AND id = p_conv_id AND user_id = v_actor;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'not_found';
            END IF;
            IF v_effective_branch IS NULL THEN
                v_effective_branch := v_conv.branch_id;
            END IF;
            -- Expire stale pending actions first
            UPDATE pending_actions pa
            SET status = 'expired', outcome_ref = 'expired', updated_at = v_now, version = version + 1
            WHERE pa.conversation_id = v_conv.id AND pa.status = 'pending'
              AND (pa.expires_at <= v_now OR NOT EXISTS (
                  SELECT FROM sessions s WHERE s.id = pa.session_id AND s.revoked_at IS NULL AND s.expires_at > v_now
              ));

            SELECT * INTO v_pending FROM pending_actions
            WHERE conversation_id = v_conv.id AND status = 'pending'
            ORDER BY created_at DESC LIMIT 1;

            SELECT coalesce(jsonb_agg(jsonb_build_object(
                'role', sub.role, 'body', sub.body, 'sequence', sub.sequence
            ) ORDER BY sub.sequence ASC), '[]'::jsonb)
            INTO v_recent_msgs
            FROM (
                SELECT role, body, sequence FROM messages
                WHERE conversation_id = v_conv.id
                ORDER BY sequence DESC LIMIT 4
            ) sub;
        END IF;

        -- Patient's own upcoming confirmed/held visits in THIS clinic only
        SELECT coalesce(jsonb_agg(booking_format_receipt(a) ORDER BY a.starts_at ASC), '[]'::jsonb)
        INTO v_visits
        FROM appointments a
        WHERE a.clinic_id = p_clinic
          AND a.patient_id = v_patient
          AND a.status IN ('confirmed', 'held')
          AND a.starts_at > v_now;
    ELSIF v_audience = 'staff' THEN
        PERFORM assistant_resolve_staff(p_clinic);
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    BEGIN
        v_visible := directory_public_preview(p_clinic, 'en-EG', v_now);
    EXCEPTION WHEN raise_exception THEN
        v_visible := NULL;
    END;

    SELECT * INTO v_cfg
    FROM receptionist_configs
    WHERE clinic_id = p_clinic AND enabled
      AND (branch_id = v_effective_branch OR branch_id IS NULL)
    ORDER BY (branch_id IS NOT NULL) DESC, revision DESC
    LIMIT 1;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', b.id, 'code', b.code,
        'name_ar', b.name_ar, 'name_en', b.name_en,
        'public_phone', b.public_phone, 'tz', b.tz
    ) ORDER BY b.created_at ASC), '[]'::jsonb)
    INTO v_branches
    FROM branches b WHERE b.clinic_id = p_clinic AND b.status = 'active';

    -- Active clinic offerings (doctor + branch + service + effective EGP pricing)
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'branch_id', b.id,
        'branch_name_ar', b.name_ar,
        'branch_name_en', b.name_en,
        'branch_code', b.code,
        'doctor_id', d.id,
        'doctor_name_ar', d.name_ar,
        'doctor_name_en', d.name_en,
        'service_id', s.id,
        'service_labels', s.labels,
        'minutes', s.minutes,
        'pricing_id', pr.id,
        'price_version', pr.version,
        'amount_minor', pr.amount_minor,
        'currency', trim(pr.currency),
        'policy_version', coalesce((v_visible->>'policy_version')::int, 1)
    ) ORDER BY pr.amount_minor ASC, d.name_en ASC, b.name_en ASC), '[]'::jsonb)
    INTO v_offerings
    FROM branches b
    JOIN doctor_branches db ON (db.clinic_id, db.branch_id) = (b.clinic_id, b.id) AND db.status = 'active'
    JOIN doctors d ON d.id = db.doctor_id AND d.status = 'verified'
    JOIN services s ON s.doctor_branch_id = db.id AND s.active
    JOIN LATERAL (
        SELECT p.* FROM pricing p
        WHERE p.service_id = s.id AND (p.clinic_id, p.branch_id) = (b.clinic_id, b.id)
          AND p.valid_from <= v_now
          AND (p.valid_until IS NULL OR p.valid_until > v_now)
        ORDER BY p.valid_from DESC LIMIT 1
    ) pr ON true
    WHERE b.clinic_id = p_clinic AND b.status = 'active'
      AND (v_effective_branch IS NULL OR b.id = v_effective_branch);

    -- Live available appointment slots for next 14 days, EXCLUDING globally busy doctor intervals
    -- across ALL clinics (never disclosing foreign clinic/patient reasons - E02!) and emergency closures (E08!)
    SELECT coalesce(jsonb_agg(slot_obj ORDER BY starts_at_val ASC, amount_minor_val ASC), '[]'::jsonb)
    INTO v_slots
    FROM (
        SELECT
            jsonb_build_object(
                'id', sl.id,
                'slot_version', sl.schedule_revision,
                'clinic_id', sl.clinic_id,
                'branch_id', sl.branch_id,
                'branch_name_ar', b.name_ar,
                'branch_name_en', b.name_en,
                'doctor_id', sl.doctor_id,
                'doctor_name_ar', d.name_ar,
                'doctor_name_en', d.name_en,
                'service_id', sl.service_id,
                'service_labels', sv.labels,
                'starts_at', to_char(sl.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'ends_at', to_char(sl.ends_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'local_day', to_char((sl.starts_at AT TIME ZONE 'Africa/Cairo')::date, 'YYYY-MM-DD'),
                'local_time', to_char(sl.starts_at AT TIME ZONE 'Africa/Cairo', 'HH24:MI'),
                'tz', sl.tz,
                'pricing_id', pr.id,
                'price_version', pr.version,
                'amount_minor', pr.amount_minor,
                'currency', trim(pr.currency),
                'policy_version', coalesce((v_visible->>'policy_version')::int, 1)
            ) AS slot_obj,
            sl.starts_at AS starts_at_val,
            pr.amount_minor AS amount_minor_val
        FROM appointment_slots sl
        JOIN branches b ON (b.clinic_id, b.id) = (sl.clinic_id, sl.branch_id) AND b.status = 'active'
        JOIN doctor_branches db ON db.id = sl.doctor_branch_id AND db.status = 'active'
        JOIN doctors d ON d.id = sl.doctor_id AND d.status = 'verified'
        JOIN services sv ON sv.id = sl.service_id AND sv.active
        JOIN LATERAL (
            SELECT p.* FROM pricing p
            WHERE p.service_id = sl.service_id AND (p.clinic_id, p.branch_id) = (sl.clinic_id, sl.branch_id)
              AND p.valid_from <= sl.starts_at
              AND (p.valid_until IS NULL OR p.valid_until > sl.starts_at)
            ORDER BY p.valid_from DESC LIMIT 1
        ) pr ON true
        WHERE sl.clinic_id = p_clinic
          AND sl.status = 'open'
          AND sl.starts_at > v_now
          AND sl.starts_at <= v_now + interval '14 days'
          AND (v_effective_branch IS NULL OR sl.branch_id = v_effective_branch)
          AND NOT EXISTS (
              SELECT FROM appointments busy
              WHERE busy.doctor_id = sl.doctor_id
                AND busy.status IN ('held', 'confirmed', 'checked_in', 'in_service')
                AND (busy.status <> 'held' OR busy.hold_expires_at > v_now)
                AND tstzrange(busy.busy_from, busy.busy_until, '[)') && tstzrange(sl.busy_from, sl.busy_until, '[)')
          )
          AND NOT EXISTS (
              SELECT FROM schedule_exceptions ex
              WHERE ex.branch_id = sl.branch_id
                AND ex.kind IN ('closure', 'emergency')
                AND ex.reopened_at IS NULL
                AND (ex.doctor_branch_id IS NULL OR ex.doctor_branch_id = sl.doctor_branch_id)
                AND tstzrange(ex.starts_at, ex.ends_at, '[)') && tstzrange(sl.busy_from, sl.busy_until, '[)')
          )
        ORDER BY sl.starts_at ASC
        LIMIT 80
    ) sub;

    RETURN jsonb_build_object(
        'clinic', jsonb_build_object(
            'id', v_clinic.id, 'name_ar', v_clinic.name_ar, 'name_en', v_clinic.name_en,
            'policy_version', coalesce((v_visible->>'policy_version')::int, 1)
        ),
        'actor_id', v_actor,
        'session_id', v_session,
        'session_expires_at', to_char(v_session_expires AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'patient_id', v_patient,
        'conversation', CASE WHEN v_conv.id IS NOT NULL THEN jsonb_build_object(
            'id', v_conv.id, 'version', v_conv.version, 'branch_id', v_conv.branch_id,
            'locale', v_conv.locale, 'status', v_conv.status,
            'draft', CASE WHEN v_conv.draft_expires_at IS NULL OR v_conv.draft_expires_at > v_now THEN v_conv.draft ELSE '{}'::jsonb END
        ) END,
        'pending_action', CASE WHEN v_pending.id IS NOT NULL THEN assistant_format_pending(v_pending) END,
        'config', CASE WHEN v_cfg.id IS NOT NULL THEN assistant_format_config(v_cfg) END,
        'fallback_contact', assistant_clinic_fallback_contact(p_clinic, v_effective_branch),
        'branches', v_branches,
        'offerings', v_offerings,
        'slots', v_slots,
        'visits', v_visits,
        'recent_messages', v_recent_msgs
    );
END
$$;

CREATE FUNCTION assistant_commit_turn(
    p_clinic uuid, p_conv_id uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_now timestamptz := clock_timestamp();
    v_conv conversations%ROWTYPE;
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_expected_ver integer := (p_input->>'expected_version')::int;
    v_existing idempotency_keys%ROWTYPE;
    v_client_ref text := nullif(p_input->>'client_ref', '');
    v_seq integer;
    v_user_msg messages%ROWTYPE;
    v_asst_msg messages%ROWTYPE;
    v_new_branch uuid := nullif(p_input->>'branch_id', '')::uuid;
    v_new_locale text := coalesce(nullif(p_input->>'locale', ''), 'ar-EG');
    v_cancel_pending boolean := coalesce((p_input->>'cancel_pending')::boolean, false);
    v_cancel_reason text := coalesce(nullif(p_input->>'cancel_reason', ''), 'invalidated');
    v_stage jsonb := p_input->'stage_action';
    v_pending pending_actions%ROWTYPE;
    v_expires timestamptz;
    v_out jsonb;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();

    SELECT * INTO v_existing
    FROM idempotency_keys
    WHERE clinic_id = p_clinic AND actor_id = v_pat.actor_id
      AND operation = 'assistant_message' AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN v_existing.result || jsonb_build_object('replayed', true);
    END IF;

    SELECT * INTO v_conv FROM conversations
    WHERE clinic_id = p_clinic AND id = p_conv_id AND user_id = v_pat.actor_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_conv.version <> v_expected_ver THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    IF v_client_ref IS NOT NULL AND EXISTS (
        SELECT FROM messages WHERE conversation_id = v_conv.id AND client_ref = v_client_ref
    ) THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF v_new_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = v_new_branch AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Expire stale pending actions
    UPDATE pending_actions pa
    SET status = 'expired', outcome_ref = 'expired', updated_at = v_now, version = version + 1
    WHERE pa.conversation_id = v_conv.id AND pa.status = 'pending' AND pa.expires_at <= v_now;

    IF v_cancel_pending THEN
        UPDATE pending_actions
        SET status = 'cancelled', outcome_ref = left(v_cancel_reason, 128), updated_at = v_now, version = version + 1
        WHERE conversation_id = v_conv.id AND status = 'pending';
    END IF;

    SELECT coalesce(max(sequence), 0) INTO v_seq FROM messages WHERE conversation_id = v_conv.id;

    INSERT INTO messages (clinic_id, conversation_id, sequence, role, body, client_ref, source_refs)
    VALUES (p_clinic, v_conv.id, v_seq + 1, 'user', btrim(p_input->>'user_body'), v_client_ref, '[]'::jsonb)
    RETURNING * INTO v_user_msg;

    INSERT INTO messages (clinic_id, conversation_id, sequence, role, body, client_ref, source_refs)
    VALUES (
        p_clinic, v_conv.id, v_seq + 2, 'assistant',
        btrim(p_input->>'assistant_body'),
        NULL,
        coalesce(p_input->'source_refs', '[]'::jsonb)
    ) RETURNING * INTO v_asst_msg;

    UPDATE conversations
    SET branch_id = coalesce(v_new_branch, branch_id),
        locale = CASE WHEN v_new_locale IN ('ar-EG', 'en-EG') THEN v_new_locale ELSE locale END,
        draft = coalesce(p_input->'draft', draft),
        draft_expires_at = v_now + interval '30 minutes',
        last_active_at = v_now,
        updated_at = v_now,
        version = version + 1
    WHERE id = v_conv.id
    RETURNING * INTO v_conv;

    IF v_stage IS NOT NULL AND jsonb_typeof(v_stage) = 'object' THEN
        -- Cancel any remaining pending action before staging the new single active proposal.
        UPDATE pending_actions
        SET status = 'cancelled', outcome_ref = 'superseded', updated_at = v_now, version = version + 1
        WHERE conversation_id = v_conv.id AND status = 'pending';

        -- Earliest of 5 minutes, session expiry, and optional quote expiry.
        v_expires := least(
            v_now + interval '5 minutes',
            v_pat.session_expires_at,
            coalesce(nullif(v_stage->>'quote_expires_at', '')::timestamptz, v_now + interval '5 minutes')
        );

        INSERT INTO pending_actions (
            clinic_id, branch_id, conversation_id, session_id, actor_id, patient_id,
            operation, appointment_id, slot_id, payload_digest, expected_version,
            expires_at, status, pricing_id, price_version, policy_version,
            quote, conversation_version
        ) VALUES (
            p_clinic,
            (v_stage->>'branch_id')::uuid,
            v_conv.id,
            v_pat.session_id,
            v_pat.actor_id,
            v_pat.patient_id,
            v_stage->>'operation',
            nullif(v_stage->>'appointment_id', '')::uuid,
            nullif(v_stage->>'slot_id', '')::uuid,
            v_stage->>'payload_digest',
            coalesce((v_stage->>'expected_version')::int, 1),
            v_expires,
            'pending',
            nullif(v_stage->>'pricing_id', '')::uuid,
            nullif(v_stage->>'price_version', '')::int,
            coalesce((v_stage->>'policy_version')::int, 1),
            coalesce(v_stage->'quote', '{}'::jsonb),
            v_conv.version
        ) RETURNING * INTO v_pending;

        INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
        VALUES (v_pat.actor_id, p_clinic, v_pending.branch_id, p_request, 'assistant_action_stage', 'pending_action', v_pending.id, 'allow', 'authorized');
    ELSE
        -- If a pending action survives a language-only change, keep its expiry & IDs and bind conversation_version
        IF coalesce((p_input->>'preserve_pending_on_locale_switch')::boolean, false) THEN
            UPDATE pending_actions
            SET conversation_version = v_conv.version,
                updated_at = v_now
            WHERE conversation_id = v_conv.id AND status = 'pending'
            RETURNING * INTO v_pending;
        ELSE
            SELECT * INTO v_pending
            FROM pending_actions
            WHERE conversation_id = v_conv.id AND status = 'pending'
            ORDER BY created_at DESC LIMIT 1;
        END IF;
    END IF;

    v_out := jsonb_build_object(
        'conversation', jsonb_build_object(
            'id', v_conv.id, 'version', v_conv.version, 'clinic_id', v_conv.clinic_id,
            'branch_id', v_conv.branch_id, 'locale', v_conv.locale, 'status', v_conv.status,
            'last_active_at', to_char(v_conv.last_active_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ),
        'user_message', jsonb_build_object(
            'id', v_user_msg.id, 'sequence', v_user_msg.sequence, 'role', v_user_msg.role,
            'body', v_user_msg.body, 'client_ref', v_user_msg.client_ref,
            'created_at', to_char(v_user_msg.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ),
        'assistant_message', jsonb_build_object(
            'id', v_asst_msg.id, 'sequence', v_asst_msg.sequence, 'role', v_asst_msg.role,
            'body', v_asst_msg.body, 'source_refs', v_asst_msg.source_refs,
            'created_at', to_char(v_asst_msg.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ),
        'pending_action', CASE WHEN v_pending.id IS NOT NULL THEN assistant_format_pending(v_pending) END,
        'intent', p_input->>'intent',
        'citations', coalesce(p_input->'source_refs', '[]'::jsonb),
        'candidates', coalesce(p_input->'candidates', '[]'::jsonb),
        'fallback_contact', assistant_clinic_fallback_contact(p_clinic, v_conv.branch_id),
        'replayed', false
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, v_conv.branch_id, v_pat.actor_id, 'assistant_message', v_key_digest, v_req_digest,
        v_asst_msg.id, 200, v_out, v_now + interval '48 hours'
    );

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_pat.actor_id, p_clinic, v_conv.branch_id, p_request, 'assistant_message_send', 'conversation', v_conv.id, 'allow', 'authorized');

    RETURN v_out;
END
$$;

CREATE FUNCTION assistant_claim_pending_action(
    p_clinic uuid, p_branch uuid, p_action_id uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_now timestamptz := clock_timestamp();
    v_decision text := p_input->>'decision';
    v_expected_ver integer := (p_input->>'expected_version')::int;
    v_conv_ver integer := (p_input->>'conversation_version')::int;
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_existing idempotency_keys%ROWTYPE;
    v_act pending_actions%ROWTYPE;
    v_conv conversations%ROWTYPE;
    v_terms jsonb;
    v_appt appointments%ROWTYPE;
    v_seq integer;
    v_msg_body text;
    v_out jsonb;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();
    IF v_decision NOT IN ('confirm', 'decline') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_existing
    FROM idempotency_keys
    WHERE clinic_id = p_clinic AND actor_id = v_pat.actor_id
      AND operation = 'assistant_action_decision' AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN v_existing.result || jsonb_build_object('replayed', true);
    END IF;

    SELECT * INTO v_act FROM pending_actions
    WHERE clinic_id = p_clinic AND branch_id = p_branch AND id = p_action_id
      AND actor_id = v_pat.actor_id AND patient_id = v_pat.patient_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_conv FROM conversations WHERE id = v_act.conversation_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_act.status IN ('expired', 'cancelled') THEN
        IF v_act.status = 'expired' THEN
            RAISE EXCEPTION 'expired';
        END IF;
        RAISE EXCEPTION 'conflict';
    END IF;
    IF v_act.status <> 'pending' THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    -- Recheck session authority and wall-clock expiry under lock (E05 / T05).
    IF v_act.expires_at <= v_now OR v_act.session_id <> v_pat.session_id THEN
        UPDATE pending_actions
        SET status = 'expired', outcome_ref = 'expired', updated_at = v_now, version = version + 1
        WHERE id = v_act.id;
        RETURN jsonb_build_object('outcome', 'expired', 'action', assistant_format_pending(v_act));
    END IF;

    IF v_act.expected_version <> v_expected_ver OR v_act.conversation_version <> v_conv_ver OR v_conv.version <> v_conv_ver THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    IF v_decision = 'decline' THEN
        UPDATE pending_actions
        SET status = 'cancelled', outcome_ref = 'declined_by_patient', updated_at = v_now, version = version + 1
        WHERE id = v_act.id
        RETURNING * INTO v_act;

        SELECT coalesce(max(sequence), 0) INTO v_seq FROM messages WHERE conversation_id = v_conv.id;
        v_msg_body := CASE WHEN v_conv.locale = 'ar-EG'
            THEN 'تم إلغاء المقترح فقط. لم يتم تعديل أو إلغاء أي موعد مؤكد.'
            ELSE 'Proposal discarded. No confirmed appointment was created, changed, or cancelled.'
        END;
        INSERT INTO messages (clinic_id, conversation_id, sequence, role, body, source_refs)
        VALUES (p_clinic, v_conv.id, v_seq + 1, 'assistant', v_msg_body, '[]'::jsonb);

        UPDATE conversations SET version = version + 1, updated_at = v_now, last_active_at = v_now
        WHERE id = v_conv.id RETURNING * INTO v_conv;

        v_out := jsonb_build_object(
            'outcome', 'declined',
            'action', assistant_format_pending(v_act),
            'conversation_version', v_conv.version,
            'message', v_msg_body,
            'replayed', false
        );

        INSERT INTO idempotency_keys (
            clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
            resource_id, status_code, result, expires_at
        ) VALUES (
            p_clinic, p_branch, v_pat.actor_id, 'assistant_action_decision', v_key_digest, v_req_digest,
            v_act.id, 200, v_out, v_now + interval '48 hours'
        );
        INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
        VALUES (v_pat.actor_id, p_clinic, p_branch, p_request, 'assistant_action_decide', 'pending_action', v_act.id, 'allow', 'authorized');
        RETURN v_out;
    END IF;

    -- Confirm path: recheck live slot, pricing and appointment version BEFORE claiming!
    IF v_act.operation IN ('book', 'reschedule') THEN
        v_terms := booking_slot_terms(p_clinic, p_branch, v_act.slot_id);
        IF v_terms IS NULL THEN
            UPDATE pending_actions
            SET status = 'failed', outcome_ref = 'slot_unavailable', updated_at = v_now, version = version + 1
            WHERE id = v_act.id;
            RETURN jsonb_build_object('outcome', 'slot_unavailable', 'action', assistant_format_pending(v_act));
        END IF;
        IF (v_terms->>'pricing_id')::uuid IS DISTINCT FROM v_act.pricing_id
           OR (v_terms->>'price_version')::int IS DISTINCT FROM v_act.price_version
           OR (v_terms->>'amount_minor')::bigint IS DISTINCT FROM (v_act.quote->>'amount_minor')::bigint
           OR (v_terms->>'policy_version')::int IS DISTINCT FROM v_act.policy_version
        THEN
            UPDATE pending_actions
            SET status = 'cancelled', outcome_ref = 'terms_changed', updated_at = v_now, version = version + 1
            WHERE id = v_act.id;
            RETURN jsonb_build_object(
                'outcome', 'terms_changed',
                'current_terms', v_terms,
                'action', assistant_format_pending(v_act)
            );
        END IF;
    END IF;

    IF v_act.operation IN ('cancel', 'reschedule') THEN
        SELECT * INTO v_appt FROM appointments
        WHERE clinic_id = p_clinic AND branch_id = p_branch
          AND id = v_act.appointment_id AND patient_id = v_pat.patient_id;
        IF NOT FOUND OR v_appt.status NOT IN ('confirmed', 'held') THEN
            UPDATE pending_actions
            SET status = 'failed', outcome_ref = 'appointment_changed', updated_at = v_now, version = version + 1
            WHERE id = v_act.id;
            RETURN jsonb_build_object('outcome', 'conflict', 'action', assistant_format_pending(v_act));
        END IF;
    END IF;

    UPDATE pending_actions
    SET status = 'processing', updated_at = v_now, version = version + 1
    WHERE id = v_act.id
    RETURNING * INTO v_act;

    RETURN jsonb_build_object(
        'outcome', 'claimed',
        'action', assistant_format_pending(v_act),
        'live_terms', v_terms,
        'appointment_version', v_appt.version,
        'conversation_locale', v_conv.locale
    );
END
$$;

CREATE FUNCTION assistant_finish_pending_action(
    p_clinic uuid, p_branch uuid, p_action_id uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_now timestamptz := clock_timestamp();
    v_act pending_actions%ROWTYPE;
    v_conv conversations%ROWTYPE;
    v_status text := p_input->>'status';
    v_outcome_ref text := nullif(btrim(coalesce(p_input->>'outcome_ref', '')), '');
    v_message text := btrim(coalesce(p_input->>'message', ''));
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_status_code integer := coalesce((p_input->>'status_code')::int, 200);
    v_seq integer;
    v_out jsonb;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();
    IF v_status NOT IN ('executed', 'failed', 'cancelled', 'expired') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_act FROM pending_actions
    WHERE clinic_id = p_clinic AND branch_id = p_branch AND id = p_action_id AND actor_id = v_pat.actor_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_conv FROM conversations WHERE id = v_act.conversation_id FOR UPDATE;

    UPDATE pending_actions
    SET status = v_status,
        outcome_ref = left(v_outcome_ref, 128),
        updated_at = v_now,
        version = version + 1
    WHERE id = v_act.id
    RETURNING * INTO v_act;

    IF v_message <> '' THEN
        SELECT coalesce(max(sequence), 0) INTO v_seq FROM messages WHERE conversation_id = v_conv.id;
        INSERT INTO messages (clinic_id, conversation_id, sequence, role, body, source_refs)
        VALUES (p_clinic, v_conv.id, v_seq + 1, 'assistant', v_message, '[]'::jsonb);
    END IF;

    UPDATE conversations
    SET version = version + 1, updated_at = v_now, last_active_at = v_now, draft = '{}'::jsonb
    WHERE id = v_conv.id
    RETURNING * INTO v_conv;

    v_out := jsonb_build_object(
        'outcome', v_status,
        'action', assistant_format_pending(v_act),
        'receipt', p_input->'receipt',
        'conversation_version', v_conv.version,
        'message', v_message,
        'replayed', false
    );

    IF v_status = 'executed' AND v_key_digest IS NOT NULL AND v_req_digest IS NOT NULL THEN
        INSERT INTO idempotency_keys (
            clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
            resource_id, status_code, result, expires_at
        ) VALUES (
            p_clinic, p_branch, v_pat.actor_id, 'assistant_action_decision', v_key_digest, v_req_digest,
            v_act.id, v_status_code, v_out, v_now + interval '48 hours'
        )
        ON CONFLICT (clinic_id, actor_id, operation, key_digest) DO NOTHING;
    END IF;

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (
        v_pat.actor_id, p_clinic, p_branch, p_request, 'assistant_action_decide', 'pending_action', v_act.id,
        CASE WHEN v_status = 'executed' THEN 'allow' ELSE 'deny' END,
        CASE WHEN v_status = 'executed' THEN 'authorized' ELSE 'conflict' END
    );

    RETURN v_out;
END
$$;

CREATE FUNCTION assistant_create_handoff(
    p_clinic uuid, p_conv_id uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_pat record;
    v_now timestamptz := clock_timestamp();
    v_conv conversations%ROWTYPE;
    v_branch uuid := nullif(p_input->>'branch_id', '')::uuid;
    v_key_digest text := p_input->>'key_digest';
    v_req_digest text := p_input->>'request_digest';
    v_existing idempotency_keys%ROWTYPE;
    v_summary text := left(btrim(coalesce(p_input->>'summary', '')), 1000);
    v_locale text := coalesce(nullif(p_input->>'locale', ''), 'ar-EG');
    v_assignee uuid;
    v_ref text;
    v_ticket support_tickets%ROWTYPE;
    v_seq integer;
    v_reply_body text;
    v_out jsonb;
BEGIN
    SELECT * INTO v_pat FROM assistant_resolve_patient();

    SELECT * INTO v_existing
    FROM idempotency_keys
    WHERE clinic_id = p_clinic AND actor_id = v_pat.actor_id
      AND operation = 'assistant_handoff' AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN v_existing.result || jsonb_build_object('replayed', true);
    END IF;

    SELECT * INTO v_conv FROM conversations
    WHERE clinic_id = p_clinic AND id = p_conv_id AND user_id = v_pat.actor_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    v_branch := coalesce(v_branch, v_conv.branch_id);
    IF v_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = v_branch AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Always invalidate active pending proposals before handing off to staff.
    UPDATE pending_actions
    SET status = 'cancelled', outcome_ref = 'invalidated_handoff', updated_at = v_now, version = version + 1
    WHERE conversation_id = v_conv.id AND status = 'pending';

    -- Pick a clinic staff fallback owner if available (receptionist > manager > owner).
    SELECT g.user_id INTO v_assignee
    FROM user_roles g
    JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
      AND m.status = 'active'
    JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
      AND r.code IN ('receptionist', 'clinic_manager', 'clinic_owner')
    WHERE g.clinic_id = p_clinic AND g.revoked_at IS NULL
      AND (v_branch IS NULL OR g.branch_id IS NULL OR g.branch_id = v_branch)
    ORDER BY CASE r.code WHEN 'receptionist' THEN 1 WHEN 'clinic_manager' THEN 2 ELSE 3 END, g.created_at ASC
    LIMIT 1;

    v_ref := patient_portal_next_ticket_ref();

    INSERT INTO support_tickets (
        clinic_id, branch_id, conversation_id, opened_by, assigned_to,
        public_reference, kind, summary, status, due_at
    ) VALUES (
        p_clinic, v_branch, v_conv.id, v_pat.actor_id, v_assignee,
        v_ref, 'handoff',
        CASE WHEN v_summary <> '' THEN v_summary ELSE 'Patient requested human clinic staff assistance.' END,
        'pending', v_now + interval '4 hours'
    ) RETURNING * INTO v_ticket;

    INSERT INTO ticket_replies (ticket_id, sequence, author_role, body, request_id)
    VALUES (
        v_ticket.id, 1, 'system',
        CASE WHEN v_locale = 'ar-EG'
            THEN 'تم تسجيل طلب التحويل لموظف الاستقبال برقم الحالة ' || v_ticket.public_reference || '. الحالة بانتظار المراجعة البشرية.'
            ELSE 'Staff handoff recorded under case ' || v_ticket.public_reference || '. Awaiting human clinic review.'
        END,
        p_request
    );

    UPDATE conversations
    SET status = 'handed_off', last_active_at = v_now, updated_at = v_now, version = version + 1, draft = '{}'::jsonb
    WHERE id = v_conv.id
    RETURNING * INTO v_conv;

    v_reply_body := CASE WHEN v_locale = 'ar-EG'
        THEN 'تم تحويل طلبك لفريق استقبال العيادة. رقم الحالة: ' || v_ticket.public_reference || '. الحالة: بانتظار مراجعة موظف (لم يرد موظف بعد).'
        ELSE 'Your request has been routed to clinic reception staff. Case number: ' || v_ticket.public_reference || '. Status: pending human review (no staff reply yet).'
    END;

    SELECT coalesce(max(sequence), 0) INTO v_seq FROM messages WHERE conversation_id = v_conv.id;
    INSERT INTO messages (clinic_id, conversation_id, sequence, role, body, source_refs)
    VALUES (p_clinic, v_conv.id, v_seq + 1, 'assistant', v_reply_body, '[]'::jsonb);

    v_out := jsonb_build_object(
        'ticket', patient_portal_format_ticket(v_ticket),
        'case_reference', v_ticket.public_reference,
        'conversation_version', v_conv.version,
        'message', v_reply_body,
        'fallback_contact', assistant_clinic_fallback_contact(p_clinic, v_branch),
        'replayed', false
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, v_branch, v_pat.actor_id, 'assistant_handoff', v_key_digest, v_req_digest,
        v_ticket.id, 201, v_out, v_now + interval '48 hours'
    );

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_pat.actor_id, p_clinic, v_branch, p_request, 'assistant_handoff', 'support_ticket', v_ticket.id, 'allow', 'authorized');

    RETURN v_out;
END
$$;

CREATE FUNCTION assistant_list_handoffs(p_clinic uuid, p_branch uuid, p_status text, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_items jsonb;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_handoff THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF p_status IS NOT NULL AND p_status NOT IN ('pending', 'acknowledged', 'resolved', 'cancelled') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT coalesce(jsonb_agg(
        patient_portal_format_ticket(t) || jsonb_build_object(
            'assigned_to', t.assigned_to,
            'assigned_to_name', u.display_name,
            'conversation_id', t.conversation_id
        ) ORDER BY t.due_at ASC, t.created_at ASC
    ), '[]'::jsonb)
    INTO v_items
    FROM support_tickets t
    LEFT JOIN users u ON u.id = t.assigned_to
    WHERE t.clinic_id = p_clinic
      AND t.kind = 'handoff'
      AND (p_branch IS NULL OR t.branch_id = p_branch)
      AND (p_status IS NULL OR t.status = p_status);

    RETURN jsonb_build_object('clinic_id', p_clinic, 'items', v_items);
END
$$;

CREATE FUNCTION assistant_ack_handoff(p_clinic uuid, p_ticket_id uuid, p_input jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_expected_ver integer := (p_input->>'expected_version')::int;
    v_target text := coalesce(nullif(p_input->>'status', ''), 'acknowledged');
    v_note text := left(btrim(coalesce(p_input->>'note', '')), 1000);
    v_seq integer;
BEGIN
    SELECT * INTO v_staff FROM assistant_resolve_staff(p_clinic);
    IF NOT v_staff.can_handoff THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_target NOT IN ('acknowledged', 'resolved') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_ticket FROM support_tickets
    WHERE clinic_id = p_clinic AND id = p_ticket_id AND kind = 'handoff'
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_ticket.version <> v_expected_ver THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_ticket.status IN ('resolved', 'cancelled') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    UPDATE support_tickets
    SET status = v_target,
        assigned_to = coalesce(assigned_to, v_staff.actor_id),
        closed_at = CASE WHEN v_target = 'resolved' THEN v_now ELSE NULL END,
        updated_at = v_now,
        version = version + 1
    WHERE id = v_ticket.id
    RETURNING * INTO v_ticket;

    IF v_note <> '' THEN
        SELECT coalesce(max(sequence), 0) INTO v_seq FROM ticket_replies WHERE ticket_id = v_ticket.id;
        INSERT INTO ticket_replies (ticket_id, sequence, author_id, author_role, body, request_id)
        VALUES (v_ticket.id, v_seq + 1, v_staff.actor_id, 'staff', v_note, p_request);
    END IF;

    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (v_staff.actor_id, p_clinic, v_ticket.branch_id, p_request, 'assistant_handoff', 'support_ticket', v_ticket.id, 'allow', 'authorized');

    RETURN jsonb_build_object(
        'ticket', patient_portal_format_ticket(v_ticket) || jsonb_build_object(
            'assigned_to', v_ticket.assigned_to,
            'assigned_to_name', v_staff.actor_name,
            'patient_notified', false
        )
    );
END
$$;

CREATE FUNCTION assistant_record_usage(p_clinic uuid, p_input jsonb)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    INSERT INTO ai_usage (
        clinic_id, request_id, call_index, model_key,
        input_tokens, output_tokens, cost_micros, currency,
        latency_ms, result, embedding_units, rate_version, region
    ) VALUES (
        p_clinic,
        p_input->>'request_id',
        greatest(1, coalesce((p_input->>'call_index')::int, 1)),
        coalesce(nullif(btrim(p_input->>'model_key'), ''), 'deterministic-only'),
        greatest(0, coalesce((p_input->>'input_tokens')::int, 0)),
        greatest(0, coalesce((p_input->>'output_tokens')::int, 0)),
        greatest(0, coalesce((p_input->>'cost_micros')::bigint, 0)),
        upper(coalesce(nullif(btrim(p_input->>'currency'), ''), 'USD')),
        greatest(0, coalesce((p_input->>'latency_ms')::int, 0)),
        coalesce(nullif(p_input->>'result', ''), 'ok'),
        greatest(0, coalesce((p_input->>'embedding_units')::int, 0)),
        coalesce(nullif(btrim(p_input->>'rate_version'), ''), '2026-12-v1'),
        coalesce(nullif(btrim(p_input->>'region'), ''), 'unapproved-local')
    )
    ON CONFLICT (request_id, call_index) DO NOTHING;
END
$$;

CREATE FUNCTION assistant_check_budget(p_clinic uuid)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_ceiling bigint;
    v_spent bigint;
BEGIN
    SELECT nullif(policy->>'spend_ceiling_micros', '')::bigint INTO v_ceiling
    FROM receptionist_configs
    WHERE clinic_id = p_clinic AND enabled AND branch_id IS NULL
    ORDER BY revision DESC LIMIT 1;

    SELECT coalesce(sum(cost_micros), 0)::bigint INTO v_spent
    FROM ai_usage
    WHERE clinic_id = p_clinic
      AND (created_at AT TIME ZONE 'Africa/Cairo')::date = (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date;

    RETURN jsonb_build_object(
        'spent_micros', v_spent,
        'ceiling_micros', v_ceiling,
        'within_budget', (v_ceiling IS NULL OR v_spent < v_ceiling)
    );
END
$$;
