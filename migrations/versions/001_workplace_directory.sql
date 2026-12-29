-- Frozen tables and indexes for the first disposable directory revision.

CREATE TABLE clinics (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	name_ar VARCHAR NOT NULL,
	name_en VARCHAR NOT NULL,
	status VARCHAR NOT NULL,
	CONSTRAINT pk_clinics PRIMARY KEY (id),
	CONSTRAINT ck_clinics_positive_version CHECK (version > 0),
	CONSTRAINT ck_clinics_nonblank_labels CHECK (btrim(name_ar) <> '' AND btrim(name_en) <> ''),
	CONSTRAINT ck_clinics_status CHECK (status IN ('draft', 'review', 'active', 'suspended', 'archived'))
);

CREATE TABLE permissions (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	code VARCHAR NOT NULL,
	scope VARCHAR NOT NULL,
	enabled BOOLEAN DEFAULT true NOT NULL,
	CONSTRAINT pk_permissions PRIMARY KEY (id),
	CONSTRAINT ck_permissions_positive_version CHECK (version > 0),
	CONSTRAINT ck_permissions_scope CHECK (scope IN ('platform', 'clinic', 'patient')),
	CONSTRAINT ck_permissions_directory_operation CHECK (code = 'roster.read' AND scope = 'clinic'),
	CONSTRAINT uq_permissions_code UNIQUE (code)
);

CREATE TABLE roles (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	code VARCHAR NOT NULL,
	scope VARCHAR NOT NULL,
	enabled BOOLEAN DEFAULT true NOT NULL,
	labels JSONB NOT NULL,
	CONSTRAINT pk_roles PRIMARY KEY (id),
	CONSTRAINT ck_roles_positive_version CHECK (version > 0),
	CONSTRAINT ck_roles_scope CHECK (scope IN ('platform', 'clinic', 'patient')),
	CONSTRAINT ck_roles_matrix_code CHECK (code IN ('platform_super_admin', 'platform_support', 'clinic_owner', 'clinic_manager', 'doctor', 'receptionist', 'accountant', 'patient')),
	CONSTRAINT ck_roles_matrix_scope CHECK (CASE WHEN code IN ('platform_super_admin', 'platform_support') THEN scope = 'platform' WHEN code = 'patient' THEN scope = 'patient' ELSE scope = 'clinic' END),
	CONSTRAINT ck_roles_bilingual_labels CHECK (jsonb_typeof(labels) = 'object' AND labels ?& ARRAY['ar', 'en'] AND jsonb_typeof(labels->'ar') = 'string' AND jsonb_typeof(labels->'en') = 'string' AND length(labels->>'ar') BETWEEN 1 AND 128 AND length(labels->>'en') BETWEEN 1 AND 128),
	CONSTRAINT uq_roles_code UNIQUE (code)
);

CREATE TABLE users (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	status VARCHAR NOT NULL,
	auth_version INTEGER DEFAULT 1 NOT NULL,
	CONSTRAINT pk_users PRIMARY KEY (id),
	CONSTRAINT ck_users_positive_version CHECK (version > 0),
	CONSTRAINT ck_users_status CHECK (status IN ('active', 'suspended', 'erased')),
	CONSTRAINT ck_users_positive_auth_version CHECK (auth_version > 0)
);

CREATE TABLE branches (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	name_ar VARCHAR NOT NULL,
	name_en VARCHAR NOT NULL,
	clinic_id UUID NOT NULL,
	status VARCHAR NOT NULL,
	CONSTRAINT pk_branches PRIMARY KEY (id),
	CONSTRAINT ck_branches_positive_version CHECK (version > 0),
	CONSTRAINT ck_branches_nonblank_labels CHECK (btrim(name_ar) <> '' AND btrim(name_en) <> ''),
	CONSTRAINT uq_branches_clinic_id_id UNIQUE (clinic_id, id),
	CONSTRAINT ck_branches_status CHECK (status IN ('active', 'suspended', 'archived')),
	CONSTRAINT fk_branches_clinic_id FOREIGN KEY(clinic_id) REFERENCES clinics (id)
);

CREATE TABLE clinic_memberships (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	clinic_id UUID NOT NULL,
	user_id UUID NOT NULL,
	status VARCHAR NOT NULL,
	auth_version INTEGER DEFAULT 1 NOT NULL,
	display_name VARCHAR NOT NULL,
	public_staff_ref UUID DEFAULT gen_random_uuid() NOT NULL,
	CONSTRAINT pk_clinic_memberships PRIMARY KEY (id),
	CONSTRAINT ck_clinic_memberships_positive_version CHECK (version > 0),
	CONSTRAINT uq_clinic_memberships_clinic_id_user_id_id UNIQUE (clinic_id, user_id, id),
	CONSTRAINT uq_clinic_memberships_clinic_id_public_staff_ref UNIQUE (clinic_id, public_staff_ref),
	CONSTRAINT ck_clinic_memberships_status CHECK (status IN ('invited', 'active', 'suspended', 'revoked')),
	CONSTRAINT ck_clinic_memberships_positive_auth_version CHECK (auth_version > 0),
	CONSTRAINT ck_clinic_memberships_nonblank_name CHECK (btrim(display_name) <> ''),
	CONSTRAINT fk_clinic_memberships_clinic_id FOREIGN KEY(clinic_id) REFERENCES clinics (id),
	CONSTRAINT fk_clinic_memberships_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_clinic_memberships_user_id ON clinic_memberships (user_id);

CREATE UNIQUE INDEX uq_clinic_memberships_open ON clinic_memberships (clinic_id, user_id) WHERE status != 'revoked';

CREATE TABLE role_permissions (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	role_id UUID NOT NULL,
	permission_id UUID NOT NULL,
	valid_from TIMESTAMP WITH TIME ZONE NOT NULL,
	valid_until TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_role_permissions PRIMARY KEY (id),
	CONSTRAINT ck_role_permissions_positive_version CHECK (version > 0),
	CONSTRAINT uq_role_permissions_role_id_permission_id_valid_from UNIQUE (role_id, permission_id, valid_from),
	CONSTRAINT ck_role_permissions_ordered_window CHECK (valid_until IS NULL OR valid_until > valid_from),
	CONSTRAINT fk_role_permissions_role_id FOREIGN KEY(role_id) REFERENCES roles (id),
	CONSTRAINT fk_role_permissions_permission_id FOREIGN KEY(permission_id) REFERENCES permissions (id),
	CONSTRAINT ex_role_permissions_window EXCLUDE USING gist (role_id WITH =, permission_id WITH =, tstzrange(valid_from, valid_until) WITH &&)
);

CREATE INDEX ix_role_permissions_permission_id ON role_permissions (permission_id);

CREATE TABLE sessions (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	user_id UUID NOT NULL,
	token_digest VARCHAR(64) NOT NULL,
	auth_version INTEGER NOT NULL,
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	revoked_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_sessions PRIMARY KEY (id),
	CONSTRAINT ck_sessions_positive_version CHECK (version > 0),
	CONSTRAINT ck_sessions_positive_auth_version CHECK (auth_version > 0),
	CONSTRAINT ck_sessions_digest_format CHECK (token_digest ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_sessions_valid_lifetime CHECK (last_seen_at < expires_at),
	CONSTRAINT fk_sessions_user_id FOREIGN KEY(user_id) REFERENCES users (id),
	CONSTRAINT uq_sessions_token_digest UNIQUE (token_digest)
);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE TABLE staff_links (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	legacy_staff_id INTEGER NOT NULL,
	user_id UUID NOT NULL,
	reviewed_by UUID NOT NULL,
	revoked_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_staff_links PRIMARY KEY (id),
	CONSTRAINT ck_staff_links_positive_version CHECK (version > 0),
	CONSTRAINT ck_staff_links_positive_staff_id CHECK (legacy_staff_id > 0),
	CONSTRAINT ck_staff_links_independent_reviewer CHECK (reviewed_by <> user_id),
	CONSTRAINT uq_staff_links_legacy_staff_id UNIQUE (legacy_staff_id),
	CONSTRAINT uq_staff_links_user_id UNIQUE (user_id),
	CONSTRAINT fk_staff_links_user_id FOREIGN KEY(user_id) REFERENCES users (id),
	CONSTRAINT fk_staff_links_reviewed_by FOREIGN KEY(reviewed_by) REFERENCES users (id)
);

CREATE INDEX ix_staff_links_reviewed_by ON staff_links (reviewed_by);

CREATE TABLE audit_logs (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	actor_id UUID,
	clinic_id UUID,
	branch_id UUID,
	request_id VARCHAR(64) NOT NULL,
	action VARCHAR NOT NULL,
	resource_type VARCHAR NOT NULL,
	resource_id UUID,
	result VARCHAR NOT NULL,
	reason_code VARCHAR NOT NULL,
	CONSTRAINT pk_audit_logs PRIMARY KEY (id),
	CONSTRAINT fk_audit_logs_clinic_id_branch_id FOREIGN KEY(clinic_id, branch_id) REFERENCES branches (clinic_id, id),
	CONSTRAINT ck_audit_logs_branch_requires_clinic CHECK (clinic_id IS NOT NULL OR branch_id IS NULL),
	CONSTRAINT ck_audit_logs_request_id CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
	CONSTRAINT ck_audit_logs_action CHECK (action IN ('discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration')),
	CONSTRAINT ck_audit_logs_resource_type CHECK (resource_type IN ('assignment', 'directory', 'roster')),
	CONSTRAINT ck_audit_logs_decision CHECK ((result = 'allow' AND actor_id IS NOT NULL AND reason_code = 'authorized') OR (result = 'deny' AND reason_code IN ('unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable'))),
	CONSTRAINT ck_audit_logs_discovery_without_scope CHECK (action <> 'discovery' OR (clinic_id IS NULL AND branch_id IS NULL AND resource_id IS NULL)),
	CONSTRAINT fk_audit_logs_actor_id FOREIGN KEY(actor_id) REFERENCES users (id),
	CONSTRAINT fk_audit_logs_clinic_id FOREIGN KEY(clinic_id) REFERENCES clinics (id)
);

CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id);

CREATE INDEX ix_audit_logs_request_id ON audit_logs (request_id);

CREATE TABLE user_roles (
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	user_id UUID NOT NULL,
	role_id UUID NOT NULL,
	clinic_id UUID NOT NULL,
	membership_id UUID NOT NULL,
	branch_id UUID,
	granted_by UUID NOT NULL,
	revoked_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_user_roles PRIMARY KEY (id),
	CONSTRAINT ck_user_roles_positive_version CHECK (version > 0),
	CONSTRAINT fk_user_roles_clinic_id_user_id_membership_id FOREIGN KEY(clinic_id, user_id, membership_id) REFERENCES clinic_memberships (clinic_id, user_id, id),
	CONSTRAINT fk_user_roles_clinic_id_branch_id FOREIGN KEY(clinic_id, branch_id) REFERENCES branches (clinic_id, id),
	CONSTRAINT fk_user_roles_user_id FOREIGN KEY(user_id) REFERENCES users (id),
	CONSTRAINT fk_user_roles_role_id FOREIGN KEY(role_id) REFERENCES roles (id),
	CONSTRAINT fk_user_roles_clinic_id FOREIGN KEY(clinic_id) REFERENCES clinics (id),
	CONSTRAINT fk_user_roles_granted_by FOREIGN KEY(granted_by) REFERENCES users (id)
);

CREATE INDEX ix_user_roles_branch ON user_roles (clinic_id, branch_id);

CREATE INDEX ix_user_roles_granted_by ON user_roles (granted_by);

CREATE INDEX ix_user_roles_membership ON user_roles (clinic_id, user_id, membership_id);

CREATE INDEX ix_user_roles_role_id ON user_roles (role_id);

CREATE INDEX ix_user_roles_user ON user_roles (user_id);

CREATE UNIQUE INDEX uq_user_roles_live ON user_roles (user_id, role_id, clinic_id, branch_id) NULLS NOT DISTINCT WHERE revoked_at IS NULL;

-- The runtime role cannot query identity tables. Each scoped statement rechecks
-- the currently paired session and account link inside the database.
CREATE FUNCTION directory_identity() RETURNS TABLE (
    actor_id uuid, session_id uuid, link_id uuid, identity_version integer,
    link_version integer, session_version integer
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT u.id, s.id, l.id, u.auth_version, l.version, s.version
    FROM sessions s JOIN users u ON u.id = s.user_id
    JOIN staff_links l ON l.user_id = u.id
    WHERE s.token_digest = current_setting('caredesk.token_digest', true)
      AND l.legacy_staff_id::text = current_setting('caredesk.legacy_staff_id', true)
      AND u.status = 'active' AND s.auth_version = u.auth_version
      AND s.revoked_at IS NULL AND l.revoked_at IS NULL
      AND s.expires_at > statement_timestamp()
      AND s.created_at + interval '8 hours' > statement_timestamp()
      AND s.last_seen_at + interval '15 minutes' > statement_timestamp()
$$;

CREATE FUNCTION directory_assignments() RETURNS TABLE (
    clinic_id uuid, branch_id uuid, membership_id uuid, grant_id uuid, role_id uuid,
    permission_id uuid, window_id uuid, clinic_version integer, branch_version integer,
    membership_version integer, membership_auth_version integer, grant_version integer,
    role_version integer, permission_version integer, window_version integer
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT c.id, b.id, m.id, g.id, r.id, p.id, rp.id, c.version, b.version,
           m.version, m.auth_version, g.version, r.version, p.version, rp.version
    FROM directory_identity() i
    JOIN clinic_memberships m ON m.user_id = i.actor_id AND m.status = 'active'
    JOIN clinics c ON c.id = m.clinic_id AND c.status = 'active'
    JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id) = (c.id, i.actor_id, m.id)
        AND g.revoked_at IS NULL
    JOIN roles r ON r.id = g.role_id AND r.enabled AND r.scope = 'clinic'
    JOIN branches b ON b.clinic_id = c.id AND b.status = 'active'
        AND (b.id = g.branch_id OR (g.branch_id IS NULL AND r.code = 'clinic_owner'))
    JOIN role_permissions rp ON rp.role_id = r.id
        AND rp.valid_from <= statement_timestamp()
        AND (rp.valid_until IS NULL OR statement_timestamp() < rp.valid_until)
    JOIN permissions p ON p.id = rp.permission_id AND p.enabled AND p.scope = r.scope
        AND p.code = 'roster.read'
    WHERE current_setting('caredesk.purpose', true) = 'discovery'
       OR (current_setting('caredesk.purpose', true) = 'roster'
           AND c.id::text = current_setting('caredesk.clinic_id', true)
           AND b.id::text = current_setting('caredesk.branch_id', true))
$$;

CREATE FUNCTION roster_scope_active() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT current_setting('caredesk.purpose', true) = 'roster'
       AND EXISTS (SELECT FROM directory_assignments())
$$;

CREATE FUNCTION selected_roster() RETURNS TABLE (membership_id uuid, grant_id uuid, role_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT DISTINCT m.id, g.id, r.id
    FROM (SELECT DISTINCT a.clinic_id, a.branch_id FROM directory_assignments() a
          WHERE current_setting('caredesk.purpose', true) = 'roster') region
    JOIN clinic_memberships m ON m.clinic_id = region.clinic_id AND m.status = 'active'
    JOIN users u ON u.id = m.user_id AND u.status = 'active'
    JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id)
        AND g.revoked_at IS NULL
    JOIN roles r ON r.id = g.role_id AND r.enabled AND r.scope = 'clinic'
    JOIN role_permissions rp ON rp.role_id = r.id
        AND rp.valid_from <= statement_timestamp()
        AND (rp.valid_until IS NULL OR statement_timestamp() < rp.valid_until)
    JOIN permissions p ON p.id = rp.permission_id AND p.enabled AND p.scope = r.scope
        AND p.code = 'roster.read'
    WHERE g.branch_id = region.branch_id OR (g.branch_id IS NULL AND r.code = 'clinic_owner')
$$;

CREATE FUNCTION directory_version() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE check_violation USING MESSAGE = 'Identity and creation time are immutable';
    END IF;
    IF NEW.version NOT IN (OLD.version, OLD.version + 1) THEN
        RAISE check_violation USING MESSAGE = 'Invalid directory row version';
    END IF;
    NEW.updated_at := clock_timestamp();
    NEW.version := OLD.version + 1;
    RETURN NEW;
END
$$;

CREATE FUNCTION protect_staff_link() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE check_violation USING MESSAGE = 'Staff links may only be revoked';
    END IF;
    IF (NEW.legacy_staff_id, NEW.user_id, NEW.reviewed_by)
        IS DISTINCT FROM (OLD.legacy_staff_id, OLD.user_id, OLD.reviewed_by)
        OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at)
    THEN
        RAISE check_violation USING MESSAGE = 'Staff link identity and terminal revocation are immutable';
    END IF;
    RETURN NEW;
END
$$;

CREATE FUNCTION check_role_scope() RETURNS trigger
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

CREATE FUNCTION protect_audit() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    RAISE check_violation USING MESSAGE = 'Directory evidence is append only';
END
$$;

CREATE TRIGGER write_staff_link BEFORE UPDATE OR DELETE ON staff_links
FOR EACH ROW EXECUTE FUNCTION protect_staff_link();
CREATE TRIGGER check_grant_scope BEFORE INSERT OR UPDATE ON user_roles
FOR EACH ROW EXECUTE FUNCTION check_role_scope();
CREATE TRIGGER check_permission_scope BEFORE INSERT OR UPDATE ON role_permissions
FOR EACH ROW EXECUTE FUNCTION check_role_scope();
CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON audit_logs
FOR EACH ROW EXECUTE FUNCTION protect_audit();
CREATE TRIGGER append_only_truncate BEFORE TRUNCATE ON audit_logs
FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

DO $$
DECLARE table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'users', 'staff_links', 'sessions', 'clinics', 'branches', 'clinic_memberships',
        'roles', 'permissions', 'role_permissions', 'user_roles'
    ] LOOP
        EXECUTE 'CREATE TRIGGER directory_version BEFORE UPDATE ON ' || quote_ident(table_name) ||
            ' FOR EACH ROW EXECUTE FUNCTION directory_version()';
    END LOOP;
END
$$;
