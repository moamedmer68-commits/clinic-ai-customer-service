-- Guarded downgrade for Feature 010 (only permitted when support ticket tables and 010 receipts/audit are empty).

DROP FUNCTION
    patient_portal_close_ticket(uuid, jsonb, text),
    patient_portal_reply_ticket(uuid, jsonb, text),
    patient_portal_get_ticket(uuid, text),
    patient_portal_list_tickets(text, integer, text),
    patient_portal_create_ticket(jsonb, text),
    patient_portal_list_appointments(text, uuid, text, date, date, timestamptz, uuid, integer, text),
    patient_portal_record_denial(text, text, text, text),
    patient_portal_format_ticket(support_tickets),
    patient_portal_resolve_patient(),
    patient_portal_next_ticket_ref();

DROP TABLE ticket_replies, support_tickets;

ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
    operation IN (
        'booking_create', 'booking_hold', 'booking_confirm',
        'booking_cancel', 'booking_reschedule', 'booking_patient_register'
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
        'booking_patient_register', 'booking_expire'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
    resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
        'appointment', 'clinic_patient', 'operation'
    )
);
