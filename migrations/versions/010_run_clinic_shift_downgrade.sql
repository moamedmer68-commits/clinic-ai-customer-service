-- Guarded downgrade for Feature 012 (only permitted when 012 tables, idempotency receipts and audit logs are empty).

DROP FUNCTION
    shift_approve_close(uuid, uuid, uuid, jsonb, text),
    shift_submit_close(uuid, uuid, jsonb, text),
    shift_get_close(uuid, uuid, date, text, text),
    shift_record_expense(uuid, uuid, jsonb, text),
    shift_refund_cash(uuid, uuid, uuid, jsonb, text),
    shift_get_receipt(uuid, uuid, uuid, text),
    shift_collect_cash(uuid, uuid, jsonb, text),
    shift_create_invoice(uuid, uuid, jsonb, text),
    shift_list_invoices(uuid, uuid, date, uuid, text),
    shift_call_queue_entry(uuid, uuid, uuid, jsonb, text),
    shift_list_queue(uuid, uuid, date, uuid, text, text),
    shift_transition_appointment(uuid, uuid, uuid, jsonb, text),
    shift_search_patients(uuid, uuid, text, text, integer, text),
    shift_list_appointments(uuid, uuid, date, uuid, uuid, text, text, integer, text),
    shift_record_denial(text, text, text, text),
    shift_format_reconciliation(reconciliations, uuid, boolean),
    shift_drawer_totals(uuid, date, text),
    shift_format_payment_receipt(payments),
    shift_format_invoice(invoices),
    shift_format_queue_entry(queue_entries, boolean),
    shift_permitted_transitions(appointments, boolean, boolean, uuid, timestamptz),
    shift_resolve_staff(uuid, uuid),
    shift_next_code(text);

DROP TABLE reconciliations, cash_expenses, payments, invoices, queue_entries;

-- Restore predecessor shared CHECK constraints (008 + 011 if privacy_requests exists, else 008).
DO $$
DECLARE
    v_has_privacy boolean := (
        to_regclass('@schema@.privacy_requests') IS NOT NULL
        OR to_regclass('privacy_requests') IS NOT NULL
    );
BEGIN
    ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
    IF v_has_privacy THEN
        ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
            operation IN (
                'booking_create', 'booking_hold', 'booking_confirm',
                'booking_cancel', 'booking_reschedule', 'booking_patient_register',
                'support_ticket_create', 'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_export_reissue'
            )
        );
    ELSE
        ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
            operation IN (
                'booking_create', 'booking_hold', 'booking_confirm',
                'booking_cancel', 'booking_reschedule', 'booking_patient_register',
                'support_ticket_create', 'support_ticket_reply', 'support_ticket_close'
            )
        );
    END IF;

    ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_action;
    IF v_has_privacy THEN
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
                'privacy_audit_read'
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
                'support_ticket_reply', 'support_ticket_close'
            )
        );
    END IF;

    ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
    IF v_has_privacy THEN
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket',
                'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone'
            )
        );
    ELSE
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket'
            )
        );
    END IF;
END
$$;
