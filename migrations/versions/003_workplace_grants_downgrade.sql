DROP FUNCTION
    workplace_execute(text, jsonb, text), workplace_record_denial(text, text, text),
    workplace_approve(uuid, timestamptz, uuid, jsonb), workplace_create(uuid, timestamptz, uuid, uuid, jsonb),
    workplace_recipient_action(uuid, timestamptz, text, jsonb), workplace_list(uuid, uuid, uuid, text, jsonb),
    workplace_refresh_membership(uuid),
    workplace_revoke(uuid, uuid, jsonb), workplace_update(uuid, uuid, jsonb),
    workplace_owner_count(uuid), workplace_member_view(uuid, uuid, uuid),
    workplace_receipt(uuid, uuid, text, jsonb), workplace_save_receipt(uuid, uuid, text, jsonb, uuid),
    workplace_invitation_view(uuid, text), workplace_assert_recipient(uuid, text),
    workplace_assert_fresh_mfa(timestamptz), workplace_assert_grant_ceiling(uuid, uuid, uuid, text),
    workplace_is_owner(uuid, uuid), workplace_verified_email(uuid, text),
    workplace_has_permission(uuid, uuid, uuid, text), workplace_digest(text);
DROP TABLE workplace_command_receipts, invitations, workplace_verified_recipients;

DROP TRIGGER workplace_role_permissions ON roles;
DROP FUNCTION workplace_seed_role_permissions();
DELETE FROM role_permissions WHERE permission_id IN (
    SELECT id FROM permissions WHERE code IN ('team.manage', 'team.elevated', 'platform.accounts.read')
);
DELETE FROM permissions WHERE code IN ('team.manage', 'team.elevated', 'platform.accounts.read');
ALTER TABLE permissions DROP CONSTRAINT ck_permissions_scoped_operation;
ALTER TABLE permissions ADD CONSTRAINT ck_permissions_directory_operation
    CHECK (code = 'roster.read' AND scope = 'clinic');
ALTER TABLE clinic_memberships DROP COLUMN joined_at, DROP COLUMN ended_at;
ALTER TABLE roles DROP COLUMN description;
ALTER TABLE user_roles
    DROP CONSTRAINT ck_user_roles_workplace_keys,
    ALTER COLUMN clinic_id SET NOT NULL,
    ALTER COLUMN membership_id SET NOT NULL;

CREATE OR REPLACE FUNCTION check_role_scope() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE selected_scope text; selected_code text;
BEGIN
    SELECT scope, code INTO selected_scope, selected_code FROM roles WHERE id = NEW.role_id;
    IF TG_TABLE_NAME = 'user_roles' THEN
        IF selected_scope <> 'clinic' OR (NEW.branch_id IS NULL AND selected_code <> 'clinic_owner') THEN
            RAISE check_violation USING MESSAGE = 'Role cannot be granted at this scope';
        END IF;
    ELSIF selected_scope IS DISTINCT FROM (SELECT scope FROM permissions WHERE id = NEW.permission_id) THEN
        RAISE check_violation USING MESSAGE = 'Permission and role scopes must match';
    END IF;
    RETURN NEW;
END
$$;

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_action, DROP COLUMN workplace_revision;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_action CHECK (
    action IN (
        'discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration',
        'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change',
        'reset_request', 'reset_confirm', 'session_list', 'session_revoke',
        'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle'
    )
);
