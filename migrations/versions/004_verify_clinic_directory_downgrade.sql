DROP FUNCTION
    directory_execute(text, jsonb, text),
    directory_record_denial(text, text, text),
    directory_public_preview(uuid, text, timestamptz),
    directory_continuity_read(uuid, uuid),
    directory_import_preview(uuid, uuid, uuid, jsonb),
    directory_price_create(uuid, uuid, uuid, jsonb),
    directory_service_create(uuid, uuid, uuid, jsonb),
    directory_assignment_create(uuid, uuid, uuid, jsonb),
    directory_branch_update(uuid, uuid, uuid, jsonb),
    directory_branch_create(uuid, uuid, jsonb),
    directory_clinic_control(uuid, timestamptz, jsonb),
    directory_verify_decide(uuid, timestamptz, jsonb),
    directory_verify_submit(uuid, jsonb),
    directory_file_scan(uuid, jsonb),
    directory_file_register(uuid, jsonb),
    directory_doctor_profile(uuid, jsonb),
    directory_apply(uuid, jsonb),
    directory_is_clinic_published(uuid, timestamptz),
    directory_receipt_save(uuid, uuid, text, jsonb, jsonb),
    directory_receipt_get(uuid, uuid, text, jsonb),
    directory_assert_valid_tz(text),
    directory_is_practice_affiliated(uuid, uuid),
    directory_has_platform_permission(uuid, text);

DROP TABLE
    directory_command_receipts,
    directory_schedule_import_quarantine,
    directory_continuity_obligations,
    feature_flags,
    pricing,
    services,
    consultation_types,
    doctor_specializations,
    specializations,
    doctor_qualifications,
    verifications,
    doctor_branches,
    doctors,
    files;

DROP FUNCTION protect_historical_pricing();

ALTER TABLE branches
    DROP CONSTRAINT ck_branches_approved_revision,
    DROP CONSTRAINT ck_branches_coords,
    DROP CONSTRAINT ck_branches_code,
    DROP COLUMN approved_revision,
    DROP COLUMN lon,
    DROP COLUMN lat,
    DROP COLUMN tz,
    DROP COLUMN public_phone,
    DROP COLUMN address,
    DROP COLUMN code,
    DROP COLUMN area_id;

DROP TABLE areas;

DROP INDEX ix_clinics_status;
DROP INDEX uq_clinics_slug;
ALTER TABLE clinics
    DROP CONSTRAINT ck_clinics_policy_version,
    DROP CONSTRAINT ck_clinics_legal_name,
    DROP CONSTRAINT ck_clinics_slug,
    DROP COLUMN applicant_id,
    DROP COLUMN policy_version,
    DROP COLUMN booking_policy,
    DROP COLUMN public_profile,
    DROP COLUMN legal_name,
    DROP COLUMN slug;

DELETE FROM role_permissions WHERE permission_id IN (
    SELECT id FROM permissions WHERE code IN ('directory.manage', 'directory.verify', 'directory.suspend')
);
DELETE FROM permissions WHERE code IN ('directory.manage', 'directory.verify', 'directory.suspend');
ALTER TABLE permissions DROP CONSTRAINT ck_permissions_scoped_operation;
ALTER TABLE permissions ADD CONSTRAINT ck_permissions_scoped_operation CHECK (
    (scope = 'clinic' AND code IN ('roster.read', 'team.manage', 'team.elevated'))
    OR (scope = 'platform' AND code = 'platform.accounts.read')
);

CREATE OR REPLACE FUNCTION workplace_seed_role_permissions() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    INSERT INTO role_permissions (role_id, permission_id, valid_from)
    SELECT NEW.id, p.id, statement_timestamp()
    FROM permissions p
    WHERE (NEW.code IN ('clinic_owner', 'clinic_manager') AND p.code = 'team.manage')
       OR (NEW.code = 'clinic_owner' AND p.code = 'team.elevated')
       OR (NEW.code = 'platform_super_admin' AND p.code = 'platform.accounts.read');
    RETURN NEW;
END
$$;

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_action;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_action CHECK (
    action IN (
        'discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration',
        'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change',
        'reset_request', 'reset_confirm', 'session_list', 'session_revoke',
        'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle',
        'workplace_create', 'workplace_list_invitations', 'workplace_preview', 'workplace_accept',
        'workplace_decline', 'workplace_revoke', 'workplace_members', 'workplace_update',
        'workplace_approve', 'workplace_check_access'
    )
);
