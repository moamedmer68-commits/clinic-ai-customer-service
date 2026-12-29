-- Guarded downgrade for Feature 014 (only permitted when 014 tables, idempotency receipts and audit logs are empty).

DROP FUNCTION
    assistant_check_budget(uuid),
    assistant_record_usage(uuid, jsonb),
    assistant_ack_handoff(uuid, uuid, jsonb, text),
    assistant_list_handoffs(uuid, uuid, text, text),
    assistant_create_handoff(uuid, uuid, jsonb, text),
    assistant_finish_pending_action(uuid, uuid, uuid, jsonb, text),
    assistant_claim_pending_action(uuid, uuid, uuid, jsonb, text),
    assistant_commit_turn(uuid, uuid, jsonb, text),
    assistant_clinic_context(uuid, uuid, uuid, text),
    assistant_delete_conversation(uuid, uuid, text),
    assistant_get_conversation(uuid, uuid, text),
    assistant_create_conversation(uuid, jsonb, text),
    assistant_list_conversations(uuid, integer, text),
    assistant_search_chunks(uuid, uuid, text, text, text, integer),
    assistant_withdraw_knowledge(uuid, uuid, jsonb, text),
    assistant_publish_knowledge(uuid, uuid, jsonb, jsonb, text),
    assistant_draft_knowledge(uuid, jsonb, text),
    assistant_list_knowledge(uuid, uuid, text, text, text),
    assistant_upsert_config(uuid, jsonb, text),
    assistant_get_config(uuid, uuid, text),
    assistant_record_denial(text, text, text, text),
    assistant_clinic_fallback_contact(uuid, uuid),
    assistant_format_pending(pending_actions),
    assistant_format_document(knowledge_documents),
    assistant_format_config(receptionist_configs),
    assistant_ensure_kb(uuid, text),
    assistant_resolve_patient(),
    assistant_resolve_staff(uuid);

DROP TABLE
    ai_usage,
    pending_actions,
    messages,
    conversations,
    knowledge_chunks,
    knowledge_documents,
    receptionist_configs,
    knowledge_bases;

-- Restore predecessor shared CHECK constraints (010 + 013 if support_grants exists, else 010).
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
                'support_alert_ack', 'support_flag_update'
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
                'shift_cash_expense', 'shift_close_submit', 'shift_close_approve'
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
                'support_flag_update', 'support_health_read'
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
                'shift_close_submit', 'shift_close_approve'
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
                'support_grant', 'notification', 'feature_flag', 'operational_alert'
            )
        );
    ELSE
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket',
                'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone',
                'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense'
            )
        );
    END IF;
END
$$;
