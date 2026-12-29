-- Feature 010 (PAT-01): Verified self patient visits listing & direct P13 support ticket intake (013 fixture boundary).

-- =============================================================================
-- 1. Canonical Feature 010 support tables (forced RLS, owner-only direct access)
-- =============================================================================

CREATE TABLE support_tickets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    appointment_id uuid,
    conversation_id uuid,
    opened_by uuid NOT NULL REFERENCES users (id),
    assigned_to uuid REFERENCES users (id),
    public_reference text NOT NULL UNIQUE CHECK (public_reference ~ '^HD-[A-Z0-9]{10}$'),
    kind text NOT NULL CHECK (kind IN (
        'booking_issue', 'reschedule_help', 'cancellation_help',
        'account_help', 'clinic_feedback', 'handoff'
    )),
    summary text NOT NULL CHECK (length(btrim(summary)) BETWEEN 1 AND 1000),
    status text NOT NULL DEFAULT 'acknowledged' CHECK (status IN (
        'pending', 'acknowledged', 'resolved', 'cancelled'
    )),
    due_at timestamptz NOT NULL,
    closed_at timestamptz,
    CHECK (branch_id IS NULL OR clinic_id IS NOT NULL),
    CHECK (appointment_id IS NULL OR (clinic_id IS NOT NULL AND branch_id IS NOT NULL)),
    CHECK (
        (status IN ('resolved', 'cancelled') AND closed_at IS NOT NULL)
        OR (status IN ('pending', 'acknowledged') AND closed_at IS NULL)
    ),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments (clinic_id, branch_id, id)
);
CREATE INDEX ix_support_tickets_status_due ON support_tickets (status, due_at);
CREATE INDEX ix_support_tickets_assigned_status ON support_tickets (assigned_to, status) WHERE assigned_to IS NOT NULL;
CREATE INDEX ix_support_tickets_conversation ON support_tickets (conversation_id) WHERE conversation_id IS NOT NULL;
CREATE INDEX ix_support_tickets_opened_by ON support_tickets (opened_by, created_at DESC, id DESC);

CREATE TABLE ticket_replies (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ticket_id uuid NOT NULL REFERENCES support_tickets (id),
    sequence integer NOT NULL CHECK (sequence > 0),
    author_id uuid REFERENCES users (id),
    author_role text NOT NULL CHECK (author_role IN ('patient', 'system', 'staff')),
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 2000),
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    UNIQUE (ticket_id, sequence)
);
CREATE INDEX ix_ticket_replies_ticket_seq ON ticket_replies (ticket_id, sequence);

CREATE TRIGGER append_only_ticket_replies BEFORE UPDATE OR DELETE ON ticket_replies
FOR EACH ROW EXECUTE FUNCTION protect_audit();
CREATE TRIGGER append_only_ticket_replies_truncate BEFORE TRUNCATE ON ticket_replies
FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

-- =============================================================================
-- 2. Extend idempotency_keys and audit_logs check constraints
-- =============================================================================

ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
    operation IN (
        'booking_create', 'booking_hold', 'booking_confirm',
        'booking_cancel', 'booking_reschedule', 'booking_patient_register',
        'support_ticket_create', 'support_ticket_reply', 'support_ticket_close'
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
        'support_ticket_reply', 'support_ticket_close'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
    resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
        'appointment', 'clinic_patient', 'operation', 'support_ticket'
    )
);

-- =============================================================================
-- 3. Internal helpers
-- =============================================================================

CREATE FUNCTION patient_portal_next_ticket_ref() RETURNS text
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT 'HD-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10))
$$;

CREATE FUNCTION patient_portal_resolve_patient()
RETURNS TABLE(actor_id uuid, patient_id uuid)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_patient uuid;
BEGIN
    SELECT i.actor_id, i.audience INTO v_actor, v_audience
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
    SELECT p.id INTO v_patient
    FROM patients p
    WHERE p.user_id = v_actor AND p.status = 'active';
    IF v_patient IS NULL THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    RETURN QUERY SELECT v_actor, v_patient;
END
$$;

CREATE FUNCTION patient_portal_format_ticket(p_ticket support_tickets)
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
        'sequence', r.sequence,
        'author_role', r.author_role,
        'body', r.body,
        'created_at', to_char(r.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY r.sequence), '[]'::jsonb)
    INTO v_replies
    FROM ticket_replies r
    WHERE r.ticket_id = p_ticket.id;

    SELECT EXISTS (
        SELECT FROM ticket_replies r
        WHERE r.ticket_id = p_ticket.id AND r.author_role = 'staff'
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
-- 4. Runtime SECURITY DEFINER operations
-- =============================================================================

CREATE FUNCTION patient_portal_record_denial(
    p_action text, p_resource_type text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'patient_visits_list', 'support_ticket_create', 'support_ticket_read',
        'support_ticket_reply', 'support_ticket_close'
    ) THEN p_action ELSE 'patient_visits_list' END;
    v_resource text := CASE WHEN p_resource_type IN ('patient', 'support_ticket')
        THEN p_resource_type ELSE 'patient' END;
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

CREATE FUNCTION patient_portal_list_appointments(
    p_bucket text,
    p_clinic_id uuid,
    p_status text,
    p_from_date date,
    p_to_date date,
    p_cursor_starts_at timestamptz,
    p_cursor_id uuid,
    p_limit integer,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_limit integer := greatest(1, least(coalesce(p_limit, 20), 50));
    v_bucket text := coalesce(p_bucket, 'upcoming');
    v_items jsonb := '[]'::jsonb;
    v_count integer := 0;
    v_has_more boolean := false;
    v_last_starts_at timestamptz;
    v_last_id uuid;
    v_row appointments%ROWTYPE;
    v_item_bucket text;
    v_effective_status text;
    v_receipt jsonb;
BEGIN
    IF v_bucket NOT IN ('upcoming', 'past', 'all') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF p_status IS NOT NULL AND p_status NOT IN (
        'held', 'confirmed', 'checked_in', 'in_service',
        'completed', 'cancelled', 'expired', 'no_show', 'rescheduled'
    ) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF p_from_date IS NOT NULL AND p_to_date IS NOT NULL AND p_to_date < p_from_date THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM patient_portal_resolve_patient() s;

    FOR v_row IN
        SELECT a.*
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id AND p.user_id = v_actor AND p.status = 'active'
        WHERE a.patient_id = v_patient
          AND (p_clinic_id IS NULL OR a.clinic_id = p_clinic_id)
          AND (p_from_date IS NULL OR (a.starts_at AT TIME ZONE 'Africa/Cairo')::date >= p_from_date)
          AND (p_to_date IS NULL OR (a.starts_at AT TIME ZONE 'Africa/Cairo')::date <= p_to_date)
          AND (
              p_status IS NULL
              OR (
                  CASE
                      WHEN a.status = 'held' AND a.hold_expires_at <= v_now THEN 'expired'
                      ELSE a.status
                  END
              ) = p_status
          )
          AND (
              v_bucket = 'all'
              OR (
                  v_bucket = 'upcoming'
                  AND a.status IN ('held', 'confirmed', 'checked_in', 'in_service')
                  AND (a.status <> 'held' OR a.hold_expires_at > v_now)
                  AND a.ends_at >= v_now
              )
              OR (
                  v_bucket = 'past'
                  AND NOT (
                      a.status IN ('held', 'confirmed', 'checked_in', 'in_service')
                      AND (a.status <> 'held' OR a.hold_expires_at > v_now)
                      AND a.ends_at >= v_now
                  )
              )
          )
          AND (
              p_cursor_starts_at IS NULL
              OR (v_bucket = 'upcoming' AND (a.starts_at, a.id) > (p_cursor_starts_at, p_cursor_id))
              OR (v_bucket <> 'upcoming' AND (a.starts_at, a.id) < (p_cursor_starts_at, p_cursor_id))
          )
        ORDER BY
            CASE WHEN v_bucket = 'upcoming' THEN a.starts_at END ASC,
            CASE WHEN v_bucket = 'upcoming' THEN a.id END ASC,
            CASE WHEN v_bucket <> 'upcoming' THEN a.starts_at END DESC,
            CASE WHEN v_bucket <> 'upcoming' THEN a.id END DESC
        LIMIT v_limit + 1
    LOOP
        IF v_count >= v_limit THEN
            v_has_more := true;
            EXIT;
        END IF;
        v_effective_status := CASE
            WHEN v_row.status = 'held' AND v_row.hold_expires_at <= v_now THEN 'expired'
            ELSE v_row.status
        END;
        v_item_bucket := CASE
            WHEN v_effective_status IN ('held', 'confirmed', 'checked_in', 'in_service')
                 AND v_row.ends_at >= v_now THEN 'upcoming'
            ELSE 'past'
        END;
        v_receipt := booking_format_receipt(v_row)
            || jsonb_build_object(
                'bucket', v_item_bucket,
                'current_status', v_effective_status
            );
        v_items := v_items || jsonb_build_array(v_receipt);
        v_last_starts_at := v_row.starts_at;
        v_last_id := v_row.id;
        v_count := v_count + 1;
    END LOOP;

    PERFORM booking_audit_allow(v_actor, NULL, NULL, 'patient_visits_list', 'patient', v_patient, p_request);

    RETURN jsonb_build_object(
        'subject_user_id', v_actor,
        'patient_id', v_patient,
        'bucket', v_bucket,
        'items', v_items,
        'has_more', v_has_more,
        'last_starts_at', CASE WHEN v_has_more AND v_last_starts_at IS NOT NULL
            THEN to_char(v_last_starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') END,
        'last_id', CASE WHEN v_has_more THEN v_last_id END,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION patient_portal_create_ticket(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_kind text := btrim(coalesce(p_body->>'kind', ''));
    v_summary text := btrim(coalesce(p_body->>'summary', ''));
    v_locale text := coalesce(p_body->>'locale', 'en-EG');
    v_clinic_id uuid := NULLIF(p_body->>'clinic_id', '')::uuid;
    v_branch_id uuid := NULLIF(p_body->>'branch_id', '')::uuid;
    v_appointment_id uuid := NULLIF(p_body->>'appointment_id', '')::uuid;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_appt appointments%ROWTYPE;
    v_ticket support_tickets%ROWTYPE;
    v_ack_body text;
    v_payload jsonb;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM patient_portal_resolve_patient() s;

    IF v_kind NOT IN ('booking_issue', 'reschedule_help', 'cancellation_help', 'account_help', 'clinic_feedback', 'handoff')
       OR length(v_summary) < 1 OR length(v_summary) > 1000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_branch_id IS NOT NULL AND v_clinic_id IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    IF v_appointment_id IS NOT NULL THEN
        SELECT * INTO v_appt
        FROM appointments a
        WHERE a.id = v_appointment_id AND a.patient_id = v_patient;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF (v_clinic_id IS NOT NULL AND v_clinic_id <> v_appt.clinic_id)
           OR (v_branch_id IS NOT NULL AND v_branch_id <> v_appt.branch_id) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        v_clinic_id := v_appt.clinic_id;
        v_branch_id := v_appt.branch_id;
    ELSIF v_branch_id IS NOT NULL THEN
        IF NOT EXISTS (SELECT FROM branches b WHERE b.clinic_id = v_clinic_id AND b.id = v_branch_id) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
    ELSIF v_clinic_id IS NOT NULL THEN
        IF NOT EXISTS (SELECT FROM clinics c WHERE c.id = v_clinic_id) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
    END IF;

    -- Idempotency check scoped globally to patient (clinic_id IS NULL, actor, operation, key) on /api/v1/tickets
    SELECT jsonb_build_object(
        'request_digest', ik.request_digest,
        'status_code', ik.status_code,
        'resource_id', ik.resource_id
    ) INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'support_ticket_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;

    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_ticket FROM support_tickets WHERE id = (v_replay->>'resource_id')::uuid AND opened_by = v_actor;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'ticket', patient_portal_format_ticket(v_ticket)
        );
    END IF;

    INSERT INTO support_tickets (
        clinic_id, branch_id, appointment_id, opened_by, public_reference,
        kind, summary, status, due_at
    ) VALUES (
        v_clinic_id, v_branch_id, v_appointment_id, v_actor, patient_portal_next_ticket_ref(),
        v_kind, v_summary, 'acknowledged', v_now + interval '24 hours'
    ) RETURNING * INTO v_ticket;

    v_ack_body := CASE WHEN v_locale = 'ar-EG'
        THEN 'تم استلام طلب الدعم آلياً برقم متابعة وحفظه للفريق المختص. ده تأكيد استلام آلي ولسه مش رد من موظف دعم.'
        ELSE 'Request received and queued for our support team. This is an automatic acknowledgment, not yet a human support reply.'
    END;

    INSERT INTO ticket_replies (ticket_id, sequence, author_id, author_role, body, request_id)
    VALUES (v_ticket.id, 1, NULL, 'system', v_ack_body, p_request);

    v_payload := patient_portal_format_ticket(v_ticket);

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'support_ticket_create', v_key_digest, v_req_digest,
        v_ticket.id, 201, jsonb_build_object('ticket_id', v_ticket.id, 'public_reference', v_ticket.public_reference),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_actor, v_clinic_id, v_branch_id, 'support_ticket_create', 'support_ticket', v_ticket.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'ticket', v_payload
    );
END
$$;

CREATE FUNCTION patient_portal_list_tickets(p_status text, p_limit integer, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_limit integer := greatest(1, least(coalesce(p_limit, 20), 50));
    v_items jsonb := '[]'::jsonb;
    v_row support_tickets%ROWTYPE;
BEGIN
    IF p_status IS NOT NULL AND p_status NOT IN ('pending', 'acknowledged', 'resolved', 'cancelled') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM patient_portal_resolve_patient() s;

    FOR v_row IN
        SELECT * FROM support_tickets t
        WHERE t.opened_by = v_actor
          AND (p_status IS NULL OR t.status = p_status)
        ORDER BY t.created_at DESC, t.id DESC
        LIMIT v_limit
    LOOP
        v_items := v_items || jsonb_build_array(patient_portal_format_ticket(v_row));
    END LOOP;

    PERFORM booking_audit_allow(v_actor, NULL, NULL, 'support_ticket_read', 'support_ticket', NULL, p_request);

    RETURN jsonb_build_object('subject_user_id', v_actor, 'items', v_items);
END
$$;

CREATE FUNCTION patient_portal_get_ticket(p_ticket_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_ticket support_tickets%ROWTYPE;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM patient_portal_resolve_patient() s;

    SELECT * INTO v_ticket
    FROM support_tickets t
    WHERE t.id = p_ticket_id AND t.opened_by = v_actor;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    PERFORM booking_audit_allow(v_actor, v_ticket.clinic_id, v_ticket.branch_id, 'support_ticket_read', 'support_ticket', v_ticket.id, p_request);

    RETURN patient_portal_format_ticket(v_ticket);
END
$$;

CREATE FUNCTION patient_portal_reply_ticket(p_ticket_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_expected_version integer := (p_body->>'expected_version')::integer;
    v_text text := btrim(coalesce(p_body->>'body', ''));
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_seq integer;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM patient_portal_resolve_patient() s;

    IF length(v_text) < 1 OR length(v_text) > 2000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_ticket
    FROM support_tickets t
    WHERE t.id = p_ticket_id AND t.opened_by = v_actor
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'support_ticket_reply'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'ticket', patient_portal_format_ticket(v_ticket));
    END IF;

    IF v_ticket.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_ticket.status NOT IN ('pending', 'acknowledged') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM ticket_replies WHERE ticket_id = v_ticket.id;

    INSERT INTO ticket_replies (ticket_id, sequence, author_id, author_role, body, request_id)
    VALUES (v_ticket.id, v_seq, v_actor, 'patient', v_text, p_request);

    UPDATE support_tickets
    SET version = version + 1, updated_at = v_now
    WHERE id = v_ticket.id
    RETURNING * INTO v_ticket;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'support_ticket_reply', v_key_digest, v_req_digest,
        v_ticket.id, 201, jsonb_build_object('ticket_id', v_ticket.id, 'sequence', v_seq),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_actor, v_ticket.clinic_id, v_ticket.branch_id, 'support_ticket_reply', 'support_ticket', v_ticket.id, p_request);

    RETURN jsonb_build_object('replayed', false, 'status_code', 201, 'ticket', patient_portal_format_ticket(v_ticket));
END
$$;

CREATE FUNCTION patient_portal_close_ticket(p_ticket_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_ticket support_tickets%ROWTYPE;
    v_expected_version integer := (p_body->>'expected_version')::integer;
    v_locale text := coalesce(p_body->>'locale', 'en-EG');
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_seq integer;
    v_note text;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM patient_portal_resolve_patient() s;

    SELECT * INTO v_ticket
    FROM support_tickets t
    WHERE t.id = p_ticket_id AND t.opened_by = v_actor
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'support_ticket_close'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'ticket', patient_portal_format_ticket(v_ticket));
    END IF;

    IF v_ticket.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_ticket.status NOT IN ('pending', 'acknowledged') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM ticket_replies WHERE ticket_id = v_ticket.id;
    v_note := CASE WHEN v_locale = 'ar-EG'
        THEN 'تم إغلاق طلب الدعم بواسطة المريض.'
        ELSE 'Support request closed by the patient.'
    END;

    INSERT INTO ticket_replies (ticket_id, sequence, author_id, author_role, body, request_id)
    VALUES (v_ticket.id, v_seq, v_actor, 'system', v_note, p_request);

    UPDATE support_tickets
    SET status = 'cancelled', closed_at = v_now, version = version + 1, updated_at = v_now
    WHERE id = v_ticket.id
    RETURNING * INTO v_ticket;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'support_ticket_close', v_key_digest, v_req_digest,
        v_ticket.id, 200, jsonb_build_object('ticket_id', v_ticket.id, 'status', 'cancelled'),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_actor, v_ticket.clinic_id, v_ticket.branch_id, 'support_ticket_close', 'support_ticket', v_ticket.id, p_request);

    RETURN jsonb_build_object('replayed', false, 'status_code', 200, 'ticket', patient_portal_format_ticket(v_ticket));
END
$$;
