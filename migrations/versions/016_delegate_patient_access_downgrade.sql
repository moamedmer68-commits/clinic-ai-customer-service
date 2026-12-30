-- Clean downgrade for Feature 018 (PAT-03) on empty feature tables only.

DROP FUNCTION delegation_cancel_appointment(uuid, uuid, jsonb, text);
DROP FUNCTION delegation_get_appointment(uuid, uuid, text);
DROP FUNCTION delegation_list_appointments(uuid, text);
DROP FUNCTION delegation_book_appointment(uuid, uuid, jsonb, text);
DROP FUNCTION delegation_revoke(uuid, text);
DROP FUNCTION delegation_admin_decide(uuid, jsonb, text);
DROP FUNCTION delegation_request_create(jsonb, text);
DROP FUNCTION delegation_list_mine(text);
DROP FUNCTION delegation_delete_favorite(uuid, text);
DROP FUNCTION delegation_put_favorite(uuid, text);
DROP FUNCTION delegation_list_favorites(text);
DROP FUNCTION delegation_record_denial(text, text, text, text);

DROP FUNCTION delegation_visit_actions(appointments, jsonb);
DROP FUNCTION delegation_format_row(patient_delegations, text, uuid, text, timestamptz);
DROP FUNCTION delegation_effective_status(patient_delegations, timestamptz);
DROP FUNCTION delegation_doctor_published_summary(uuid, timestamptz);
DROP FUNCTION delegation_resolve_reviewer();
DROP FUNCTION delegation_resolve_patient();
DROP FUNCTION delegation_audit_append(uuid, uuid, uuid, uuid, text, text, uuid, text, text, text);

DROP TRIGGER trg_delegation_user_erasure ON users;
DROP FUNCTION delegation_cleanup_on_user_erasure();
DROP TRIGGER trg_delegation_patient_erasure ON patients;
DROP FUNCTION delegation_cleanup_on_patient_erasure();

DROP TABLE delegation_audit;
DROP TABLE patient_delegations;
DROP TABLE favorites;

DROP FUNCTION delegation_rights_valid(jsonb);

ALTER TABLE files DROP CONSTRAINT files_purpose_check;
ALTER TABLE files ADD CONSTRAINT files_purpose_check CHECK (
    purpose IN (
        'clinic_license', 'founder_id', 'doctor_license', 'qualification_proof', 'doctor_portrait',
        'privacy_export', 'privacy_attachment'
    )
);
