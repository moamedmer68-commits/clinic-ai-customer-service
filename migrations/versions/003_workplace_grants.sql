ALTER TABLE roles ADD COLUMN description text;
ALTER TABLE clinic_memberships
    ADD COLUMN joined_at timestamptz,
    ADD COLUMN ended_at timestamptz;
ALTER TABLE permissions DROP CONSTRAINT ck_permissions_directory_operation;
ALTER TABLE permissions ADD CONSTRAINT ck_permissions_scoped_operation CHECK (
    (scope = 'clinic' AND code IN ('roster.read', 'team.manage', 'team.elevated'))
    OR (scope = 'platform' AND code = 'platform.accounts.read')
);
ALTER TABLE user_roles
    ALTER COLUMN clinic_id DROP NOT NULL,
    ALTER COLUMN membership_id DROP NOT NULL;
ALTER TABLE user_roles ADD CONSTRAINT ck_user_roles_workplace_keys CHECK (
    (clinic_id IS NULL AND membership_id IS NULL AND branch_id IS NULL)
    OR (clinic_id IS NOT NULL AND membership_id IS NOT NULL)
);

CREATE OR REPLACE FUNCTION check_role_scope() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE selected_scope text; selected_code text;
BEGIN
    SELECT scope, code INTO selected_scope, selected_code FROM roles WHERE id = NEW.role_id;
    IF TG_TABLE_NAME = 'user_roles' THEN
        IF (selected_scope = 'clinic' AND (
            NEW.clinic_id IS NULL OR (NEW.branch_id IS NULL AND selected_code <> 'clinic_owner')
        )) OR (selected_scope <> 'clinic' AND NEW.clinic_id IS NOT NULL) THEN
            RAISE check_violation USING MESSAGE = 'Role cannot be granted at this scope';
        END IF;
    ELSIF selected_scope IS DISTINCT FROM (SELECT scope FROM permissions WHERE id = NEW.permission_id) THEN
        RAISE check_violation USING MESSAGE = 'Permission and role scopes must match';
    END IF;
    RETURN NEW;
END
$$;

INSERT INTO permissions (code, scope) VALUES
    ('team.manage', 'clinic'), ('team.elevated', 'clinic'), ('platform.accounts.read', 'platform');

CREATE FUNCTION workplace_seed_role_permissions() RETURNS trigger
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

INSERT INTO role_permissions (role_id, permission_id, valid_from)
SELECT r.id, p.id, statement_timestamp()
FROM roles r CROSS JOIN permissions p
WHERE (r.code IN ('clinic_owner', 'clinic_manager') AND p.code = 'team.manage')
   OR (r.code = 'clinic_owner' AND p.code = 'team.elevated')
   OR (r.code = 'platform_super_admin' AND p.code = 'platform.accounts.read');

CREATE TRIGGER workplace_role_permissions AFTER INSERT ON roles
FOR EACH ROW EXECUTE FUNCTION workplace_seed_role_permissions();

-- An independently verified address is evidence about an existing account.
-- The restricted application role may neither provision nor enumerate it.
CREATE TABLE workplace_verified_recipients (
    user_id uuid PRIMARY KEY REFERENCES users (id),
    email_digest text UNIQUE NOT NULL CHECK (email_digest ~ '^[0-9a-f]{64}$'),
    verified_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    revoked_at timestamptz
);

CREATE TABLE invitations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid,
    role_id uuid NOT NULL REFERENCES roles (id),
    recipient_id uuid NOT NULL REFERENCES users (id),
    email_digest text NOT NULL CHECK (email_digest ~ '^[0-9a-f]{64}$'),
    token_digest text CHECK (token_digest ~ '^[0-9a-f]{64}$'),
    invited_by uuid NOT NULL REFERENCES users (id),
    approved_by uuid REFERENCES users (id),
    approved_at timestamptz,
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    accepted_at timestamptz,
    rejected_at timestamptz,
    revoked_at timestamptz,
    expired_at timestamptz,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CHECK (recipient_id <> invited_by),
    CHECK ((approved_at IS NULL) = (approved_by IS NULL)),
    CHECK (approved_by IS NULL OR approved_by NOT IN (invited_by, recipient_id)),
    CHECK (num_nonnulls(accepted_at, rejected_at, revoked_at, expired_at) <= 1)
);

CREATE UNIQUE INDEX invitations_token_digest ON invitations (token_digest) WHERE token_digest IS NOT NULL;
CREATE INDEX invitations_recipient_expiry ON invitations (email_digest, expires_at);
CREATE INDEX invitations_scope ON invitations (clinic_id, branch_id, created_at, id);
CREATE UNIQUE INDEX invitations_open ON invitations (clinic_id, branch_id, recipient_id)
    NULLS NOT DISTINCT
    WHERE accepted_at IS NULL AND rejected_at IS NULL AND revoked_at IS NULL AND expired_at IS NULL;
CREATE TRIGGER directory_version BEFORE UPDATE ON invitations
FOR EACH ROW EXECUTE FUNCTION directory_version();

CREATE TABLE workplace_command_receipts (
    actor_id uuid NOT NULL REFERENCES users (id),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    operation text NOT NULL,
    key_digest text NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    payload_digest text NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
    outcome_id uuid NOT NULL,
    PRIMARY KEY (actor_id, clinic_id, operation, key_digest)
);

ALTER TABLE audit_logs ADD COLUMN workplace_revision integer;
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

CREATE FUNCTION workplace_digest(p_value text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT SET search_path = pg_catalog, pg_temp AS $$
    SELECT encode(sha256(convert_to(p_value, 'UTF8')), 'hex')
$$;

CREATE FUNCTION workplace_has_permission(
    p_actor uuid, p_clinic uuid, p_branch uuid, p_permission text
) RETURNS boolean
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM users u
        JOIN clinic_memberships m ON m.clinic_id = p_clinic AND m.user_id = u.id AND m.status = 'active'
        JOIN clinics c ON c.id = m.clinic_id AND c.status = 'active'
        JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id)
            AND g.revoked_at IS NULL
        JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
        JOIN role_permissions rp ON rp.role_id = r.id AND rp.valid_from <= clock_timestamp()
            AND (rp.valid_until IS NULL OR rp.valid_until > clock_timestamp())
        JOIN permissions p ON p.id = rp.permission_id AND p.code = p_permission
            AND p.scope = 'clinic' AND p.enabled
        WHERE u.id = p_actor AND u.status = 'active' AND u.audience = 'staff'
            AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved')
            AND (g.branch_id = p_branch OR (g.branch_id IS NULL AND r.code = 'clinic_owner'))
            AND (p_branch IS NULL OR EXISTS (
                SELECT FROM branches b WHERE (b.clinic_id, b.id) = (p_clinic, p_branch) AND b.status = 'active'
            ))
    )
$$;

CREATE FUNCTION workplace_is_owner(p_actor uuid, p_clinic uuid) RETURNS boolean
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT workplace_has_permission(p_actor, p_clinic, NULL, 'team.elevated')
$$;

CREATE FUNCTION workplace_verified_email(p_actor uuid, p_email_digest text) RETURNS text
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT u.email
    FROM users u JOIN workplace_verified_recipients v ON v.user_id = u.id
    WHERE u.id = p_actor AND u.status = 'active' AND u.audience = 'staff'
        AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved')
        AND v.email_digest = p_email_digest AND v.revoked_at IS NULL
        AND v.verified_at <= clock_timestamp() AND workplace_digest(u.email) = p_email_digest
$$;

CREATE FUNCTION workplace_invitation_view(p_id uuid, p_locale text) RETURNS jsonb
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object(
        'id', i.id, 'role', r.code, 'clinic_id', i.clinic_id, 'branch_id', i.branch_id,
        'clinic_name', CASE WHEN p_locale = 'ar-EG' THEN c.name_ar ELSE c.name_en END,
        'branch_name', CASE WHEN p_locale = 'ar-EG' THEN b.name_ar ELSE b.name_en END,
        'clinic_label', jsonb_build_object('ar', c.name_ar, 'en', c.name_en),
        'branch_label', CASE WHEN i.branch_id IS NOT NULL THEN jsonb_build_object('ar', b.name_ar, 'en', b.name_en) END,
        'can_approve', coalesce(
            i.token_digest IS NULL AND num_nonnulls(i.accepted_at, i.rejected_at, i.revoked_at, i.expired_at) = 0
                AND i.expires_at > clock_timestamp() AND actor.actor_id NOT IN (i.invited_by, i.recipient_id)
                AND workplace_is_owner(actor.actor_id, i.clinic_id)
                AND workplace_has_permission(actor.actor_id, i.clinic_id, NULL, 'team.manage'),
            false
        ),
        'expires_at', i.expires_at, 'revision', i.version, 'status', CASE
            WHEN i.accepted_at IS NOT NULL THEN 'accepted'
            WHEN i.rejected_at IS NOT NULL THEN 'declined'
            WHEN i.revoked_at IS NOT NULL THEN 'revoked'
            WHEN i.expired_at IS NOT NULL OR i.expires_at <= clock_timestamp() THEN 'expired'
            WHEN i.token_digest IS NULL THEN 'awaiting_approval'
            ELSE 'pending' END
    )
    FROM invitations i JOIN roles r ON r.id = i.role_id
    JOIN clinics c ON c.id = i.clinic_id
    LEFT JOIN branches b ON (b.clinic_id, b.id) = (i.clinic_id, i.branch_id)
    LEFT JOIN account_session_identity() actor ON actor.audience = 'staff'
    WHERE i.id = p_id
$$;

CREATE FUNCTION workplace_assert_recipient(p_actor uuid, p_email_digest text) RETURNS text
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_email text;
BEGIN
    -- Lock the verification row and account on use to serialize with revocation,
    -- address changes and account suspension, as well as with repeated acceptance.
    PERFORM FROM workplace_verified_recipients WHERE user_id = p_actor FOR UPDATE;
    PERFORM FROM users WHERE id = p_actor FOR UPDATE;
    v_email := workplace_verified_email(p_actor, p_email_digest);
    IF v_email IS NULL THEN RAISE EXCEPTION 'not_found'; END IF;
    RETURN v_email;
END
$$;

CREATE FUNCTION workplace_assert_grant_ceiling(
    p_actor uuid, p_clinic uuid, p_branch uuid, p_role text
) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF p_role IN ('clinic_manager', 'clinic_owner') THEN
        IF NOT workplace_is_owner(p_actor, p_clinic)
            OR (p_branch IS NULL) <> (p_role = 'clinic_owner') THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    ELSIF p_role NOT IN ('doctor', 'receptionist', 'accountant')
        OR p_branch IS NULL OR (p_role <> 'receptionist' AND NOT workplace_is_owner(p_actor, p_clinic)) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF NOT workplace_has_permission(p_actor, p_clinic, p_branch, 'team.manage') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
END
$$;

CREATE FUNCTION workplace_assert_fresh_mfa(p_mfa timestamptz) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF p_mfa IS NULL OR p_mfa > clock_timestamp()
        OR p_mfa <= clock_timestamp() - interval '15 minutes' THEN
        RAISE EXCEPTION 'mfa_required';
    END IF;
END
$$;

CREATE FUNCTION workplace_receipt(
    p_actor uuid, p_clinic uuid, p_operation text, p_input jsonb
) RETURNS uuid
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_receipt workplace_command_receipts%ROWTYPE;
BEGIN
    IF coalesce(length(p_input->>'idempotency_key'), 0) NOT BETWEEN 1 AND 128 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_receipt FROM workplace_command_receipts
    WHERE actor_id = p_actor AND clinic_id = p_clinic AND operation = p_operation
        AND key_digest = workplace_digest(p_input->>'idempotency_key');
    IF FOUND AND v_receipt.payload_digest <> workplace_digest(
        (p_input - ARRAY['locale', 'token_digest', 'idempotency_key'])::text
    ) THEN RAISE EXCEPTION 'conflict'; END IF;
    RETURN v_receipt.outcome_id;
END
$$;

CREATE FUNCTION workplace_save_receipt(
    p_actor uuid, p_clinic uuid, p_operation text, p_input jsonb, p_id uuid
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO workplace_command_receipts (actor_id, clinic_id, operation, key_digest, payload_digest, outcome_id)
    VALUES (
        p_actor, p_clinic, p_operation, workplace_digest(p_input->>'idempotency_key'),
        workplace_digest((p_input - ARRAY['locale', 'token_digest', 'idempotency_key'])::text), p_id
    )
$$;

CREATE FUNCTION workplace_create(
    p_actor uuid, p_mfa timestamptz, p_clinic uuid, p_branch uuid, p_input jsonb
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_role text := p_input->>'role';
    v_email_digest text := workplace_digest(p_input->>'recipient_email');
    v_elevated boolean := v_role IN ('clinic_manager', 'clinic_owner');
    v_target uuid;
    v_role_id uuid;
    v_existing invitations%ROWTYPE;
    v_id uuid;
    v_view jsonb;
    v_now timestamptz;
BEGIN
    IF p_branch IS NOT NULL AND NOT EXISTS (
        SELECT FROM clinic_memberships m
        JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id)
            AND g.revoked_at IS NULL
        JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
        JOIN branches b ON (b.clinic_id, b.id) = (p_clinic, p_branch) AND b.status = 'active'
        WHERE m.clinic_id = p_clinic AND m.user_id = p_actor AND m.status = 'active'
            AND (g.branch_id = p_branch OR (g.branch_id IS NULL AND r.code = 'clinic_owner'))
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    PERFORM workplace_assert_grant_ceiling(p_actor, p_clinic, p_branch, v_role);
    SELECT id INTO v_role_id FROM roles WHERE code = v_role AND enabled AND scope = 'clinic';
    IF NOT FOUND THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF v_elevated THEN PERFORM workplace_assert_fresh_mfa(p_mfa); END IF;

    v_id := workplace_receipt(p_actor, p_clinic, 'create', p_input);
    IF v_id IS NOT NULL THEN
        RETURN workplace_invitation_view(v_id, p_input->>'locale');
    END IF;

    SELECT user_id INTO v_target FROM workplace_verified_recipients WHERE email_digest = v_email_digest;
    IF NOT FOUND OR v_target = p_actor THEN RAISE EXCEPTION 'not_found'; END IF;
    PERFORM workplace_assert_recipient(v_target, v_email_digest);
    IF EXISTS (
        SELECT FROM clinic_memberships WHERE clinic_id = p_clinic AND user_id = v_target AND status = 'suspended'
    ) THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF EXISTS (
        SELECT FROM user_roles WHERE clinic_id = p_clinic AND user_id = v_target
            AND role_id = v_role_id AND branch_id IS NOT DISTINCT FROM p_branch AND revoked_at IS NULL
    ) THEN RAISE EXCEPTION 'conflict'; END IF;
    SELECT * INTO v_existing FROM invitations WHERE clinic_id = p_clinic
        AND branch_id IS NOT DISTINCT FROM p_branch AND recipient_id = v_target
        AND accepted_at IS NULL AND rejected_at IS NULL AND revoked_at IS NULL AND expired_at IS NULL FOR UPDATE;
    IF FOUND THEN
        IF v_existing.expires_at <= clock_timestamp() THEN
            UPDATE invitations SET expired_at = clock_timestamp() WHERE id = v_existing.id;
        ELSE
            IF NOT coalesce((p_input->>'resend')::boolean, false)
                OR v_existing.invited_by <> p_actor OR v_existing.role_id <> v_role_id THEN
                RAISE EXCEPTION 'conflict';
            END IF;
            UPDATE invitations SET revoked_at = clock_timestamp() WHERE id = v_existing.id;
        END IF;
    END IF;
    v_now := clock_timestamp();
    INSERT INTO invitations (
        clinic_id, branch_id, role_id, recipient_id, email_digest, token_digest, invited_by,
        created_at, updated_at, expires_at
    ) VALUES (
        p_clinic, p_branch, v_role_id, v_target, v_email_digest,
        CASE WHEN NOT v_elevated THEN p_input->>'token_digest' END,
        p_actor, v_now, v_now, v_now + interval '24 hours'
    ) RETURNING id INTO v_id;
    PERFORM workplace_save_receipt(p_actor, p_clinic, 'create', p_input, v_id);
    v_view := workplace_invitation_view(v_id, p_input->>'locale');
    IF NOT v_elevated THEN
        v_view := v_view || jsonb_build_object('_delivery_email', p_input->>'recipient_email', '_delivery_ttl', 86400);
    END IF;
    RETURN v_view;
END
$$;

CREATE FUNCTION workplace_approve(
    p_actor uuid, p_mfa timestamptz, p_clinic uuid, p_input jsonb
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_invite invitations%ROWTYPE;
    v_role text;
    v_email text;
    v_id uuid;
BEGIN
    IF NOT workplace_is_owner(p_actor, p_clinic)
        OR NOT workplace_has_permission(p_actor, p_clinic, NULL, 'team.manage') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(p_mfa);
    SELECT * INTO v_invite FROM invitations WHERE clinic_id = p_clinic
        AND id = (p_input->>'invitation_id')::uuid FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF p_actor IN (v_invite.invited_by, v_invite.recipient_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
    v_id := workplace_receipt(p_actor, p_clinic, 'approve', p_input);
    IF v_id IS NOT NULL THEN RETURN workplace_invitation_view(v_id, p_input->>'locale'); END IF;
    IF v_invite.expired_at IS NOT NULL OR v_invite.expires_at <= clock_timestamp() THEN
        RAISE EXCEPTION 'expired';
    END IF;
    IF v_invite.token_digest IS NOT NULL OR num_nonnulls(
        v_invite.revoked_at, v_invite.accepted_at, v_invite.rejected_at
    ) > 0 THEN RAISE EXCEPTION 'conflict'; END IF;
    SELECT code INTO v_role FROM roles WHERE id = v_invite.role_id AND enabled;
    IF NOT FOUND OR v_role NOT IN ('clinic_owner', 'clinic_manager') THEN RAISE EXCEPTION 'forbidden'; END IF;
    PERFORM workplace_assert_grant_ceiling(v_invite.invited_by, p_clinic, v_invite.branch_id, v_role);
    v_email := workplace_assert_recipient(v_invite.recipient_id, v_invite.email_digest);
    UPDATE invitations SET
        token_digest = p_input->>'token_digest', approved_by = p_actor, approved_at = clock_timestamp()
    WHERE id = v_invite.id;
    PERFORM workplace_save_receipt(p_actor, p_clinic, 'approve', p_input, v_invite.id);
    RETURN workplace_invitation_view(v_invite.id, p_input->>'locale') || jsonb_build_object(
        '_delivery_email', v_email,
        '_delivery_ttl', greatest(0, floor(extract(epoch FROM v_invite.expires_at - clock_timestamp())))
    );
END
$$;

CREATE FUNCTION workplace_refresh_membership(p_id uuid) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    UPDATE clinic_memberships AS m SET
        auth_version = auth_version + 1,
        status = CASE WHEN EXISTS (
            SELECT FROM user_roles g WHERE g.membership_id = m.id AND g.revoked_at IS NULL
        ) THEN m.status ELSE 'revoked' END,
        ended_at = CASE WHEN EXISTS (
            SELECT FROM user_roles g WHERE g.membership_id = m.id AND g.revoked_at IS NULL
        ) THEN m.ended_at ELSE clock_timestamp() END
    WHERE m.id = p_id
$$;

CREATE FUNCTION workplace_recipient_action(p_actor uuid, p_mfa timestamptz, p_operation text, p_input jsonb)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_invite invitations%ROWTYPE;
    v_role text;
    v_member_id uuid;
    v_member_status text;
    v_name text;
    v_departing_owner_membership uuid;
    v_replayed uuid;
    v_receipt_input jsonb;
BEGIN
    SELECT * INTO v_invite FROM invitations WHERE token_digest = p_input->>'token_digest'
        AND recipient_id = p_actor FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    PERFORM workplace_assert_recipient(p_actor, v_invite.email_digest);
    IF p_operation = 'accept' THEN
        v_receipt_input := p_input || jsonb_build_object('invitation_id', v_invite.id);
        v_replayed := workplace_receipt(p_actor, v_invite.clinic_id, 'accept', v_receipt_input);
        IF v_replayed IS NOT NULL THEN
            RETURN workplace_invitation_view(v_replayed, p_input->>'locale');
        END IF;
    END IF;
    IF num_nonnulls(v_invite.revoked_at, v_invite.accepted_at, v_invite.rejected_at) > 0 THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    IF v_invite.expired_at IS NOT NULL OR v_invite.expires_at <= clock_timestamp() THEN
        RAISE EXCEPTION 'expired';
    END IF;
    IF p_operation = 'decline' THEN
        UPDATE invitations SET rejected_at = clock_timestamp() WHERE id = v_invite.id;
        RETURN workplace_invitation_view(v_invite.id, p_input->>'locale');
    END IF;
    SELECT code INTO v_role FROM roles WHERE id = v_invite.role_id AND enabled;
    IF NOT FOUND THEN RAISE EXCEPTION 'forbidden'; END IF;
    PERFORM workplace_assert_grant_ceiling(v_invite.invited_by, v_invite.clinic_id, v_invite.branch_id, v_role);
    IF v_role IN ('clinic_manager', 'clinic_owner') AND (
        v_invite.approved_by IS NULL OR NOT workplace_is_owner(v_invite.approved_by, v_invite.clinic_id)
        OR NOT workplace_has_permission(v_invite.approved_by, v_invite.clinic_id, NULL, 'team.manage')
    ) THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF p_operation = 'preview' THEN
        RETURN workplace_invitation_view(v_invite.id, p_input->>'locale');
    END IF;
    IF v_role IN ('clinic_manager', 'clinic_owner') THEN PERFORM workplace_assert_fresh_mfa(p_mfa); END IF;
    SELECT id, status INTO v_member_id, v_member_status FROM clinic_memberships
    WHERE clinic_id = v_invite.clinic_id AND user_id = p_actor AND status <> 'revoked' FOR UPDATE;
    IF NOT FOUND THEN
        SELECT display_name INTO v_name FROM users WHERE id = p_actor;
        IF nullif(btrim(v_name), '') IS NULL THEN RAISE EXCEPTION 'forbidden'; END IF;
        INSERT INTO clinic_memberships (clinic_id, user_id, status, display_name, joined_at)
        VALUES (v_invite.clinic_id, p_actor, 'active', v_name, clock_timestamp()) RETURNING id INTO v_member_id;
    ELSIF v_member_status = 'invited' THEN
        UPDATE clinic_memberships SET status = 'active', joined_at = clock_timestamp(), auth_version = auth_version + 1
        WHERE id = v_member_id;
    ELSIF v_member_status = 'suspended' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
    VALUES (p_actor, v_invite.role_id, v_invite.clinic_id, v_member_id, v_invite.branch_id, v_invite.invited_by);
    PERFORM workplace_refresh_membership(v_member_id);
    IF v_role = 'clinic_owner' THEN
        UPDATE user_roles SET revoked_at = clock_timestamp() WHERE clinic_id = v_invite.clinic_id
            AND user_id = v_invite.invited_by AND role_id = v_invite.role_id AND branch_id IS NULL
            AND revoked_at IS NULL RETURNING membership_id INTO v_departing_owner_membership;
        IF NOT FOUND THEN RAISE EXCEPTION 'conflict'; END IF;
        PERFORM workplace_refresh_membership(v_departing_owner_membership);
    END IF;
    UPDATE invitations SET accepted_at = clock_timestamp() WHERE id = v_invite.id;
    PERFORM workplace_save_receipt(p_actor, v_invite.clinic_id, 'accept', v_receipt_input, v_invite.id);
    RETURN workplace_invitation_view(v_invite.id, p_input->>'locale');
END
$$;

CREATE FUNCTION workplace_owner_count(p_clinic uuid) RETURNS bigint
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT count(*) FROM user_roles g
    JOIN roles r ON r.id = g.role_id AND r.code = 'clinic_owner' AND r.enabled
    JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
        AND m.status = 'active'
    JOIN users u ON u.id = g.user_id AND u.status = 'active' AND u.audience = 'staff'
        AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved')
    WHERE g.clinic_id = p_clinic AND g.branch_id IS NULL AND g.revoked_at IS NULL
$$;

CREATE FUNCTION workplace_member_view(
    p_clinic uuid, p_branch uuid, p_member uuid DEFAULT NULL
) RETURNS SETOF jsonb
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object(
        'id', m.id, 'display_name', m.display_name, 'revision', m.version, 'status', m.status,
        'grants', coalesce(grants.items, '[]'::jsonb)
    )
    FROM clinic_memberships m
    JOIN users u ON u.id = m.user_id AND u.status = 'active'
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(jsonb_build_object('id', g.id, 'role', r.code, 'branch_id', g.branch_id)
            ORDER BY r.code, g.branch_id, g.id) AS items
        FROM user_roles g JOIN roles r ON r.id = g.role_id AND r.enabled
        WHERE (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id)
            AND g.revoked_at IS NULL
            AND (p_branch IS NULL OR g.branch_id = p_branch)
    ) grants
    WHERE m.clinic_id = p_clinic AND (m.status IN ('active', 'suspended') OR p_member IS NOT NULL)
        AND (p_member IS NULL OR m.id = p_member)
        AND (grants.items IS NOT NULL OR p_member IS NOT NULL)
    ORDER BY m.display_name, m.id
    LIMIT 100
$$;

CREATE FUNCTION workplace_update(p_actor uuid, p_clinic uuid, p_input jsonb)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_action text := p_input->>'action';
    v_member clinic_memberships%ROWTYPE;
    v_grant user_roles%ROWTYPE;
    v_old_role text;
    v_new_role text := p_input->>'role';
    v_new_role_id uuid;
    v_branch uuid := (p_input->>'branch_id')::uuid;
    v_is_owner boolean := workplace_is_owner(p_actor, p_clinic);
    v_replayed uuid;
    v_result jsonb;
BEGIN
    IF v_action NOT IN ('suspend', 'revoke', 'replace') OR (v_action <> 'replace' AND (
        v_branch IS NOT NULL OR v_new_role IS NOT NULL
    )) THEN RAISE EXCEPTION 'validation_error'; END IF;
    SELECT * INTO v_member FROM clinic_memberships WHERE clinic_id = p_clinic
        AND id = (p_input->>'member_id')::uuid FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO v_grant FROM user_roles WHERE (clinic_id, user_id, membership_id, id)
        = (p_clinic, v_member.user_id, v_member.id, (p_input->>'grant_id')::uuid) FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF NOT workplace_has_permission(p_actor, p_clinic, v_grant.branch_id, 'team.manage') THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    SELECT code INTO v_old_role FROM roles WHERE id = v_grant.role_id;
    IF NOT v_is_owner AND v_old_role <> 'receptionist' THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF v_action = 'suspend' AND NOT v_is_owner THEN RAISE EXCEPTION 'forbidden'; END IF;
    v_replayed := workplace_receipt(p_actor, p_clinic, 'update', p_input);
    IF v_replayed IS NOT NULL THEN
        RETURN (SELECT workplace_member_view(p_clinic, v_grant.branch_id, v_replayed))
            || jsonb_build_object('_audit_branch', v_grant.branch_id);
    END IF;
    IF v_member.status <> 'active' OR v_grant.revoked_at IS NOT NULL THEN RAISE EXCEPTION 'conflict'; END IF;
    IF v_member.version IS DISTINCT FROM (p_input->>'revision')::integer THEN RAISE EXCEPTION 'stale_revision'; END IF;
    IF v_old_role = 'clinic_owner' OR (v_action = 'suspend' AND EXISTS (
        SELECT FROM user_roles g JOIN roles r ON r.id = g.role_id AND r.code = 'clinic_owner'
        WHERE g.membership_id = v_member.id AND g.revoked_at IS NULL
    )) THEN
        IF v_action <> 'revoke' OR v_member.user_id <> p_actor THEN RAISE EXCEPTION 'forbidden'; END IF;
        IF workplace_owner_count(p_clinic) <= 1 THEN RAISE EXCEPTION 'conflict'; END IF;
    END IF;
    IF v_action = 'replace' THEN
        IF v_new_role IS NULL OR v_new_role IN ('clinic_owner', 'clinic_manager') THEN RAISE EXCEPTION 'forbidden'; END IF;
        PERFORM workplace_assert_grant_ceiling(p_actor, p_clinic, v_branch, v_new_role);
        SELECT id INTO v_new_role_id FROM roles WHERE code = v_new_role AND enabled AND scope = 'clinic';
        IF NOT FOUND THEN RAISE EXCEPTION 'forbidden'; END IF;
    END IF;
    IF v_action = 'suspend' THEN
        UPDATE clinic_memberships SET status = 'suspended', auth_version = auth_version + 1
        WHERE id = v_member.id;
    ELSE
        UPDATE user_roles SET revoked_at = clock_timestamp() WHERE id = v_grant.id;
        IF v_action = 'replace' THEN
            INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
            VALUES (v_member.user_id, v_new_role_id, p_clinic, v_member.id, v_branch, p_actor);
        END IF;
        PERFORM workplace_refresh_membership(v_member.id);
    END IF;
    PERFORM workplace_save_receipt(p_actor, p_clinic, 'update', p_input, v_member.id);
    SELECT workplace_member_view(p_clinic, coalesce(v_branch, v_grant.branch_id), v_member.id) INTO v_result;
    RETURN v_result || jsonb_build_object('_audit_branch', v_grant.branch_id);
END
$$;

CREATE FUNCTION workplace_revoke(p_actor uuid, p_clinic uuid, p_input jsonb)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_invite invitations%ROWTYPE;
    v_role text;
BEGIN
    SELECT * INTO v_invite FROM invitations WHERE clinic_id = p_clinic
        AND id = (p_input->>'invitation_id')::uuid
        AND workplace_has_permission(p_actor, p_clinic, branch_id, 'team.manage') FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT code INTO v_role FROM roles WHERE id = v_invite.role_id;
    PERFORM workplace_assert_grant_ceiling(p_actor, p_clinic, v_invite.branch_id, v_role);
    IF v_invite.expired_at IS NOT NULL OR v_invite.expires_at <= clock_timestamp() THEN
        RAISE EXCEPTION 'expired';
    END IF;
    IF v_invite.accepted_at IS NOT NULL OR v_invite.rejected_at IS NOT NULL THEN RAISE EXCEPTION 'conflict'; END IF;
    IF v_invite.revoked_at IS NULL THEN
        UPDATE invitations SET revoked_at = clock_timestamp() WHERE id = v_invite.id;
    END IF;
    RETURN workplace_invitation_view(v_invite.id, p_input->>'locale');
END
$$;

CREATE FUNCTION workplace_list(
    p_actor uuid, p_clinic uuid, p_branch uuid, p_operation text, p_input jsonb
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_items jsonb;
BEGIN
    IF NOT workplace_has_permission(p_actor, p_clinic, p_branch, 'team.manage') THEN
        RAISE EXCEPTION '%', CASE WHEN p_branch IS NULL THEN 'forbidden' ELSE 'not_found' END;
    END IF;
    IF p_operation = 'members' THEN
        SELECT jsonb_agg(item) INTO v_items FROM workplace_member_view(p_clinic, p_branch) item;
    ELSE
        SELECT jsonb_agg(item ORDER BY created_at DESC, id) INTO v_items FROM (
            SELECT id, created_at, workplace_invitation_view(id, p_input->>'locale') AS item
            FROM invitations
            WHERE clinic_id = p_clinic AND (p_branch IS NULL OR branch_id = p_branch)
            ORDER BY created_at DESC, id
            LIMIT 100
        ) scoped;
    END IF;
    RETURN jsonb_build_object('items', coalesce(v_items, '[]'::jsonb));
END
$$;

CREATE FUNCTION workplace_execute(p_operation text, p_input jsonb, p_request_id text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_mfa timestamptz;
    v_clinic uuid := (p_input->>'clinic_id')::uuid;
    v_branch uuid := (p_input->>'branch_id')::uuid;
    v_recipient_action boolean := p_operation IN ('preview', 'accept', 'decline');
    v_result jsonb;
BEGIN
    IF p_operation NOT IN (
        'create', 'list_invitations', 'preview', 'accept', 'decline', 'revoke', 'members', 'update',
        'approve', 'check_access'
    ) THEN RAISE EXCEPTION 'validation_error'; END IF;
    SELECT actor_id INTO v_actor FROM account_session_identity() WHERE audience = 'staff';
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF v_recipient_action THEN
        SELECT clinic_id INTO v_clinic FROM invitations
        WHERE token_digest = p_input->>'token_digest' AND recipient_id = v_actor;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    ELSIF NOT EXISTS (
        SELECT FROM clinic_memberships m JOIN user_roles g
            ON (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id) AND g.revoked_at IS NULL
        WHERE m.clinic_id = v_clinic AND m.user_id = v_actor AND m.status = 'active'
    ) THEN RAISE EXCEPTION 'not_found'; END IF;

    -- One lock order for every command. Acquire the clinic before the invitation,
    -- member and grant rows, then recheck the session and authorization.
    PERFORM FROM clinics WHERE id = v_clinic AND status = 'active' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT i.mfa_at INTO v_mfa FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp()
        AND s.last_seen_at + interval '15 minutes' > clock_timestamp()
        AND s.created_at + interval '8 hours' > clock_timestamp()
    JOIN users u ON u.id = i.actor_id AND u.audience = 'staff'
    WHERE i.audience = 'staff' AND i.actor_id = v_actor;
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF v_mfa IS NULL OR v_mfa > clock_timestamp() THEN RAISE EXCEPTION 'mfa_required'; END IF;

    CASE p_operation
        WHEN 'create' THEN v_result := workplace_create(v_actor, v_mfa, v_clinic, v_branch, p_input);
        WHEN 'approve' THEN v_result := workplace_approve(v_actor, v_mfa, v_clinic, p_input);
        WHEN 'revoke' THEN v_result := workplace_revoke(v_actor, v_clinic, p_input);
        WHEN 'update' THEN v_result := workplace_update(v_actor, v_clinic, p_input);
        WHEN 'check_access' THEN
            IF p_input->>'permission' IS DISTINCT FROM 'roster.read' OR v_branch IS NULL
                OR NOT workplace_has_permission(v_actor, v_clinic, v_branch, 'roster.read') THEN
                RAISE EXCEPTION 'forbidden';
            END IF;
            v_result := jsonb_build_object('allowed', true);
        ELSE
            IF v_recipient_action THEN
                v_result := workplace_recipient_action(v_actor, v_mfa, p_operation, p_input);
            ELSE
                v_result := workplace_list(v_actor, v_clinic, v_branch, p_operation, p_input);
            END IF;
    END CASE;
    v_branch := CASE WHEN p_operation = 'update' THEN (v_result->>'_audit_branch')::uuid
        ELSE coalesce((v_result->>'branch_id')::uuid, v_branch) END;
    INSERT INTO audit_logs (
        actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id,
        result, reason_code, workplace_revision
    ) VALUES (
        v_actor, v_clinic, v_branch, p_request_id, 'workplace_' || p_operation, 'assignment',
        (v_result->>'id')::uuid, 'allow', 'authorized', (v_result->>'revision')::integer
    );
    RETURN v_result - '_audit_branch';
END
$$;

CREATE FUNCTION workplace_record_denial(p_operation text, p_reason text, p_request_id text)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_actor uuid;
BEGIN
    IF p_operation NOT IN (
        'create', 'list_invitations', 'preview', 'accept', 'decline', 'revoke', 'members', 'update',
        'approve', 'check_access'
    ) THEN RAISE EXCEPTION 'validation_error'; END IF;
    SELECT actor_id INTO v_actor FROM account_session_identity() WHERE audience = 'staff';
    INSERT INTO audit_logs (actor_id, request_id, action, resource_type, result, reason_code)
    VALUES (v_actor, p_request_id, 'workplace_' || p_operation, 'assignment', 'deny', p_reason);
END
$$;

REVOKE ALL ON FUNCTION
    workplace_seed_role_permissions(), workplace_digest(text),
    workplace_has_permission(uuid, uuid, uuid, text), workplace_is_owner(uuid, uuid),
    workplace_verified_email(uuid, text), workplace_invitation_view(uuid, text),
    workplace_assert_recipient(uuid, text), workplace_assert_grant_ceiling(uuid, uuid, uuid, text),
    workplace_assert_fresh_mfa(timestamptz), workplace_receipt(uuid, uuid, text, jsonb),
    workplace_save_receipt(uuid, uuid, text, jsonb, uuid), workplace_create(uuid, timestamptz, uuid, uuid, jsonb),
    workplace_approve(uuid, timestamptz, uuid, jsonb), workplace_recipient_action(uuid, timestamptz, text, jsonb),
    workplace_refresh_membership(uuid),
    workplace_owner_count(uuid), workplace_member_view(uuid, uuid, uuid), workplace_update(uuid, uuid, jsonb),
    workplace_revoke(uuid, uuid, jsonb), workplace_list(uuid, uuid, uuid, text, jsonb),
    workplace_execute(text, jsonb, text), workplace_record_denial(text, text, text)
FROM PUBLIC;
