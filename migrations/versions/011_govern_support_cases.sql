-- Feature 013 (OPS-02): Govern support cases, temporary scoped support grants,
-- branch internal notices, sanitized activity, and minimum pilot platform oversight.

-- =============================================================================
-- 1. Additive extensions to existing 007/008 tables (100% backward-compatible with 010)
-- =============================================================================

ALTER TABLE clinic_patients
    ADD CONSTRAINT uq_clinic_patients_clinic_id_id UNIQUE (clinic_id, id);

ALTER TABLE support_tickets
    ADD COLUMN escalated_to uuid REFERENCES users (id),
    ADD COLUMN escalated_at timestamptz,
    ADD COLUMN priority text NOT NULL DEFAULT 'routine'
        CHECK (priority IN ('urgent', 'routine')),
    ADD COLUMN delivery_status text NOT NULL DEFAULT 'saved'
        CHECK (delivery_status IN ('saved', 'queued', 'delivered', 'failed', 'exhausted')),
    ADD COLUMN contact_evidence jsonb,
    ADD COLUMN fallback_contact text,
    ADD CONSTRAINT ck_support_tickets_escalation_pair CHECK ((escalated_to IS NULL) = (escalated_at IS NULL));

CREATE INDEX ix_support_tickets_clinic_branch_status
    ON support_tickets (clinic_id, branch_id, status)
    WHERE clinic_id IS NOT NULL;

ALTER TABLE ticket_replies
    ADD COLUMN audience text NOT NULL DEFAULT 'requester'
        CHECK (audience IN ('requester', 'internal')),
    ADD COLUMN visible_sequence integer
        CHECK (visible_sequence IS NULL OR visible_sequence > 0);

-- Backfill any pre-existing 010 requester replies safely while preserving append-only trigger.
ALTER TABLE ticket_replies DISABLE TRIGGER append_only_ticket_replies;
UPDATE ticket_replies
SET visible_sequence = sequence
WHERE audience = 'requester' AND visible_sequence IS NULL;
ALTER TABLE ticket_replies ENABLE TRIGGER append_only_ticket_replies;

ALTER TABLE ticket_replies
    ADD CONSTRAINT ck_ticket_replies_audience_visible_seq CHECK (
        (audience = 'requester' AND visible_sequence IS NOT NULL)
        OR (audience = 'internal' AND visible_sequence IS NULL)
    );

CREATE UNIQUE INDEX uq_ticket_replies_visible_seq
    ON ticket_replies (ticket_id, visible_sequence)
    WHERE visible_sequence IS NOT NULL;

-- Assign contiguous requester-visible sequence automatically so Feature 010 inserts stay 100% compatible.
CREATE FUNCTION support_gov_ticket_replies_before_insert() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF NEW.audience = 'internal' THEN
        NEW.visible_sequence := NULL;
    ELSIF NEW.visible_sequence IS NULL THEN
        SELECT coalesce(max(visible_sequence), 0) + 1
        INTO NEW.visible_sequence
        FROM ticket_replies
        WHERE ticket_id = NEW.ticket_id AND audience = 'requester';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_support_gov_ticket_replies_seq
    BEFORE INSERT ON ticket_replies
    FOR EACH ROW EXECUTE FUNCTION support_gov_ticket_replies_before_insert();

-- Update Feature 010 formatter so patients NEVER see internal staff notes or sequence gaps.
CREATE OR REPLACE FUNCTION patient_portal_format_ticket(p_ticket support_tickets)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_replies jsonb;
    v_has_human boolean;
    v_clinic_labels jsonb;
    v_branch_labels jsonb;
    v_appt_ref text;
    v_actions text[];
BEGIN
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', r.id,
        'sequence', coalesce(r.visible_sequence, r.sequence),
        'author_role', r.author_role,
        'body', r.body,
        'created_at', to_char(r.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY coalesce(r.visible_sequence, r.sequence), r.sequence), '[]'::jsonb)
    INTO v_replies
    FROM ticket_replies r
    WHERE r.ticket_id = p_ticket.id
      AND r.audience = 'requester';

    SELECT EXISTS (
        SELECT FROM ticket_replies r
        WHERE r.ticket_id = p_ticket.id
          AND r.audience = 'requester'
          AND r.author_role = 'staff'
    ) INTO v_has_human;

    IF p_ticket.clinic_id IS NOT NULL THEN
        SELECT jsonb_build_object('ar', c.name_ar, 'en', c.name_en) INTO v_clinic_labels FROM clinics c WHERE c.id = p_ticket.clinic_id;
    END IF;
    IF p_ticket.branch_id IS NOT NULL THEN
        SELECT jsonb_build_object('ar', b.name_ar, 'en', b.name_en) INTO v_branch_labels FROM branches b WHERE b.id = p_ticket.branch_id;
    END IF;
    IF p_ticket.appointment_id IS NOT NULL THEN
        SELECT a.public_reference INTO v_appt_ref FROM appointments a WHERE a.id = p_ticket.appointment_id;
    END IF;

    v_actions := CASE
        WHEN p_ticket.status IN ('pending', 'acknowledged') THEN ARRAY['reply', 'close']
        ELSE ARRAY[]::text[]
    END;

    RETURN jsonb_build_object(
        'id', p_ticket.id,
        'version', p_ticket.version,
        'public_reference', p_ticket.public_reference,
        'kind', p_ticket.kind,
        'summary', p_ticket.summary,
        'status', p_ticket.status,
        'awaiting_human_response', NOT v_has_human,
        'clinic_id', p_ticket.clinic_id,
        'branch_id', p_ticket.branch_id,
        'appointment_id', p_ticket.appointment_id,
        'appointment_reference', v_appt_ref,
        'clinic_labels', v_clinic_labels,
        'branch_labels', v_branch_labels,
        'due_at', to_char(p_ticket.due_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'closed_at', CASE WHEN p_ticket.closed_at IS NOT NULL
            THEN to_char(p_ticket.closed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'created_at', to_char(p_ticket.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'updated_at', to_char(p_ticket.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'permitted_actions', to_jsonb(v_actions),
        'replies', v_replies
    );
END
$$;

-- =============================================================================
-- 2. New Feature 013 tables (forced RLS, owner-only direct access)
-- =============================================================================

CREATE TABLE support_grants (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid,
    user_id uuid NOT NULL REFERENCES users (id),
    ticket_id uuid NOT NULL REFERENCES support_tickets (id),
    approver_id uuid NOT NULL REFERENCES users (id),
    scope jsonb NOT NULL CHECK (
        jsonb_typeof(scope) = 'object'
        AND scope ?& ARRAY['verbs', 'fields']
        AND jsonb_typeof(scope->'verbs') = 'array'
        AND jsonb_typeof(scope->'fields') = 'array'
        AND jsonb_array_length(scope->'verbs') > 0
        AND jsonb_array_length(scope->'fields') > 0
    ),
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 3 AND 500),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    revoked_by uuid REFERENCES users (id),
    revoke_reason text CHECK (revoke_reason IS NULL OR length(btrim(revoke_reason)) BETWEEN 1 AND 500),
    CHECK (approver_id <> user_id),
    CHECK (expires_at > created_at AND expires_at <= created_at + interval '30 minutes'),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    UNIQUE (ticket_id, user_id, expires_at)
);
CREATE INDEX ix_support_grants_user_expires ON support_grants (user_id, expires_at);
CREATE INDEX ix_support_grants_ticket_active ON support_grants (ticket_id, user_id) WHERE revoked_at IS NULL;

CREATE TABLE notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    user_id uuid REFERENCES users (id),
    clinic_patient_id uuid,
    appointment_id uuid,
    ticket_id uuid REFERENCES support_tickets (id),
    channel text NOT NULL CHECK (channel IN ('in_app', 'sms', 'email', 'whatsapp')),
    template text NOT NULL CHECK (length(btrim(template)) BETWEEN 1 AND 128),
    read_at timestamptz,
    dedupe_key text NOT NULL CHECK (length(btrim(dedupe_key)) BETWEEN 1 AND 160),
    deliver_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'delivered', 'skipped', 'failed', 'exhausted')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0 AND attempts <= 10),
    provider_ref text CHECK (provider_ref IS NULL OR length(btrim(provider_ref)) BETWEEN 1 AND 128),
    error_code text CHECK (error_code IS NULL OR length(btrim(error_code)) BETWEEN 1 AND 64),
    CHECK (num_nonnulls(user_id, clinic_patient_id) = 1),
    CHECK (branch_id IS NULL OR clinic_id IS NOT NULL),
    CHECK (clinic_patient_id IS NULL OR clinic_id IS NOT NULL),
    CHECK (appointment_id IS NULL OR (clinic_id IS NOT NULL AND branch_id IS NOT NULL)),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, clinic_patient_id) REFERENCES clinic_patients (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments (clinic_id, branch_id, id),
    CONSTRAINT uq_notifications_clinic_dedupe UNIQUE NULLS NOT DISTINCT (clinic_id, dedupe_key)
);
CREATE INDEX ix_notifications_status_deliver ON notifications (status, deliver_at);
CREATE INDEX ix_notifications_user_created ON notifications (user_id, created_at);
CREATE INDEX ix_notifications_branch_created ON notifications (clinic_id, branch_id, created_at DESC) WHERE branch_id IS NOT NULL;

CREATE TABLE support_routing_configs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid,
    default_owner_id uuid NOT NULL REFERENCES users (id),
    shift_manager_id uuid NOT NULL REFERENCES users (id),
    staffed_hours jsonb NOT NULL DEFAULT '{"tz":"Africa/Cairo","days":["sat","sun","mon","tue","wed","thu"],"open":"09:00","close":"21:00"}'::jsonb,
    fallback_contact_ar text NOT NULL CHECK (length(btrim(fallback_contact_ar)) BETWEEN 3 AND 300),
    fallback_contact_en text NOT NULL CHECK (length(btrim(fallback_contact_en)) BETWEEN 3 AND 300),
    urgent_sla_minutes integer NOT NULL DEFAULT 15 CHECK (urgent_sla_minutes BETWEEN 1 AND 120),
    routine_sla_minutes integer NOT NULL DEFAULT 480 CHECK (routine_sla_minutes BETWEEN 15 AND 2880),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CONSTRAINT uq_support_routing_scope UNIQUE NULLS NOT DISTINCT (clinic_id, branch_id)
);

-- Automatically revoke all active grants immediately whenever a ticket closes or changes owner.
CREATE FUNCTION support_gov_auto_revoke_grants() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_reason text;
BEGIN
    IF (NEW.status IN ('resolved', 'cancelled') AND OLD.status IS DISTINCT FROM NEW.status)
       OR (NEW.assigned_to IS DISTINCT FROM OLD.assigned_to) THEN
        v_reason := CASE
            WHEN NEW.status IN ('resolved', 'cancelled') THEN 'ticket_closed'
            ELSE 'ticket_reassigned'
        END;
        UPDATE support_grants
        SET revoked_at = clock_timestamp(),
            updated_at = clock_timestamp(),
            version = version + 1,
            revoke_reason = v_reason
        WHERE ticket_id = NEW.id
          AND revoked_at IS NULL;
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_support_gov_auto_revoke_grants
    AFTER UPDATE OF status, assigned_to ON support_tickets
    FOR EACH ROW EXECUTE FUNCTION support_gov_auto_revoke_grants();

-- =============================================================================
-- 3. Additive shared CHECK constraint extensions (010 + 013)
-- =============================================================================

ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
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
        'support_alert_ack', 'support_flag_update'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_action;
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
        'support_flag_update', 'support_health_read'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
    resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
        'appointment', 'clinic_patient', 'operation', 'support_ticket',
        'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone',
        'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense',
        'support_grant', 'notification', 'feature_flag', 'operational_alert'
    )
);

ALTER TABLE outbox_events DROP CONSTRAINT outbox_events_kind_check;
ALTER TABLE outbox_events ADD CONSTRAINT outbox_events_kind_check CHECK (
    kind IN (
        'appointment.held', 'appointment.confirmed', 'appointment.cancelled',
        'appointment.expired', 'appointment.rescheduled',
        'support_case.created', 'support_case.escalated',
        'support_case.closed', 'support_grant.revoked'
    )
);

-- =============================================================================
-- 4. Internal support_gov_* helpers
-- =============================================================================

CREATE FUNCTION support_gov_next_ref() RETURNS text
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT 'HD-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10))
$$;

CREATE FUNCTION support_gov_mask_text(p_val text) RETURNS text
LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF p_val IS NULL OR length(btrim(p_val)) = 0 THEN
        RETURN NULL;
    END IF;
    RETURN left(btrim(p_val), 1) || '***';
END
$$;

CREATE FUNCTION support_gov_audit_allow(
    p_actor uuid,
    p_clinic uuid,
    p_branch uuid,
    p_action text,
    p_resource_type text,
    p_resource_id uuid,
    p_request text
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (p_actor, p_clinic, p_branch, p_request, p_action, p_resource_type, p_resource_id, 'allow', 'authorized')
$$;

CREATE FUNCTION support_gov_resolve_actor()
RETURNS TABLE(
    actor_id uuid,
    audience text,
    display_name text,
    mfa_at timestamptz,
    is_platform_admin boolean,
    is_platform_support boolean,
    patient_id uuid
)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_name text;
    v_mfa timestamptz;
    v_admin boolean := false;
    v_support boolean := false;
    v_patient uuid := NULL;
BEGIN
    SELECT i.actor_id, i.audience, u.display_name, i.mfa_at
    INTO v_actor, v_audience, v_name, v_mfa
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;

    IF v_audience = 'platform' THEN
        SELECT
            EXISTS (
                SELECT FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                WHERE ur.user_id = v_actor AND ur.clinic_id IS NULL AND ur.revoked_at IS NULL
                  AND r.code = 'platform_super_admin' AND r.scope = 'platform' AND r.enabled
            ),
            EXISTS (
                SELECT FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                WHERE ur.user_id = v_actor AND ur.clinic_id IS NULL AND ur.revoked_at IS NULL
                  AND r.code = 'platform_support' AND r.scope = 'platform' AND r.enabled
            )
        INTO v_admin, v_support;
    ELSIF v_audience = 'patient' THEN
        SELECT p.id INTO v_patient
        FROM patients p
        WHERE p.user_id = v_actor AND p.status = 'active';
    END IF;

    RETURN QUERY SELECT v_actor, v_audience, v_name, v_mfa, v_admin, v_support, v_patient;
END
$$;

CREATE FUNCTION support_gov_clinic_roles(p_actor uuid, p_clinic uuid, p_branch uuid)
RETURNS text[]
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_roles text[];
BEGIN
    IF p_clinic IS NULL THEN
        RETURN ARRAY[]::text[];
    END IF;
    SELECT coalesce(array_agg(DISTINCT r.code ORDER BY r.code), ARRAY[]::text[])
    INTO v_roles
    FROM user_roles g
    JOIN clinic_memberships m
      ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
     AND m.status = 'active'
    JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
    WHERE g.user_id = p_actor
      AND g.clinic_id = p_clinic
      AND g.revoked_at IS NULL
      AND (
          (p_branch IS NOT NULL AND (g.branch_id = p_branch OR (g.branch_id IS NULL AND r.code = 'clinic_owner')))
          OR p_branch IS NULL
      );
    RETURN coalesce(v_roles, ARRAY[]::text[]);
END
$$;

CREATE FUNCTION support_gov_active_grant(p_actor uuid, p_ticket_id uuid, p_now timestamptz)
RETURNS support_grants
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_grant support_grants%ROWTYPE;
BEGIN
    SELECT g.* INTO v_grant
    FROM support_grants g
    JOIN support_tickets t ON t.id = g.ticket_id
    WHERE g.ticket_id = p_ticket_id
      AND g.user_id = p_actor
      AND g.revoked_at IS NULL
      AND g.expires_at > p_now
      AND t.clinic_id IS NOT NULL
      AND t.status IN ('pending', 'acknowledged')
    ORDER BY g.expires_at DESC
    LIMIT 1;
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;
    RETURN v_grant;
END
$$;

CREATE FUNCTION support_gov_format_case(
    p_ticket support_tickets,
    p_mode text,
    p_grant support_grants,
    p_now timestamptz
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_owner_name text;
    v_escalated_name text;
    v_opener_name text;
    v_clinic_labels jsonb;
    v_branch_labels jsonb;
    v_appt_ref text;
    v_staffed_hours jsonb;
    v_fallback_ar text;
    v_fallback_en text;
    v_replies jsonb := '[]'::jsonb;
    v_grants jsonb := '[]'::jsonb;
    v_grant_fields text[] := ARRAY[]::text[];
    v_grant_verbs text[] := ARRAY[]::text[];
    v_is_overdue boolean := p_ticket.status IN ('pending', 'acknowledged') AND p_ticket.due_at <= p_now;
    v_contact_claimed boolean := p_ticket.contact_evidence IS NOT NULL;
    v_active_grant_json jsonb := NULL;
    v_summary text;
    v_patient_display text := NULL;
    v_appt_summary text := NULL;
BEGIN
    IF p_ticket.assigned_to IS NOT NULL THEN
        SELECT u.display_name INTO v_owner_name FROM users u WHERE u.id = p_ticket.assigned_to;
    END IF;
    IF p_ticket.escalated_to IS NOT NULL THEN
        SELECT u.display_name INTO v_escalated_name FROM users u WHERE u.id = p_ticket.escalated_to;
    END IF;
    SELECT u.display_name INTO v_opener_name FROM users u WHERE u.id = p_ticket.opened_by;

    IF p_ticket.clinic_id IS NOT NULL THEN
        SELECT jsonb_build_object('ar', c.name_ar, 'en', c.name_en)
        INTO v_clinic_labels FROM clinics c WHERE c.id = p_ticket.clinic_id;
    END IF;
    IF p_ticket.branch_id IS NOT NULL THEN
        SELECT jsonb_build_object('ar', b.name_ar, 'en', b.name_en)
        INTO v_branch_labels FROM branches b WHERE b.id = p_ticket.branch_id;
    END IF;
    IF p_ticket.appointment_id IS NOT NULL THEN
        SELECT a.public_reference INTO v_appt_ref FROM appointments a WHERE a.id = p_ticket.appointment_id;
    END IF;

    IF p_ticket.clinic_id IS NOT NULL THEN
        SELECT rc.staffed_hours, rc.fallback_contact_ar, rc.fallback_contact_en
        INTO v_staffed_hours, v_fallback_ar, v_fallback_en
        FROM support_routing_configs rc
        WHERE rc.clinic_id = p_ticket.clinic_id
          AND (rc.branch_id = p_ticket.branch_id OR rc.branch_id IS NULL)
        ORDER BY (rc.branch_id IS NOT NULL) DESC
        LIMIT 1;
    END IF;

    IF p_mode = 'staff' THEN
        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'id', r.id,
            'sequence', r.sequence,
            'visible_sequence', r.visible_sequence,
            'audience', r.audience,
            'author_id', r.author_id,
            'author_role', r.author_role,
            'body', r.body,
            'created_at', to_char(r.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ) ORDER BY r.sequence), '[]'::jsonb)
        INTO v_replies
        FROM ticket_replies r
        WHERE r.ticket_id = p_ticket.id;

        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'id', g.id,
            'user_id', g.user_id,
            'approver_id', g.approver_id,
            'scope', g.scope,
            'reason', g.reason,
            'expires_at', to_char(g.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'revoked_at', CASE WHEN g.revoked_at IS NOT NULL
                THEN to_char(g.revoked_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
            'revoke_reason', g.revoke_reason,
            'active', (g.revoked_at IS NULL AND g.expires_at > p_now)
        ) ORDER BY g.created_at DESC), '[]'::jsonb)
        INTO v_grants
        FROM support_grants g
        WHERE g.ticket_id = p_ticket.id;

        v_summary := p_ticket.summary;
        v_patient_display := v_opener_name;
        v_appt_summary := v_appt_ref;

    ELSIF p_mode = 'requester' THEN
        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'id', r.id,
            'sequence', coalesce(r.visible_sequence, r.sequence),
            'visible_sequence', coalesce(r.visible_sequence, r.sequence),
            'audience', 'requester',
            'author_role', r.author_role,
            'body', r.body,
            'created_at', to_char(r.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ) ORDER BY coalesce(r.visible_sequence, r.sequence), r.sequence), '[]'::jsonb)
        INTO v_replies
        FROM ticket_replies r
        WHERE r.ticket_id = p_ticket.id
          AND r.audience = 'requester';

        v_summary := p_ticket.summary;
        v_patient_display := v_opener_name;
        v_appt_summary := v_appt_ref;

    ELSIF p_mode = 'support_granted' AND p_grant.id IS NOT NULL THEN
        SELECT coalesce(array_agg(x), ARRAY[]::text[]) INTO v_grant_fields
        FROM jsonb_array_elements_text(p_grant.scope->'fields') AS x;
        SELECT coalesce(array_agg(x), ARRAY[]::text[]) INTO v_grant_verbs
        FROM jsonb_array_elements_text(p_grant.scope->'verbs') AS x;

        v_active_grant_json := jsonb_build_object(
            'id', p_grant.id,
            'user_id', p_grant.user_id,
            'approver_id', p_grant.approver_id,
            'scope', p_grant.scope,
            'reason', p_grant.reason,
            'expires_at', to_char(p_grant.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        );
        v_summary := p_ticket.summary;
        v_patient_display := CASE
            WHEN 'patient_display_name' = ANY(v_grant_fields) THEN v_opener_name
            ELSE support_gov_mask_text(v_opener_name)
        END;
        v_appt_summary := CASE
            WHEN 'appointment_reference' = ANY(v_grant_fields) THEN v_appt_ref
            ELSE NULL
        END;
        -- Granted support can read requester replies (never raw chat transcripts) and sanitized internal notes only if read_case_fields granted
        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'id', r.id,
            'sequence', r.sequence,
            'visible_sequence', r.visible_sequence,
            'audience', r.audience,
            'author_role', r.author_role,
            'body', r.body,
            'created_at', to_char(r.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ) ORDER BY r.sequence), '[]'::jsonb)
        INTO v_replies
        FROM ticket_replies r
        WHERE r.ticket_id = p_ticket.id
          AND ('read_case_fields' = ANY(v_grant_verbs));
    ELSE
        -- support_masked (default for platform support without grant or platform-only metadata-only case)
        v_summary := CASE
            WHEN p_ticket.clinic_id IS NULL THEN p_ticket.summary
            ELSE '[Masked — active independent support grant required]'
        END;
        v_patient_display := support_gov_mask_text(v_opener_name);
        v_appt_summary := NULL;
        v_replies := '[]'::jsonb;
    END IF;

    RETURN jsonb_build_object(
        'id', p_ticket.id,
        'version', p_ticket.version,
        'public_reference', p_ticket.public_reference,
        'kind', p_ticket.kind,
        'priority', p_ticket.priority,
        'status', p_ticket.status,
        'delivery_status', p_ticket.delivery_status,
        'contact_claimed', v_contact_claimed,
        'contact_evidence', CASE WHEN p_mode IN ('staff', 'support_granted') THEN p_ticket.contact_evidence ELSE NULL END,
        'summary', v_summary,
        'masked', (p_mode = 'support_masked'),
        'viewer_mode', p_mode,
        'clinic_id', p_ticket.clinic_id,
        'branch_id', p_ticket.branch_id,
        'clinic_labels', v_clinic_labels,
        'branch_labels', v_branch_labels,
        'appointment_id', CASE WHEN p_mode = 'support_masked' THEN NULL ELSE p_ticket.appointment_id END,
        'appointment_reference', v_appt_summary,
        'patient_display_name', v_patient_display,
        'assigned_to', p_ticket.assigned_to,
        'assigned_owner_name', v_owner_name,
        'escalated_to', p_ticket.escalated_to,
        'escalated_to_name', v_escalated_name,
        'escalated_at', CASE WHEN p_ticket.escalated_at IS NOT NULL
            THEN to_char(p_ticket.escalated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'due_at', to_char(p_ticket.due_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'is_overdue', v_is_overdue,
        'closed_at', CASE WHEN p_ticket.closed_at IS NOT NULL
            THEN to_char(p_ticket.closed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'fallback_contact', coalesce(p_ticket.fallback_contact, v_fallback_en),
        'fallback_contacts', CASE WHEN v_fallback_ar IS NOT NULL OR v_fallback_en IS NOT NULL
            THEN jsonb_build_object('ar', v_fallback_ar, 'en', v_fallback_en) ELSE NULL END,
        'staffed_hours', v_staffed_hours,
        'active_grant', v_active_grant_json,
        'grants', CASE WHEN p_mode = 'staff' THEN v_grants ELSE '[]'::jsonb END,
        'replies', v_replies,
        'created_at', to_char(p_ticket.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'updated_at', to_char(p_ticket.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

-- =============================================================================
-- 5. Runtime SECURITY DEFINER operations (all prefixed support_gov_)
-- =============================================================================

CREATE FUNCTION support_gov_record_denial(
    p_action text, p_resource_type text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'support_case_create', 'support_case_read', 'support_case_update',
        'support_case_reply', 'support_case_escalate', 'support_grant_create',
        'support_grant_read', 'support_grant_revoke', 'support_activity_read',
        'support_inbox_read', 'support_inbox_ack', 'support_overview_read',
        'support_flag_update', 'support_health_read'
    ) THEN p_action ELSE 'support_case_read' END;
    v_resource text := CASE WHEN p_resource_type IN (
        'support_ticket', 'support_grant', 'notification', 'feature_flag', 'operational_alert', 'user'
    ) THEN p_resource_type ELSE 'support_ticket' END;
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

CREATE FUNCTION support_gov_upsert_routing_config(
    p_clinic uuid, p_branch uuid, p_body jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_roles text[];
    v_default_owner uuid := NULLIF(p_body->>'default_owner_id', '')::uuid;
    v_shift_manager uuid := NULLIF(p_body->>'shift_manager_id', '')::uuid;
    v_staffed_hours jsonb := coalesce(p_body->'staffed_hours', '{"tz":"Africa/Cairo","days":["sat","sun","mon","tue","wed","thu"],"open":"09:00","close":"21:00"}'::jsonb);
    v_fb_ar text := btrim(coalesce(p_body->>'fallback_contact_ar', ''));
    v_fb_en text := btrim(coalesce(p_body->>'fallback_contact_en', ''));
    v_urgent integer := coalesce((p_body->>'urgent_sla_minutes')::integer, 15);
    v_routine integer := coalesce((p_body->>'routine_sla_minutes')::integer, 480);
    v_cfg support_routing_configs%ROWTYPE;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF v_actor.audience = 'staff' THEN
        v_roles := support_gov_clinic_roles(v_actor.actor_id, p_clinic, p_branch);
        IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSIF NOT v_actor.is_platform_admin THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF v_default_owner IS NULL OR v_shift_manager IS NULL
       OR length(v_fb_ar) < 3 OR length(v_fb_en) < 3
       OR v_urgent < 1 OR v_urgent > 120
       OR v_routine < 15 OR v_routine > 2880 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    IF p_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM branches b WHERE b.clinic_id = p_clinic AND b.id = p_branch
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF array_length(support_gov_clinic_roles(v_default_owner, p_clinic, p_branch), 1) IS NULL
       OR array_length(support_gov_clinic_roles(v_shift_manager, p_clinic, p_branch), 1) IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    INSERT INTO support_routing_configs (
        clinic_id, branch_id, default_owner_id, shift_manager_id,
        staffed_hours, fallback_contact_ar, fallback_contact_en,
        urgent_sla_minutes, routine_sla_minutes
    ) VALUES (
        p_clinic, p_branch, v_default_owner, v_shift_manager,
        v_staffed_hours, v_fb_ar, v_fb_en, v_urgent, v_routine
    )
    ON CONFLICT (clinic_id, branch_id) DO UPDATE SET
        default_owner_id = EXCLUDED.default_owner_id,
        shift_manager_id = EXCLUDED.shift_manager_id,
        staffed_hours = EXCLUDED.staffed_hours,
        fallback_contact_ar = EXCLUDED.fallback_contact_ar,
        fallback_contact_en = EXCLUDED.fallback_contact_en,
        urgent_sla_minutes = EXCLUDED.urgent_sla_minutes,
        routine_sla_minutes = EXCLUDED.routine_sla_minutes,
        version = support_routing_configs.version + 1,
        updated_at = clock_timestamp()
    RETURNING * INTO v_cfg;

    PERFORM support_gov_audit_allow(v_actor.actor_id, p_clinic, p_branch, 'support_case_update', 'operational_alert', v_cfg.id, p_request);

    RETURN jsonb_build_object(
        'id', v_cfg.id,
        'clinic_id', v_cfg.clinic_id,
        'branch_id', v_cfg.branch_id,
        'default_owner_id', v_cfg.default_owner_id,
        'shift_manager_id', v_cfg.shift_manager_id,
        'staffed_hours', v_cfg.staffed_hours,
        'fallback_contact_ar', v_cfg.fallback_contact_ar,
        'fallback_contact_en', v_cfg.fallback_contact_en,
        'urgent_sla_minutes', v_cfg.urgent_sla_minutes,
        'routine_sla_minutes', v_cfg.routine_sla_minutes,
        'version', v_cfg.version
    );
END
$$;

CREATE FUNCTION support_gov_get_fallback_contact(
    p_clinic uuid, p_branch uuid, p_locale text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_fb_ar text;
    v_fb_en text;
    v_hours jsonb;
    v_phone text;
BEGIN
    IF p_clinic IS NOT NULL THEN
        SELECT rc.fallback_contact_ar, rc.fallback_contact_en, rc.staffed_hours
        INTO v_fb_ar, v_fb_en, v_hours
        FROM support_routing_configs rc
        WHERE rc.clinic_id = p_clinic
          AND (rc.branch_id = p_branch OR rc.branch_id IS NULL)
        ORDER BY (rc.branch_id IS NOT NULL) DESC
        LIMIT 1;

        IF v_fb_en IS NULL AND p_branch IS NOT NULL THEN
            SELECT b.public_phone INTO v_phone
            FROM branches b WHERE b.clinic_id = p_clinic AND b.id = p_branch AND b.status = 'active';
            IF v_phone IS NOT NULL THEN
                v_fb_ar := 'اتصل مباشرة بالفرع على ' || v_phone;
                v_fb_en := 'Call the clinic branch directly at ' || v_phone;
            END IF;
        END IF;
    END IF;

    RETURN jsonb_build_object(
        'fallback_contact_ar', coalesce(v_fb_ar, 'تواصل مباشرة مع مكتب الاستقبال أو خط دعم CareDesk المعتمد: +20220001900'),
        'fallback_contact_en', coalesce(v_fb_en, 'Contact the clinic reception directly or CareDesk approved support line: +20220001900'),
        'staffed_hours', coalesce(v_hours, '{"tz":"Africa/Cairo","days":["sat","sun","mon","tue","wed","thu"],"open":"09:00","close":"21:00"}'::jsonb)
    );
END
$$;

CREATE FUNCTION support_gov_create_case(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_clinic_id uuid := NULLIF(p_body->>'clinic_id', '')::uuid;
    v_branch_id uuid := NULLIF(p_body->>'branch_id', '')::uuid;
    v_appt_id uuid := NULLIF(p_body->>'appointment_id', '')::uuid;
    v_conv_id uuid := NULLIF(p_body->>'conversation_id', '')::uuid;
    v_kind text := btrim(coalesce(p_body->>'kind', 'handoff'));
    v_priority text := btrim(coalesce(p_body->>'priority', 'routine'));
    v_summary text := btrim(coalesce(p_body->>'summary', ''));
    v_locale text := coalesce(p_body->>'locale', 'en-EG');
    v_channel text := coalesce(p_body->>'delivery_channel', 'in_app');
    v_delivery_disabled boolean := coalesce((p_body->>'delivery_disabled')::boolean, false);
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_roles text[];
    v_replay jsonb;
    v_cfg support_routing_configs%ROWTYPE;
    v_owner_id uuid;
    v_due_at timestamptz;
    v_fallback_text text;
    v_delivery_status text;
    v_notif_status text;
    v_notif_error text;
    v_notif_attempts integer;
    v_ticket support_tickets%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_receipt_body text;
    v_viewer_mode text;
    v_dummy_grant support_grants;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();

    IF v_kind NOT IN ('booking_issue', 'reschedule_help', 'cancellation_help', 'account_help', 'clinic_feedback', 'handoff')
       OR v_priority NOT IN ('urgent', 'routine')
       OR v_channel NOT IN ('in_app', 'sms', 'email', 'whatsapp')
       OR length(v_summary) < 1 OR length(v_summary) > 1000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_branch_id IS NOT NULL AND v_clinic_id IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_kind = 'handoff' AND v_clinic_id IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Verify scope & appointment ownership
    IF v_appt_id IS NOT NULL THEN
        SELECT * INTO v_appt FROM appointments a WHERE a.id = v_appt_id;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF v_actor.audience = 'patient' AND v_appt.patient_id <> v_actor.patient_id THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF (v_clinic_id IS NOT NULL AND v_clinic_id <> v_appt.clinic_id)
           OR (v_branch_id IS NOT NULL AND v_branch_id <> v_appt.branch_id) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_clinic_id := v_appt.clinic_id;
        v_branch_id := v_appt.branch_id;
    END IF;

    IF v_actor.audience = 'staff' THEN
        IF v_clinic_id IS NULL THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_clinic_id, v_branch_id);
        IF array_length(v_roles, 1) IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_viewer_mode := 'staff';
    ELSIF v_actor.audience = 'patient' THEN
        IF v_actor.patient_id IS NULL THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        IF v_branch_id IS NOT NULL AND NOT EXISTS (
            SELECT FROM branches b JOIN clinics c ON c.id = b.clinic_id AND c.status = 'active'
            WHERE b.clinic_id = v_clinic_id AND b.id = v_branch_id AND b.status = 'active'
        ) THEN
            RAISE EXCEPTION 'not_found';
        ELSIF v_clinic_id IS NOT NULL AND NOT EXISTS (
            SELECT FROM clinics c WHERE c.id = v_clinic_id AND c.status = 'active'
        ) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_viewer_mode := 'requester';
    ELSIF v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support) THEN
        IF v_clinic_id IS NOT NULL AND NOT EXISTS (SELECT FROM clinics c WHERE c.id = v_clinic_id) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_viewer_mode := 'support_masked';
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- Idempotency check BEFORE creating any ticket
    SELECT jsonb_build_object(
        'request_digest', ik.request_digest,
        'resource_id', ik.resource_id
    ) INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_clinic_id
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_case_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_ticket FROM support_tickets WHERE id = (v_replay->>'resource_id')::uuid;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'case', support_gov_format_case(v_ticket, v_viewer_mode, v_dummy_grant, v_now)
        );
    END IF;

    -- Require configured fallback owner (or platform support owner for platform-only complaints)
    IF v_clinic_id IS NOT NULL THEN
        SELECT rc.* INTO v_cfg
        FROM support_routing_configs rc
        WHERE rc.clinic_id = v_clinic_id
          AND (rc.branch_id = v_branch_id OR rc.branch_id IS NULL)
        ORDER BY (rc.branch_id IS NOT NULL) DESC
        LIMIT 1;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'fallback_owner_unconfigured';
        END IF;
        -- Verify default owner still has an active membership/grant in this clinic/branch
        IF array_length(support_gov_clinic_roles(v_cfg.default_owner_id, v_clinic_id, v_branch_id), 1) IS NULL THEN
            RAISE EXCEPTION 'fallback_owner_unconfigured';
        END IF;
        v_owner_id := v_cfg.default_owner_id;
        v_due_at := CASE
            WHEN v_priority = 'urgent' THEN v_now + make_interval(mins => v_cfg.urgent_sla_minutes)
            ELSE v_now + make_interval(mins => v_cfg.routine_sla_minutes)
        END;
        v_fallback_text := CASE WHEN v_locale = 'ar-EG' THEN v_cfg.fallback_contact_ar ELSE v_cfg.fallback_contact_en END;
    ELSE
        SELECT ur.user_id INTO v_owner_id
        FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id AND r.scope = 'platform' AND r.enabled
        JOIN users u ON u.id = ur.user_id AND u.status = 'active'
        WHERE ur.clinic_id IS NULL
          AND ur.revoked_at IS NULL
          AND r.code IN ('platform_support', 'platform_super_admin')
        ORDER BY (r.code = 'platform_support') DESC, ur.created_at ASC
        LIMIT 1;
        IF v_owner_id IS NULL THEN
            RAISE EXCEPTION 'fallback_owner_unconfigured';
        END IF;
        v_due_at := CASE
            WHEN v_priority = 'urgent' THEN v_now + interval '15 minutes'
            ELSE v_now + interval '480 minutes'
        END;
        v_fallback_text := CASE WHEN v_locale = 'ar-EG'
            THEN 'خط دعم CareDesk المعتمد: +20220001900'
            ELSE 'CareDesk approved support line: +20220001900'
        END;
    END IF;

    IF v_delivery_disabled THEN
        v_delivery_status := 'failed';
        v_notif_status := 'failed';
        v_notif_error := 'delivery_unavailable';
        v_notif_attempts := 1;
    ELSE
        v_delivery_status := 'saved';
        v_notif_status := 'queued';
        v_notif_error := NULL;
        v_notif_attempts := 0;
    END IF;

    INSERT INTO support_tickets (
        clinic_id, branch_id, appointment_id, conversation_id,
        opened_by, assigned_to, public_reference, kind, priority,
        summary, status, delivery_status, contact_evidence, fallback_contact, due_at
    ) VALUES (
        v_clinic_id, v_branch_id, v_appt_id, v_conv_id,
        v_actor.actor_id, v_owner_id, support_gov_next_ref(), v_kind, v_priority,
        v_summary, 'pending', v_delivery_status, NULL, v_fallback_text, v_due_at
    ) RETURNING * INTO v_ticket;

    v_receipt_body := CASE WHEN v_locale = 'ar-EG'
        THEN 'تم حفظ الحالة برقم متابعة وتعيين مسؤول وموعد استجابة. هذا حفظ للحالة فقط ولا يعني أنه تم التواصل مع المريض بعد.'
        ELSE 'Case saved with a durable reference, named owner, and due time. This confirms persistence only and does not claim patient contact.'
    END;

    INSERT INTO ticket_replies (ticket_id, sequence, audience, visible_sequence, author_id, author_role, body, request_id)
    VALUES (v_ticket.id, 1, 'requester', 1, NULL, 'system', v_receipt_body, p_request);

    INSERT INTO notifications (
        clinic_id, branch_id, user_id, appointment_id, ticket_id,
        channel, template, dedupe_key, deliver_at, status, attempts, error_code
    ) VALUES (
        v_clinic_id, v_branch_id, v_owner_id, v_appt_id, v_ticket.id,
        v_channel, 'support.case_assigned', 'case-intake:' || v_ticket.id::text,
        v_now, v_notif_status, v_notif_attempts, v_notif_error
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, status, request_id
    ) VALUES (
        v_clinic_id, v_branch_id, 'support_case.created', v_ticket.id, v_ticket.version,
        'support-case-created:' || v_ticket.id::text,
        jsonb_build_object(
            'ticket_id', v_ticket.id,
            'public_reference', v_ticket.public_reference,
            'priority', v_ticket.priority,
            'assigned_to', v_ticket.assigned_to,
            'delivery_status', v_ticket.delivery_status
        ),
        'ready', p_request
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_clinic_id, v_branch_id, v_actor.actor_id, 'support_case_create',
        v_key_digest, v_req_digest, v_ticket.id, 201,
        jsonb_build_object('ticket_id', v_ticket.id, 'public_reference', v_ticket.public_reference),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_clinic_id, v_branch_id,
        'support_case_create', 'support_ticket', v_ticket.id, p_request
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'case', support_gov_format_case(v_ticket, v_viewer_mode, v_dummy_grant, v_now)
    );
END
$$;

CREATE FUNCTION support_gov_list_cases(
    p_clinic uuid,
    p_branch uuid,
    p_status text,
    p_overdue_only boolean,
    p_limit integer,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
    v_items jsonb := '[]'::jsonb;
    v_row support_tickets%ROWTYPE;
    v_roles text[];
    v_grant support_grants;
    v_mode text;
    v_dummy support_grants;
BEGIN
    IF p_status IS NOT NULL AND p_status NOT IN ('pending', 'acknowledged', 'resolved', 'cancelled') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_actor FROM support_gov_resolve_actor();

    IF v_actor.audience = 'patient' THEN
        IF v_actor.patient_id IS NULL THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        FOR v_row IN
            SELECT t.* FROM support_tickets t
            WHERE t.opened_by = v_actor.actor_id
              AND (p_clinic IS NULL OR t.clinic_id = p_clinic)
              AND (p_branch IS NULL OR t.branch_id = p_branch)
              AND (p_status IS NULL OR t.status = p_status)
              AND (NOT coalesce(p_overdue_only, false) OR (t.status IN ('pending', 'acknowledged') AND t.due_at <= v_now))
            ORDER BY t.created_at DESC, t.id DESC
            LIMIT v_limit
        LOOP
            v_items := v_items || jsonb_build_array(support_gov_format_case(v_row, 'requester', v_dummy, v_now));
        END LOOP;

    ELSIF v_actor.audience = 'staff' THEN
        IF p_clinic IS NOT NULL THEN
            v_roles := support_gov_clinic_roles(v_actor.actor_id, p_clinic, p_branch);
            IF array_length(v_roles, 1) IS NULL THEN
                RAISE EXCEPTION 'not_found';
            END IF;
        END IF;
        FOR v_row IN
            SELECT t.* FROM support_tickets t
            WHERE t.clinic_id IS NOT NULL
              AND (p_clinic IS NULL OR t.clinic_id = p_clinic)
              AND (p_branch IS NULL OR t.branch_id = p_branch)
              AND (p_status IS NULL OR t.status = p_status)
              AND (NOT coalesce(p_overdue_only, false) OR (t.status IN ('pending', 'acknowledged') AND t.due_at <= v_now))
              AND EXISTS (
                  SELECT FROM user_roles g
                  JOIN clinic_memberships m
                    ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
                   AND m.status = 'active'
                  JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
                  WHERE g.user_id = v_actor.actor_id
                    AND g.clinic_id = t.clinic_id
                    AND g.revoked_at IS NULL
                    AND (
                        (t.branch_id IS NOT NULL AND (g.branch_id = t.branch_id OR (g.branch_id IS NULL AND r.code = 'clinic_owner')))
                        OR (t.branch_id IS NULL AND r.code IN ('clinic_owner', 'clinic_manager'))
                    )
              )
            ORDER BY (t.priority = 'urgent') DESC, t.due_at ASC, t.created_at DESC
            LIMIT v_limit
        LOOP
            v_items := v_items || jsonb_build_array(support_gov_format_case(v_row, 'staff', v_dummy, v_now));
        END LOOP;

    ELSIF v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support) THEN
        FOR v_row IN
            SELECT t.* FROM support_tickets t
            WHERE (p_clinic IS NULL OR t.clinic_id = p_clinic)
              AND (p_branch IS NULL OR t.branch_id = p_branch)
              AND (p_status IS NULL OR t.status = p_status)
              AND (NOT coalesce(p_overdue_only, false) OR (t.status IN ('pending', 'acknowledged') AND t.due_at <= v_now))
            ORDER BY (t.priority = 'urgent') DESC, t.due_at ASC, t.created_at DESC
            LIMIT v_limit
        LOOP
            v_grant := support_gov_active_grant(v_actor.actor_id, v_row.id, v_now);
            v_mode := CASE WHEN v_grant.id IS NOT NULL THEN 'support_granted' ELSE 'support_masked' END;
            v_items := v_items || jsonb_build_array(support_gov_format_case(v_row, v_mode, v_grant, v_now));
        END LOOP;
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    PERFORM support_gov_audit_allow(v_actor.actor_id, p_clinic, p_branch, 'support_case_read', 'support_ticket', NULL, p_request);

    RETURN jsonb_build_object(
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_get_case(p_case_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_roles text[];
    v_grant support_grants;
    v_mode text;
    v_dummy support_grants;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    SELECT * INTO v_ticket FROM support_tickets WHERE id = p_case_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_actor.audience = 'patient' THEN
        IF v_ticket.opened_by <> v_actor.actor_id THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_mode := 'requester';
        v_grant := v_dummy;
    ELSIF v_actor.audience = 'staff' THEN
        IF v_ticket.clinic_id IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id);
        IF array_length(v_roles, 1) IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_mode := 'staff';
        v_grant := v_dummy;
    ELSIF v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support) THEN
        v_grant := support_gov_active_grant(v_actor.actor_id, v_ticket.id, v_now);
        v_mode := CASE WHEN v_grant.id IS NOT NULL THEN 'support_granted' ELSE 'support_masked' END;
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id,
        'support_case_read', 'support_ticket', v_ticket.id, p_request
    );

    RETURN support_gov_format_case(v_ticket, v_mode, v_grant, v_now);
END
$$;

CREATE FUNCTION support_gov_update_case(p_case_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_expected_version integer := (p_body->>'expected_version')::integer;
    v_next_status text := NULLIF(btrim(coalesce(p_body->>'status', '')), '');
    v_next_owner uuid := NULLIF(p_body->>'assigned_to', '')::uuid;
    v_contact jsonb := p_body->'contact_evidence';
    v_res_note text := NULLIF(btrim(coalesce(p_body->>'resolution_note', '')), '');
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_roles text[];
    v_replay jsonb;
    v_mode text;
    v_dummy support_grants;
    v_seq integer;
    v_revoked_count integer := 0;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();

    SELECT * INTO v_ticket FROM support_tickets WHERE id = p_case_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_actor.audience = 'staff' THEN
        IF v_ticket.clinic_id IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id);
        IF array_length(v_roles, 1) IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager', 'receptionist', 'doctor']) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        v_mode := 'staff';
    ELSIF v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support) THEN
        IF v_ticket.clinic_id IS NOT NULL AND NOT v_actor.is_platform_admin THEN
            -- Platform support can update only if assigned or holds active grant
            IF v_ticket.assigned_to IS DISTINCT FROM v_actor.actor_id
               AND (support_gov_active_grant(v_actor.actor_id, v_ticket.id, v_now)).id IS NULL THEN
                RAISE EXCEPTION 'forbidden';
            END IF;
        END IF;
        v_mode := 'support_masked';
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_ticket.clinic_id
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_case_update'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'case', support_gov_format_case(v_ticket, v_mode, v_dummy, v_now)
        );
    END IF;

    IF v_ticket.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_ticket.status IN ('resolved', 'cancelled') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF v_next_status IS NOT NULL THEN
        IF v_next_status NOT IN ('acknowledged', 'resolved', 'cancelled') THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        IF v_ticket.status = 'pending' AND v_next_status NOT IN ('acknowledged', 'resolved', 'cancelled') THEN
            RAISE EXCEPTION 'conflict';
        END IF;
    END IF;

    IF v_next_owner IS NOT NULL THEN
        IF v_ticket.clinic_id IS NOT NULL THEN
            IF array_length(support_gov_clinic_roles(v_next_owner, v_ticket.clinic_id, v_ticket.branch_id), 1) IS NULL THEN
                RAISE EXCEPTION 'validation_error';
            END IF;
        ELSE
            IF NOT EXISTS (
                SELECT FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                WHERE ur.user_id = v_next_owner AND ur.clinic_id IS NULL AND ur.revoked_at IS NULL
                  AND r.code IN ('platform_support', 'platform_super_admin') AND r.enabled
            ) THEN
                RAISE EXCEPTION 'validation_error';
            END IF;
        END IF;
    END IF;

    IF v_contact IS NOT NULL AND jsonb_typeof(v_contact) <> 'null' THEN
        IF jsonb_typeof(v_contact) <> 'object'
           OR NOT (v_contact ?& ARRAY['channel', 'provider_ref', 'contacted_at'])
           OR coalesce(v_contact->>'channel', '') NOT IN ('phone', 'sms', 'email', 'whatsapp', 'in_person', 'in_app')
           OR length(btrim(coalesce(v_contact->>'provider_ref', ''))) < 1 THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
    END IF;

    -- Explicitly revoke active grants BEFORE further updates/notices when closing or reassigning
    IF coalesce(v_next_status, v_ticket.status) IN ('resolved', 'cancelled')
       OR (v_next_owner IS NOT NULL AND v_next_owner IS DISTINCT FROM v_ticket.assigned_to) THEN
        UPDATE support_grants
        SET revoked_at = v_now,
            revoked_by = v_actor.actor_id,
            revoke_reason = CASE
                WHEN coalesce(v_next_status, v_ticket.status) IN ('resolved', 'cancelled') THEN 'ticket_closed'
                ELSE 'ticket_reassigned'
            END,
            updated_at = v_now,
            version = version + 1
        WHERE ticket_id = v_ticket.id
          AND revoked_at IS NULL;
        GET DIAGNOSTICS v_revoked_count = ROW_COUNT;

        IF v_revoked_count > 0 THEN
            INSERT INTO outbox_events (
                clinic_id, branch_id, kind, aggregate_id, aggregate_version,
                event_key, payload, status, request_id
            ) VALUES (
                v_ticket.clinic_id, v_ticket.branch_id, 'support_grant.revoked', v_ticket.id, v_ticket.version + 1,
                'support-grants-revoked:' || v_ticket.id::text || ':' || (v_ticket.version + 1)::text,
                jsonb_build_object('ticket_id', v_ticket.id, 'revoked_count', v_revoked_count),
                'ready', p_request
            );
        END IF;
    END IF;

    UPDATE support_tickets
    SET status = coalesce(v_next_status, status),
        assigned_to = coalesce(v_next_owner, assigned_to),
        contact_evidence = CASE
            WHEN v_contact IS NOT NULL AND jsonb_typeof(v_contact) = 'object' THEN v_contact
            ELSE contact_evidence
        END,
        delivery_status = CASE
            WHEN v_contact IS NOT NULL AND jsonb_typeof(v_contact) = 'object' THEN 'delivered'
            ELSE delivery_status
        END,
        closed_at = CASE
            WHEN coalesce(v_next_status, status) IN ('resolved', 'cancelled') THEN v_now
            ELSE closed_at
        END,
        version = version + 1,
        updated_at = v_now
    WHERE id = v_ticket.id
    RETURNING * INTO v_ticket;

    IF v_res_note IS NOT NULL THEN
        SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM ticket_replies WHERE ticket_id = v_ticket.id;
        INSERT INTO ticket_replies (ticket_id, sequence, audience, author_id, author_role, body, request_id)
        VALUES (v_ticket.id, v_seq, 'requester', v_actor.actor_id, 'staff', v_res_note, p_request);
    END IF;

    IF v_ticket.status IN ('resolved', 'cancelled') THEN
        INSERT INTO outbox_events (
            clinic_id, branch_id, kind, aggregate_id, aggregate_version,
            event_key, payload, status, request_id
        ) VALUES (
            v_ticket.clinic_id, v_ticket.branch_id, 'support_case.closed', v_ticket.id, v_ticket.version,
            'support-case-closed:' || v_ticket.id::text || ':' || v_ticket.version::text,
            jsonb_build_object('ticket_id', v_ticket.id, 'status', v_ticket.status, 'revoked_grants', v_revoked_count),
            'ready', p_request
        );
    END IF;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_ticket.clinic_id, v_ticket.branch_id, v_actor.actor_id, 'support_case_update',
        v_key_digest, v_req_digest, v_ticket.id, 200,
        jsonb_build_object('ticket_id', v_ticket.id, 'status', v_ticket.status, 'version', v_ticket.version),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id,
        'support_case_update', 'support_ticket', v_ticket.id, p_request
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 200,
        'revoked_grants', v_revoked_count,
        'case', support_gov_format_case(v_ticket, v_mode, v_dummy, v_now)
    );
END
$$;

CREATE FUNCTION support_gov_add_reply(p_case_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_expected_version integer := (p_body->>'expected_version')::integer;
    v_audience text := coalesce(p_body->>'audience', 'requester');
    v_text text := btrim(coalesce(p_body->>'body', ''));
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_roles text[];
    v_replay jsonb;
    v_author_role text;
    v_mode text;
    v_grant support_grants;
    v_dummy support_grants;
    v_seq integer;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();

    IF v_audience NOT IN ('requester', 'internal') OR length(v_text) < 1 OR length(v_text) > 2000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_ticket FROM support_tickets WHERE id = p_case_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_actor.audience = 'patient' THEN
        IF v_ticket.opened_by <> v_actor.actor_id THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF v_audience = 'internal' THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        v_author_role := 'patient';
        v_mode := 'requester';
        v_grant := v_dummy;
    ELSIF v_actor.audience = 'staff' THEN
        IF v_ticket.clinic_id IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id);
        IF array_length(v_roles, 1) IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_author_role := 'staff';
        v_mode := 'staff';
        v_grant := v_dummy;
    ELSIF v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support) THEN
        IF v_ticket.clinic_id IS NOT NULL THEN
            v_grant := support_gov_active_grant(v_actor.actor_id, v_ticket.id, v_now);
            IF v_grant.id IS NULL AND NOT v_actor.is_platform_admin THEN
                RAISE EXCEPTION 'forbidden';
            END IF;
            v_mode := CASE WHEN v_grant.id IS NOT NULL THEN 'support_granted' ELSE 'support_masked' END;
        ELSE
            v_mode := 'support_masked';
            v_grant := v_dummy;
        END IF;
        v_author_role := 'staff';
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_ticket.clinic_id
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_case_reply'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'case', support_gov_format_case(v_ticket, v_mode, v_grant, v_now)
        );
    END IF;

    IF v_ticket.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_ticket.status IN ('resolved', 'cancelled') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM ticket_replies WHERE ticket_id = v_ticket.id;

    INSERT INTO ticket_replies (ticket_id, sequence, audience, author_id, author_role, body, request_id)
    VALUES (v_ticket.id, v_seq, v_audience, v_actor.actor_id, v_author_role, v_text, p_request);

    UPDATE support_tickets
    SET version = version + 1, updated_at = v_now
    WHERE id = v_ticket.id
    RETURNING * INTO v_ticket;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_ticket.clinic_id, v_ticket.branch_id, v_actor.actor_id, 'support_case_reply',
        v_key_digest, v_req_digest, v_ticket.id, 201,
        jsonb_build_object('ticket_id', v_ticket.id, 'sequence', v_seq, 'audience', v_audience),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id,
        'support_case_reply', 'support_ticket', v_ticket.id, p_request
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'case', support_gov_format_case(v_ticket, v_mode, v_grant, v_now)
    );
END
$$;

CREATE FUNCTION support_gov_escalate_overdue(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_as_of timestamptz := coalesce(NULLIF(p_body->>'as_of', '')::timestamptz, v_now);
    v_clinic uuid := NULLIF(p_body->>'clinic_id', '')::uuid;
    v_branch uuid := NULLIF(p_body->>'branch_id', '')::uuid;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_roles text[];
    v_replay jsonb;
    v_row support_tickets%ROWTYPE;
    v_manager uuid;
    v_manager_name text;
    v_escalated jsonb := '[]'::jsonb;
    v_count integer := 0;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();

    IF v_actor.audience = 'staff' THEN
        IF v_clinic IS NULL THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_clinic, v_branch);
        IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSIF NOT (v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support)) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'result', ik.result)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_clinic
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_case_escalate'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN (v_replay->'result') || jsonb_build_object('replayed', true);
    END IF;

    FOR v_row IN
        SELECT t.* FROM support_tickets t
        WHERE t.status IN ('pending', 'acknowledged')
          AND t.due_at <= v_as_of
          AND t.escalated_at IS NULL
          AND (v_clinic IS NULL OR t.clinic_id = v_clinic)
          AND (v_branch IS NULL OR t.branch_id = v_branch)
        ORDER BY t.due_at ASC
        FOR UPDATE
    LOOP
        v_manager := NULL;
        IF v_row.clinic_id IS NOT NULL THEN
            SELECT rc.shift_manager_id INTO v_manager
            FROM support_routing_configs rc
            WHERE rc.clinic_id = v_row.clinic_id
              AND (rc.branch_id = v_row.branch_id OR rc.branch_id IS NULL)
            ORDER BY (rc.branch_id IS NOT NULL) DESC
            LIMIT 1;
        ELSE
            SELECT ur.user_id INTO v_manager
            FROM user_roles ur JOIN roles r ON r.id = ur.role_id
            WHERE ur.clinic_id IS NULL AND ur.revoked_at IS NULL
              AND r.code = 'platform_super_admin' AND r.enabled
            LIMIT 1;
        END IF;

        IF v_manager IS NULL THEN
            CONTINUE;
        END IF;

        SELECT u.display_name INTO v_manager_name FROM users u WHERE u.id = v_manager;

        UPDATE support_tickets
        SET escalated_to = v_manager,
            escalated_at = v_now,
            version = version + 1,
            updated_at = v_now
        WHERE id = v_row.id
        RETURNING * INTO v_row;

        INSERT INTO notifications (
            clinic_id, branch_id, user_id, appointment_id, ticket_id,
            channel, template, dedupe_key, deliver_at, status
        ) VALUES (
            v_row.clinic_id, v_row.branch_id, v_manager, v_row.appointment_id, v_row.id,
            'in_app', 'support.case_overdue_escalation', 'case-overdue:' || v_row.id::text,
            v_now, 'queued'
        ) ON CONFLICT (clinic_id, dedupe_key) DO NOTHING;

        INSERT INTO outbox_events (
            clinic_id, branch_id, kind, aggregate_id, aggregate_version,
            event_key, payload, status, request_id
        ) VALUES (
            v_row.clinic_id, v_row.branch_id, 'support_case.escalated', v_row.id, v_row.version,
            'support-case-escalated:' || v_row.id::text,
            jsonb_build_object('ticket_id', v_row.id, 'escalated_to', v_manager, 'due_at', v_row.due_at),
            'ready', p_request
        ) ON CONFLICT (clinic_id, event_key) DO NOTHING;

        PERFORM support_gov_audit_allow(
            v_actor.actor_id, v_row.clinic_id, v_row.branch_id,
            'support_case_escalate', 'support_ticket', v_row.id, p_request
        );

        v_escalated := v_escalated || jsonb_build_array(jsonb_build_object(
            'id', v_row.id,
            'public_reference', v_row.public_reference,
            'escalated_to', v_manager,
            'escalated_to_name', v_manager_name,
            'due_at', to_char(v_row.due_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'escalated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'version', v_row.version
        ));
        v_count := v_count + 1;
    END LOOP;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_clinic, v_branch, v_actor.actor_id, 'support_case_escalate',
        v_key_digest, v_req_digest, NULL, 200,
        jsonb_build_object('escalated_count', v_count, 'items', v_escalated),
        v_now + interval '48 hours'
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'escalated_count', v_count,
        'items', v_escalated
    );
END
$$;

CREATE FUNCTION support_gov_create_grant(p_case_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_target_user uuid := NULLIF(p_body->>'user_id', '')::uuid;
    v_verbs jsonb := p_body->'verbs';
    v_fields jsonb := p_body->'fields';
    v_reason text := btrim(coalesce(p_body->>'reason', ''));
    v_ttl integer := (p_body->>'ttl_minutes')::integer;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_roles text[];
    v_replay jsonb;
    v_grant support_grants%ROWTYPE;
    v_verb text;
    v_field text;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();

    SELECT * INTO v_ticket FROM support_tickets WHERE id = p_case_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Platform-only tickets stay strictly metadata-only (no field-level grant allowed!)
    IF v_ticket.clinic_id IS NULL THEN
        RAISE EXCEPTION 'platform_ticket_metadata_only';
    END IF;

    IF v_ticket.status NOT IN ('pending', 'acknowledged') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    -- Approver authority: platform_super_admin OR clinic_owner/clinic_manager for this clinic
    IF v_actor.audience = 'platform' THEN
        IF NOT v_actor.is_platform_admin THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSIF v_actor.audience = 'staff' THEN
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id);
        IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- Fresh MFA step-up required (<= 15 minutes)
    IF v_actor.mfa_at IS NULL OR v_actor.mfa_at < v_now - interval '15 minutes' THEN
        RAISE EXCEPTION 'mfa_required';
    END IF;

    -- Independent approval required (self-approval forbidden)
    IF v_target_user IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_target_user = v_actor.actor_id THEN
        RAISE EXCEPTION 'self_approval_forbidden';
    END IF;

    -- Target must be an active platform_support operator
    IF NOT EXISTS (
        SELECT FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        JOIN users u ON u.id = ur.user_id AND u.status = 'active'
        WHERE ur.user_id = v_target_user
          AND ur.clinic_id IS NULL
          AND ur.revoked_at IS NULL
          AND r.code = 'platform_support'
          AND r.scope = 'platform'
          AND r.enabled
    ) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    IF v_ttl IS NULL OR v_ttl < 1 OR v_ttl > 30
       OR length(v_reason) < 3 OR length(v_reason) > 500
       OR v_verbs IS NULL OR jsonb_typeof(v_verbs) <> 'array' OR jsonb_array_length(v_verbs) = 0
       OR v_fields IS NULL OR jsonb_typeof(v_fields) <> 'array' OR jsonb_array_length(v_fields) = 0 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    FOR v_verb IN SELECT jsonb_array_elements_text(v_verbs) LOOP
        IF v_verb NOT IN ('read_case_fields', 'read_audit_metadata', 'read_appointment_summary') THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
    END LOOP;
    FOR v_field IN SELECT jsonb_array_elements_text(v_fields) LOOP
        IF v_field NOT IN ('patient_display_name', 'appointment_reference', 'branch_contact', 'delivery_status', 'audit_metadata') THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
    END LOOP;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'resource_id', ik.resource_id)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_ticket.clinic_id
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_grant_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_grant FROM support_grants WHERE id = (v_replay->>'resource_id')::uuid;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'grant', jsonb_build_object(
                'id', v_grant.id,
                'clinic_id', v_grant.clinic_id,
                'branch_id', v_grant.branch_id,
                'ticket_id', v_grant.ticket_id,
                'user_id', v_grant.user_id,
                'approver_id', v_grant.approver_id,
                'scope', v_grant.scope,
                'reason', v_grant.reason,
                'expires_at', to_char(v_grant.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'revoked_at', CASE WHEN v_grant.revoked_at IS NOT NULL
                    THEN to_char(v_grant.revoked_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
            )
        );
    END IF;

    INSERT INTO support_grants (
        created_at, updated_at, clinic_id, branch_id, user_id, ticket_id, approver_id,
        scope, reason, expires_at
    ) VALUES (
        v_now, v_now, v_ticket.clinic_id, v_ticket.branch_id, v_target_user, v_ticket.id, v_actor.actor_id,
        jsonb_build_object('verbs', v_verbs, 'fields', v_fields),
        v_reason,
        v_now + make_interval(mins => v_ttl)
    ) RETURNING * INTO v_grant;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_ticket.clinic_id, v_ticket.branch_id, v_actor.actor_id, 'support_grant_create',
        v_key_digest, v_req_digest, v_grant.id, 201,
        jsonb_build_object('grant_id', v_grant.id, 'ticket_id', v_ticket.id),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_ticket.clinic_id, v_ticket.branch_id,
        'support_grant_create', 'support_grant', v_grant.id, p_request
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'grant', jsonb_build_object(
            'id', v_grant.id,
            'clinic_id', v_grant.clinic_id,
            'branch_id', v_grant.branch_id,
            'ticket_id', v_grant.ticket_id,
            'user_id', v_grant.user_id,
            'approver_id', v_grant.approver_id,
            'scope', v_grant.scope,
            'reason', v_grant.reason,
            'expires_at', to_char(v_grant.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'revoked_at', NULL
        )
    );
END
$$;

CREATE FUNCTION support_gov_revoke_grant(p_grant_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_grant support_grants%ROWTYPE;
    v_reason text := coalesce(NULLIF(btrim(coalesce(p_body->>'reason', '')), ''), 'manual_revocation');
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_roles text[];
    v_replay jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    SELECT * INTO v_grant FROM support_grants WHERE id = p_grant_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_actor.audience = 'platform' THEN
        IF NOT v_actor.is_platform_admin AND v_grant.user_id <> v_actor.actor_id THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSIF v_actor.audience = 'staff' THEN
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_grant.clinic_id, v_grant.branch_id);
        IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_grant.clinic_id
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_grant_revoke'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'grant_id', v_grant.id,
            'revoked_at', to_char(v_grant.revoked_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        );
    END IF;

    UPDATE support_grants
    SET revoked_at = coalesce(revoked_at, v_now),
        revoked_by = coalesce(revoked_by, v_actor.actor_id),
        revoke_reason = coalesce(revoke_reason, v_reason),
        updated_at = v_now,
        version = version + 1
    WHERE id = v_grant.id
    RETURNING * INTO v_grant;

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, status, request_id
    ) VALUES (
        v_grant.clinic_id, v_grant.branch_id, 'support_grant.revoked', v_grant.id, v_grant.version,
        'support-grant-revoked:' || v_grant.id::text || ':' || v_grant.version::text,
        jsonb_build_object('grant_id', v_grant.id, 'ticket_id', v_grant.ticket_id, 'reason', v_reason),
        'ready', p_request
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_grant.clinic_id, v_grant.branch_id, v_actor.actor_id, 'support_grant_revoke',
        v_key_digest, v_req_digest, v_grant.id, 200,
        jsonb_build_object('grant_id', v_grant.id),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_grant.clinic_id, v_grant.branch_id,
        'support_grant_revoke', 'support_grant', v_grant.id, p_request
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'grant_id', v_grant.id,
        'ticket_id', v_grant.ticket_id,
        'revoked_at', to_char(v_grant.revoked_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'revoke_reason', v_grant.revoke_reason
    );
END
$$;

CREATE FUNCTION support_gov_process_notification_retry(
    p_notification_id uuid, p_body jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_notif notifications%ROWTYPE;
    v_provider_outcome text := coalesce(p_body->>'provider_outcome', 'delivered');
    v_provider_ref text := NULLIF(btrim(coalesce(p_body->>'provider_ref', '')), '');
    v_error_code text := NULLIF(btrim(coalesce(p_body->>'error_code', '')), '');
    v_appt_status text;
    v_patient_id uuid;
    v_consent_json jsonb;
    v_consent_allowed boolean := true;
    v_roles text[];
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    SELECT * INTO v_notif FROM notifications WHERE id = p_notification_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_actor.audience = 'staff' THEN
        IF v_notif.clinic_id IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_roles := support_gov_clinic_roles(v_actor.actor_id, v_notif.clinic_id, v_notif.branch_id);
        IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSIF NOT (v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support)) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF v_notif.status IN ('delivered', 'skipped') THEN
        RETURN jsonb_build_object(
            'id', v_notif.id,
            'status', v_notif.status,
            'attempts', v_notif.attempts,
            'provider_ref', v_notif.provider_ref,
            'error_code', v_notif.error_code
        );
    END IF;

    -- T12: Re-check visit cancellation and patient opt-out consent BEFORE retrying delivery
    IF v_notif.appointment_id IS NOT NULL THEN
        SELECT a.status INTO v_appt_status FROM appointments a WHERE a.id = v_notif.appointment_id;
        IF v_appt_status IN ('cancelled', 'completed', 'no_show', 'expired') THEN
            UPDATE notifications
            SET status = 'skipped', error_code = 'visit_cancelled_or_closed', updated_at = v_now, version = version + 1
            WHERE id = v_notif.id
            RETURNING * INTO v_notif;
            RETURN jsonb_build_object(
                'id', v_notif.id, 'status', v_notif.status, 'attempts', v_notif.attempts,
                'provider_ref', v_notif.provider_ref, 'error_code', v_notif.error_code
            );
        END IF;
    END IF;

    IF v_notif.clinic_patient_id IS NOT NULL THEN
        SELECT cp.patient_id INTO v_patient_id
        FROM clinic_patients cp
        WHERE cp.id = v_notif.clinic_patient_id;
    ELSIF v_notif.user_id IS NOT NULL THEN
        SELECT p.id INTO v_patient_id FROM patients p WHERE p.user_id = v_notif.user_id;
    END IF;

    IF v_patient_id IS NOT NULL AND v_notif.channel <> 'in_app' THEN
        SELECT privacy_check_send_permitted(v_patient_id, 'reminders') INTO v_consent_json;
        v_consent_allowed := coalesce((v_consent_json->>'permitted')::boolean, false);
        IF NOT v_consent_allowed THEN
            UPDATE notifications
            SET status = 'skipped', error_code = 'recipient_opted_out', updated_at = v_now, version = version + 1
            WHERE id = v_notif.id
            RETURNING * INTO v_notif;
            RETURN jsonb_build_object(
                'id', v_notif.id, 'status', v_notif.status, 'attempts', v_notif.attempts,
                'provider_ref', v_notif.provider_ref, 'error_code', v_notif.error_code
            );
        END IF;
    END IF;

    IF v_provider_outcome = 'delivered' THEN
        IF v_provider_ref IS NULL THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        UPDATE notifications
        SET status = 'delivered',
            attempts = attempts + 1,
            provider_ref = v_provider_ref,
            error_code = NULL,
            updated_at = v_now,
            version = version + 1
        WHERE id = v_notif.id
        RETURNING * INTO v_notif;
        IF v_notif.ticket_id IS NOT NULL THEN
            UPDATE support_tickets
            SET delivery_status = 'delivered', updated_at = v_now
            WHERE id = v_notif.ticket_id;
        END IF;
    ELSE
        UPDATE notifications
        SET attempts = attempts + 1,
            status = CASE WHEN attempts + 1 >= 3 THEN 'exhausted' ELSE 'failed' END,
            error_code = coalesce(v_error_code, 'provider_error'),
            updated_at = v_now,
            version = version + 1
        WHERE id = v_notif.id
        RETURNING * INTO v_notif;
        IF v_notif.ticket_id IS NOT NULL THEN
            UPDATE support_tickets
            SET delivery_status = v_notif.status, updated_at = v_now
            WHERE id = v_notif.ticket_id;
        END IF;
    END IF;

    PERFORM support_gov_audit_allow(
        v_actor.actor_id, v_notif.clinic_id, v_notif.branch_id,
        'support_inbox_ack', 'notification', v_notif.id, p_request
    );

    RETURN jsonb_build_object(
        'id', v_notif.id,
        'status', v_notif.status,
        'attempts', v_notif.attempts,
        'provider_ref', v_notif.provider_ref,
        'error_code', v_notif.error_code
    );
END
$$;

CREATE FUNCTION support_gov_list_branch_alerts(
    p_clinic uuid, p_branch uuid, p_limit integer, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
    v_roles text[];
    v_items jsonb := '[]'::jsonb;
    v_row notifications%ROWTYPE;
    v_ticket_ref text;
    v_fallback jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF v_actor.audience <> 'staff' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_roles := support_gov_clinic_roles(v_actor.actor_id, p_clinic, p_branch);
    IF array_length(v_roles, 1) IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    FOR v_row IN
        SELECT n.* FROM notifications n
        WHERE n.clinic_id = p_clinic
          AND (n.branch_id = p_branch OR n.branch_id IS NULL)
          AND (
              n.user_id = v_actor.actor_id
              OR v_roles && ARRAY['clinic_owner', 'clinic_manager', 'receptionist']
          )
        ORDER BY n.created_at DESC, n.id DESC
        LIMIT v_limit
    LOOP
        v_ticket_ref := NULL;
        IF v_row.ticket_id IS NOT NULL THEN
            SELECT t.public_reference INTO v_ticket_ref FROM support_tickets t WHERE t.id = v_row.ticket_id;
        END IF;
        v_items := v_items || jsonb_build_array(jsonb_build_object(
            'id', v_row.id,
            'ticket_id', v_row.ticket_id,
            'ticket_reference', v_ticket_ref,
            'appointment_id', v_row.appointment_id,
            'channel', v_row.channel,
            'template', v_row.template,
            'status', v_row.status,
            'attempts', v_row.attempts,
            'provider_ref', v_row.provider_ref,
            'error_code', v_row.error_code,
            'read_at', CASE WHEN v_row.read_at IS NOT NULL
                THEN to_char(v_row.read_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
            'deliver_at', to_char(v_row.deliver_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'created_at', to_char(v_row.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ));
    END LOOP;

    v_fallback := support_gov_get_fallback_contact(p_clinic, p_branch, 'en-EG');
    PERFORM support_gov_audit_allow(v_actor.actor_id, p_clinic, p_branch, 'support_inbox_read', 'notification', NULL, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'roles', to_jsonb(v_roles),
        'routing', v_fallback,
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_ack_branch_alert(
    p_clinic uuid, p_branch uuid, p_alert_id uuid, p_body jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_roles text[];
    v_notif notifications%ROWTYPE;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF v_actor.audience <> 'staff' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    -- T09: Re-verify active branch membership on EVERY notice follow/ack
    v_roles := support_gov_clinic_roles(v_actor.actor_id, p_clinic, p_branch);
    IF array_length(v_roles, 1) IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_notif
    FROM notifications n
    WHERE n.id = p_alert_id
      AND n.clinic_id = p_clinic
      AND (n.branch_id = p_branch OR n.branch_id IS NULL)
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_alert_ack'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'id', v_notif.id,
            'read_at', to_char(v_notif.read_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        );
    END IF;

    UPDATE notifications
    SET read_at = coalesce(read_at, v_now),
        updated_at = v_now,
        version = version + 1
    WHERE id = v_notif.id
    RETURNING * INTO v_notif;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_actor.actor_id, 'support_alert_ack',
        v_key_digest, v_req_digest, v_notif.id, 200,
        jsonb_build_object('notification_id', v_notif.id),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(v_actor.actor_id, p_clinic, p_branch, 'support_inbox_ack', 'notification', v_notif.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'id', v_notif.id,
        'ticket_id', v_notif.ticket_id,
        'status', v_notif.status,
        'read_at', to_char(v_notif.read_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_list_clinic_audit(
    p_clinic uuid, p_branch uuid, p_actor_filter uuid, p_limit integer, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
    v_roles text[];
    v_items jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF v_actor.audience <> 'staff' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_roles := support_gov_clinic_roles(v_actor.actor_id, p_clinic, p_branch);
    IF array_length(v_roles, 1) IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF NOT (v_roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT coalesce(jsonb_agg(row_json ORDER BY created_at DESC), '[]'::jsonb)
    INTO v_items
    FROM (
        SELECT
            al.created_at,
            jsonb_build_object(
                'id', al.id,
                'created_at', to_char(al.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'actor_id', al.actor_id,
                'actor_name', u.display_name,
                'branch_id', al.branch_id,
                'action', al.action,
                'resource_type', al.resource_type,
                'resource_id', al.resource_id,
                'result', al.result,
                'reason_code', al.reason_code,
                'request_id', al.request_id
            ) AS row_json
        FROM audit_logs al
        LEFT JOIN users u ON u.id = al.actor_id
        WHERE al.clinic_id = p_clinic
          AND (p_branch IS NULL OR al.branch_id = p_branch)
          AND (p_actor_filter IS NULL OR al.actor_id = p_actor_filter)
        ORDER BY al.created_at DESC, al.id DESC
        LIMIT v_limit
    ) sub;

    PERFORM support_gov_audit_allow(v_actor.actor_id, p_clinic, p_branch, 'support_activity_read', 'operational_alert', NULL, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_admin_overview(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_pending_verifications integer;
    v_active_clinics integer;
    v_suspended_clinics integer;
    v_open_cases integer;
    v_overdue_cases integer;
    v_failed_deliveries integer;
    v_active_grants integer;
    v_open_privacy integer;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF NOT (v_actor.audience = 'platform' AND v_actor.is_platform_admin) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT count(*) INTO v_pending_verifications FROM verifications WHERE status = 'pending';
    SELECT count(*) FILTER (WHERE status = 'active'), count(*) FILTER (WHERE status = 'suspended')
    INTO v_active_clinics, v_suspended_clinics FROM clinics;
    SELECT
        count(*) FILTER (WHERE status IN ('pending', 'acknowledged')),
        count(*) FILTER (WHERE status IN ('pending', 'acknowledged') AND due_at <= v_now),
        count(*) FILTER (WHERE delivery_status IN ('failed', 'exhausted'))
    INTO v_open_cases, v_overdue_cases, v_failed_deliveries
    FROM support_tickets;
    SELECT count(*) INTO v_active_grants FROM support_grants WHERE revoked_at IS NULL AND expires_at > v_now;
    SELECT count(*) INTO v_open_privacy FROM privacy_requests WHERE status IN ('submitted', 'in_review', 'deferred');

    PERFORM support_gov_audit_allow(v_actor.actor_id, NULL, NULL, 'support_overview_read', 'operational_alert', NULL, p_request);

    RETURN jsonb_build_object(
        'masked', true,
        'aggregates', jsonb_build_object(
            'pending_verifications', v_pending_verifications,
            'active_clinics', v_active_clinics,
            'suspended_clinics', v_suspended_clinics,
            'open_support_cases', v_open_cases,
            'overdue_support_cases', v_overdue_cases,
            'failed_delivery_cases', v_failed_deliveries,
            'active_support_grants', v_active_grants,
            'open_privacy_requests', v_open_privacy
        ),
        'linked_surfaces', jsonb_build_array(
            jsonb_build_object('code', 'A02', 'path', '/admin/clinics'),
            jsonb_build_object('code', 'A03', 'path', '/admin/doctors'),
            jsonb_build_object('code', 'A13', 'path', '/admin/privacy'),
            jsonb_build_object('code', 'S01', 'path', '/admin/support')
        ),
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_admin_health(p_ai_available boolean, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_queued integer;
    v_failed integer;
    v_exhausted integer;
    v_overdue integer;
    v_outbox_ready integer;
    v_outbox_dead integer;
    v_incidents jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF NOT (v_actor.audience = 'platform' AND (v_actor.is_platform_admin OR v_actor.is_platform_support)) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT
        count(*) FILTER (WHERE status = 'queued'),
        count(*) FILTER (WHERE status = 'failed'),
        count(*) FILTER (WHERE status = 'exhausted')
    INTO v_queued, v_failed, v_exhausted
    FROM notifications;

    SELECT count(*) INTO v_overdue
    FROM support_tickets WHERE status IN ('pending', 'acknowledged') AND due_at <= v_now;

    SELECT
        count(*) FILTER (WHERE status = 'ready'),
        count(*) FILTER (WHERE status = 'dead')
    INTO v_outbox_ready, v_outbox_dead
    FROM outbox_events;

    IF NOT coalesce(p_ai_available, false) THEN
        v_incidents := v_incidents || jsonb_build_array(jsonb_build_object(
            'code', 'ai_assistant_unavailable',
            'component', 'ai_assistant',
            'severity', 'warning',
            'booking_impacted', false
        ));
    END IF;
    IF v_exhausted > 0 OR v_failed > 0 THEN
        v_incidents := v_incidents || jsonb_build_array(jsonb_build_object(
            'code', 'notification_delivery_degraded',
            'component', 'notification_worker',
            'severity', CASE WHEN v_exhausted > 0 THEN 'critical' ELSE 'warning' END,
            'failed_count', v_failed,
            'exhausted_count', v_exhausted
        ));
    END IF;
    IF v_overdue > 0 THEN
        v_incidents := v_incidents || jsonb_build_array(jsonb_build_object(
            'code', 'support_sla_overdue',
            'component', 'support_governance',
            'severity', 'warning',
            'overdue_count', v_overdue
        ));
    END IF;

    PERFORM support_gov_audit_allow(v_actor.actor_id, NULL, NULL, 'support_health_read', 'operational_alert', NULL, p_request);

    RETURN jsonb_build_object(
        'components', jsonb_build_object(
            'database', jsonb_build_object('status', 'operational'),
            'booking_authority', jsonb_build_object('status', 'operational'),
            'ai_assistant', jsonb_build_object('status', CASE WHEN coalesce(p_ai_available, false) THEN 'operational' ELSE 'degraded' END),
            'notification_worker', jsonb_build_object(
                'status', CASE WHEN v_exhausted > 0 THEN 'degraded' WHEN v_failed > 0 THEN 'warning' ELSE 'operational' END,
                'queued', v_queued,
                'failed', v_failed,
                'exhausted', v_exhausted
            ),
            'outbox', jsonb_build_object('ready', v_outbox_ready, 'dead', v_outbox_dead)
        ),
        'incidents', v_incidents,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_list_flags(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_items jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF NOT (v_actor.audience = 'platform' AND v_actor.is_platform_admin) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', f.id,
        'version', f.version,
        'clinic_id', f.clinic_id,
        'key', f.key,
        'enabled', f.enabled,
        'audience', f.audience,
        'expires_at', CASE WHEN f.expires_at IS NOT NULL
            THEN to_char(f.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'changed_by', f.changed_by,
        'updated_at', to_char(f.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'platform_kill_switch_blocked', (
            f.clinic_id IS NOT NULL AND EXISTS (
                SELECT FROM feature_flags g
                WHERE g.clinic_id IS NULL AND g.key = f.key AND g.enabled = false
            )
        )
    ) ORDER BY f.key ASC, (f.clinic_id IS NULL) DESC), '[]'::jsonb)
    INTO v_items
    FROM feature_flags f;

    PERFORM support_gov_audit_allow(v_actor.actor_id, NULL, NULL, 'support_overview_read', 'feature_flag', NULL, p_request);

    RETURN jsonb_build_object(
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_upsert_flag(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_clinic uuid := NULLIF(p_body->>'clinic_id', '')::uuid;
    v_key text := btrim(coalesce(p_body->>'key', ''));
    v_enabled boolean := (p_body->>'enabled')::boolean;
    v_audience jsonb := coalesce(p_body->'audience', '{}'::jsonb);
    v_expires timestamptz := NULLIF(p_body->>'expires_at', '')::timestamptz;
    v_requested_by uuid := NULLIF(p_body->>'requested_by', '')::uuid;
    v_reason text := btrim(coalesce(p_body->>'reason', ''));
    v_expected_version integer := NULLIF(p_body->>'expected_version', '')::integer;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_existing feature_flags%ROWTYPE;
    v_flag feature_flags%ROWTYPE;
    v_replay jsonb;
    v_aud_text text;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF NOT (v_actor.audience = 'platform' AND v_actor.is_platform_admin) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_actor.mfa_at IS NULL OR v_actor.mfa_at < v_now - interval '15 minutes' THEN
        RAISE EXCEPTION 'mfa_required';
    END IF;

    IF v_key !~ '^[a-z0-9._-]+$' OR v_enabled IS NULL OR length(v_reason) < 3 OR length(v_reason) > 500 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    v_aud_text := lower(v_key || ' ' || v_audience::text);
    IF v_aud_text ~ '(secret|password|token|api_key|private_key)' THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Independent approval check for unsafe changes (enabling global/pilot flags or dual-control requests)
    IF v_requested_by IS NOT NULL AND v_requested_by = v_actor.actor_id THEN
        RAISE EXCEPTION 'self_approval_forbidden';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'resource_id', ik.resource_id)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NOT DISTINCT FROM v_clinic
      AND ik.actor_id = v_actor.actor_id
      AND ik.operation = 'support_flag_update'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_flag FROM feature_flags WHERE id = (v_replay->>'resource_id')::uuid;
        RETURN jsonb_build_object(
            'replayed', true,
            'flag', jsonb_build_object(
                'id', v_flag.id, 'version', v_flag.version, 'clinic_id', v_flag.clinic_id,
                'key', v_flag.key, 'enabled', v_flag.enabled, 'audience', v_flag.audience,
                'changed_by', v_flag.changed_by
            )
        );
    END IF;

    -- Platform kill switch wins: cannot enable a clinic flag when global flag is disabled
    IF v_clinic IS NOT NULL AND v_enabled = true THEN
        IF EXISTS (
            SELECT FROM feature_flags g
            WHERE g.clinic_id IS NULL AND g.key = v_key AND g.enabled = false
        ) THEN
            RAISE EXCEPTION 'platform_kill_switch_active';
        END IF;
    END IF;

    SELECT * INTO v_existing
    FROM feature_flags f
    WHERE f.clinic_id IS NOT DISTINCT FROM v_clinic
      AND f.key = v_key
    FOR UPDATE;

    IF FOUND THEN
        IF v_expected_version IS NOT NULL AND v_existing.version <> v_expected_version THEN
            RAISE EXCEPTION 'stale_revision';
        END IF;
        UPDATE feature_flags
        SET enabled = v_enabled,
            audience = v_audience,
            expires_at = v_expires,
            changed_by = v_actor.actor_id,
            version = version + 1,
            updated_at = v_now
        WHERE id = v_existing.id
        RETURNING * INTO v_flag;
    ELSE
        INSERT INTO feature_flags (clinic_id, key, enabled, audience, expires_at, changed_by)
        VALUES (v_clinic, v_key, v_enabled, v_audience, v_expires, v_actor.actor_id)
        RETURNING * INTO v_flag;
    END IF;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        v_clinic, NULL, v_actor.actor_id, 'support_flag_update',
        v_key_digest, v_req_digest, v_flag.id, 200,
        jsonb_build_object('flag_id', v_flag.id, 'key', v_flag.key, 'enabled', v_flag.enabled),
        v_now + interval '48 hours'
    );

    PERFORM support_gov_audit_allow(v_actor.actor_id, v_clinic, NULL, 'support_flag_update', 'feature_flag', v_flag.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'flag', jsonb_build_object(
            'id', v_flag.id,
            'version', v_flag.version,
            'clinic_id', v_flag.clinic_id,
            'key', v_flag.key,
            'enabled', v_flag.enabled,
            'audience', v_flag.audience,
            'expires_at', CASE WHEN v_flag.expires_at IS NOT NULL
                THEN to_char(v_flag.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
            'changed_by', v_flag.changed_by
        )
    );
END
$$;

CREATE FUNCTION support_gov_admin_audit(
    p_clinic uuid, p_ticket uuid, p_limit integer, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
    v_grant support_grants;
    v_verbs text[];
    v_filter_clinic uuid := p_clinic;
    v_items jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF v_actor.audience <> 'platform' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF v_actor.is_platform_admin THEN
        NULL;
    ELSIF v_actor.is_platform_support THEN
        IF p_ticket IS NULL THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        v_grant := support_gov_active_grant(v_actor.actor_id, p_ticket, v_now);
        IF v_grant.id IS NULL THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        SELECT coalesce(array_agg(x), ARRAY[]::text[]) INTO v_verbs
        FROM jsonb_array_elements_text(v_grant.scope->'verbs') AS x;
        IF NOT ('read_audit_metadata' = ANY(v_verbs)) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        v_filter_clinic := v_grant.clinic_id;
    ELSE
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT coalesce(jsonb_agg(row_json ORDER BY created_at DESC), '[]'::jsonb)
    INTO v_items
    FROM (
        SELECT
            al.created_at,
            jsonb_build_object(
                'id', al.id,
                'created_at', to_char(al.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'actor_id', al.actor_id,
                'clinic_id', al.clinic_id,
                'branch_id', al.branch_id,
                'action', al.action,
                'resource_type', al.resource_type,
                'resource_id', al.resource_id,
                'result', al.result,
                'reason_code', al.reason_code,
                'request_id', al.request_id
            ) AS row_json
        FROM audit_logs al
        WHERE (v_filter_clinic IS NULL OR al.clinic_id = v_filter_clinic)
          AND (p_ticket IS NULL OR al.resource_id = p_ticket OR al.clinic_id = v_filter_clinic)
        ORDER BY al.created_at DESC, al.id DESC
        LIMIT v_limit
    ) sub;

    PERFORM support_gov_audit_allow(v_actor.actor_id, v_filter_clinic, NULL, 'support_activity_read', 'operational_alert', p_ticket, p_request);

    RETURN jsonb_build_object(
        'items', v_items,
        'scoped_grant_id', CASE WHEN v_grant.id IS NOT NULL THEN v_grant.id ELSE NULL END,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION support_gov_admin_users(
    p_q text, p_status text, p_limit integer, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
    v_q text := NULLIF(lower(btrim(coalesce(p_q, ''))), '');
    v_items jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF NOT (v_actor.audience = 'platform' AND v_actor.is_platform_admin) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF p_status IS NOT NULL AND p_status NOT IN ('active', 'suspended', 'erased') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT coalesce(jsonb_agg(row_json ORDER BY created_at DESC), '[]'::jsonb)
    INTO v_items
    FROM (
        SELECT
            u.created_at,
            jsonb_build_object(
                'id', u.id,
                'masked_name', support_gov_mask_text(u.display_name),
                'masked_email', CASE WHEN u.email IS NOT NULL THEN left(u.email, 2) || '***@' || split_part(u.email, '@', 2) END,
                'status', u.status,
                'audience', u.audience,
                'active_sessions', (
                    SELECT count(*) FROM sessions s
                    WHERE s.user_id = u.id AND s.revoked_at IS NULL AND s.expires_at > v_now
                ),
                'active_grants', (
                    SELECT count(*) FROM support_grants g
                    WHERE g.user_id = u.id AND g.revoked_at IS NULL AND g.expires_at > v_now
                ),
                'roles', coalesce((
                    SELECT jsonb_agg(DISTINCT r.code ORDER BY r.code)
                    FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                    WHERE ur.user_id = u.id AND ur.revoked_at IS NULL
                ), '[]'::jsonb)
            ) AS row_json
        FROM users u
        WHERE (p_status IS NULL OR u.status = p_status)
          AND (
              v_q IS NULL
              OR lower(coalesce(u.display_name, '')) LIKE '%' || v_q || '%'
              OR lower(coalesce(u.email, '')) LIKE '%' || v_q || '%'
          )
        ORDER BY u.created_at DESC, u.id DESC
        LIMIT v_limit
    ) sub;

    PERFORM support_gov_audit_allow(v_actor.actor_id, NULL, NULL, 'support_overview_read', 'user', NULL, p_request);

    RETURN jsonb_build_object(
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;
