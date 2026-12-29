-- Guarded downgrade for Feature 011 (only permitted when all 011 tables, optional consents, privacy files, receipts and audits are empty).

DROP FUNCTION
    privacy_admin_list_audit(integer, text),
    privacy_admin_check_retrieval_access(text, text, uuid),
    privacy_admin_replay_tombstones(jsonb, text),
    privacy_admin_create_retention_rule(jsonb, text),
    privacy_admin_list_retention_rules(text),
    privacy_admin_release_hold(uuid, jsonb, text),
    privacy_admin_create_hold(jsonb, text),
    privacy_admin_list_holds(boolean, text),
    privacy_admin_apply_decision(uuid, jsonb, text),
    privacy_admin_list_requests(text, integer, text),
    privacy_reissue_export(uuid, jsonb, text),
    privacy_download_export(uuid, text),
    privacy_get_request(uuid, text),
    privacy_list_requests(text),
    privacy_create_request(jsonb, text),
    privacy_correct_contact(jsonb, text),
    privacy_check_send_permitted(uuid, text),
    privacy_record_consent(jsonb, text),
    privacy_list_consents(text),
    privacy_record_denial(text, text, text, text),
    privacy_build_export_payload(uuid, uuid),
    privacy_format_request(privacy_requests),
    privacy_format_hold(legal_holds),
    privacy_resolve_reviewer(boolean),
    privacy_resolve_patient(boolean),
    privacy_audit_allow(uuid, uuid, uuid, text, text, uuid, text),
    privacy_next_request_ref();

DROP TABLE
    privacy_erasure_ledger,
    privacy_tombstones,
    retention_rules,
    legal_holds,
    privacy_requests;

ALTER TABLE consents DROP CONSTRAINT ck_consents_purpose;
ALTER TABLE consents ADD CONSTRAINT ck_consents_purpose CHECK (
    purpose IN ('terms', 'privacy', 'account_processing', 'platform_support')
);

ALTER TABLE files DROP CONSTRAINT files_purpose_check;
ALTER TABLE files ADD CONSTRAINT files_purpose_check CHECK (
    purpose IN ('clinic_license', 'founder_id', 'doctor_license', 'qualification_proof', 'doctor_portrait')
);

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
