-- Guarded downgrade for Feature 013 (only permitted when 013 tables, internal replies,
-- outbox events, idempotency receipts and audit logs are empty).

DROP FUNCTION
    support_gov_admin_users(text, text, integer, text),
    support_gov_admin_audit(uuid, uuid, integer, text),
    support_gov_upsert_flag(jsonb, text),
    support_gov_list_flags(text),
    support_gov_admin_health(boolean, text),
    support_gov_admin_overview(text),
    support_gov_list_clinic_audit(uuid, uuid, uuid, integer, text),
    support_gov_ack_branch_alert(uuid, uuid, uuid, jsonb, text),
    support_gov_list_branch_alerts(uuid, uuid, integer, text),
    support_gov_process_notification_retry(uuid, jsonb, text),
    support_gov_revoke_grant(uuid, jsonb, text),
    support_gov_create_grant(uuid, jsonb, text),
    support_gov_escalate_overdue(jsonb, text),
    support_gov_add_reply(uuid, jsonb, text),
    support_gov_update_case(uuid, jsonb, text),
    support_gov_get_case(uuid, text),
    support_gov_list_cases(uuid, uuid, text, boolean, integer, text),
    support_gov_create_case(jsonb, text),
    support_gov_get_fallback_contact(uuid, uuid, text),
    support_gov_upsert_routing_config(uuid, uuid, jsonb, text),
    support_gov_record_denial(text, text, text, text),
    support_gov_format_case(support_tickets, text, support_grants, timestamptz),
    support_gov_active_grant(uuid, uuid, timestamptz),
    support_gov_clinic_roles(uuid, uuid, uuid),
    support_gov_resolve_actor(),
    support_gov_audit_allow(uuid, uuid, uuid, text, text, uuid, text),
    support_gov_mask_text(text),
    support_gov_next_ref();

DROP TRIGGER trg_support_gov_auto_revoke_grants ON support_tickets;
DROP FUNCTION support_gov_auto_revoke_grants();

DROP TRIGGER trg_support_gov_ticket_replies_seq ON ticket_replies;
DROP FUNCTION support_gov_ticket_replies_before_insert();

DROP TABLE support_routing_configs, notifications, support_grants;

-- Restore exact 008 patient_portal_format_ticket function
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

DROP INDEX uq_ticket_replies_visible_seq;
ALTER TABLE ticket_replies
    DROP CONSTRAINT ck_ticket_replies_audience_visible_seq,
    DROP COLUMN visible_sequence,
    DROP COLUMN audience;

DROP INDEX ix_support_tickets_clinic_branch_status;
ALTER TABLE support_tickets
    DROP CONSTRAINT ck_support_tickets_escalation_pair,
    DROP COLUMN fallback_contact,
    DROP COLUMN contact_evidence,
    DROP COLUMN delivery_status,
    DROP COLUMN priority,
    DROP COLUMN escalated_at,
    DROP COLUMN escalated_to;

ALTER TABLE clinic_patients
    DROP CONSTRAINT uq_clinic_patients_clinic_id_id;

-- Restore exact 010 shared CHECK constraints
ALTER TABLE outbox_events DROP CONSTRAINT outbox_events_kind_check;
ALTER TABLE outbox_events ADD CONSTRAINT outbox_events_kind_check CHECK (
    kind IN (
        'appointment.held', 'appointment.confirmed', 'appointment.cancelled',
        'appointment.expired', 'appointment.rescheduled'
    )
);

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
        'shift_cash_expense', 'shift_close_submit', 'shift_close_approve'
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
        'shift_close_submit', 'shift_close_approve'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
    resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
        'appointment', 'clinic_patient', 'operation', 'support_ticket',
        'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone',
        'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense'
    )
);
