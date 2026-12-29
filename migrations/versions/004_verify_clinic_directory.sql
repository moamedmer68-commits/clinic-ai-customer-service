-- Feature 006: Clinic directory verification, doctor offerings, immutable EGP pricing,
-- X31 schedule import quarantine and X32 clinic isolation switch.

CREATE TABLE areas (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    code text UNIQUE NOT NULL CHECK (code ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    name_ar text NOT NULL CHECK (btrim(name_ar) <> ''),
    name_en text NOT NULL CHECK (btrim(name_en) <> ''),
    active boolean NOT NULL DEFAULT true
);

INSERT INTO areas (code, name_ar, name_en) VALUES
    ('cairo-nasr', 'مدينة نصر - القاهرة', 'Nasr City, Cairo'),
    ('cairo-maadi', 'المعادي - القاهرة', 'Maadi, Cairo'),
    ('giza-dokki', 'الدقي - الجيزة', 'Dokki, Giza'),
    ('alex-smouha', 'سموحة - الإسكندرية', 'Smouha, Alexandria');

ALTER TABLE clinics
    ADD COLUMN slug text,
    ADD COLUMN legal_name text,
    ADD COLUMN public_profile jsonb NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN booking_policy jsonb NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN policy_version integer NOT NULL DEFAULT 1,
    ADD COLUMN applicant_id uuid REFERENCES users (id);

ALTER TABLE clinics
    ADD CONSTRAINT ck_clinics_slug CHECK (slug IS NULL OR slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    ADD CONSTRAINT ck_clinics_legal_name CHECK (legal_name IS NULL OR btrim(legal_name) <> ''),
    ADD CONSTRAINT ck_clinics_policy_version CHECK (policy_version > 0);

CREATE UNIQUE INDEX uq_clinics_slug ON clinics (slug) WHERE slug IS NOT NULL;
CREATE INDEX ix_clinics_status ON clinics (status);

ALTER TABLE branches
    ADD COLUMN area_id uuid REFERENCES areas (id),
    ADD COLUMN code text,
    ADD COLUMN address jsonb NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN public_phone text,
    ADD COLUMN tz text NOT NULL DEFAULT 'Africa/Cairo',
    ADD COLUMN lat numeric(9, 6),
    ADD COLUMN lon numeric(9, 6),
    ADD COLUMN approved_revision integer;

ALTER TABLE branches
    ADD CONSTRAINT ck_branches_code CHECK (code IS NULL OR code ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    ADD CONSTRAINT ck_branches_coords CHECK (
        (lat IS NULL) = (lon IS NULL)
        AND (lat IS NULL OR (lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180))
    ),
    ADD CONSTRAINT ck_branches_approved_revision CHECK (approved_revision IS NULL OR approved_revision > 0);

CREATE UNIQUE INDEX uq_branches_clinic_code ON branches (clinic_id, code) WHERE code IS NOT NULL;
CREATE INDEX ix_branches_area_status ON branches (area_id, status);

CREATE TABLE files (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    owner_id uuid NOT NULL REFERENCES users (id),
    clinic_id uuid REFERENCES clinics (id),
    object_key text UNIQUE NOT NULL CHECK (btrim(object_key) <> ''),
    purpose text NOT NULL CHECK (purpose IN (
        'clinic_license', 'founder_id', 'doctor_license', 'qualification_proof', 'doctor_portrait'
    )),
    mime text NOT NULL CHECK (btrim(mime) <> ''),
    bytes bigint NOT NULL CHECK (bytes > 0),
    digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
    scan_state text NOT NULL DEFAULT 'quarantine' CHECK (
        scan_state IN ('quarantine', 'scanned', 'accepted', 'rejected')
    ),
    expires_at timestamptz,
    purged_at timestamptz
);

CREATE INDEX ix_files_owner_purpose ON files (owner_id, purpose);
CREATE INDEX ix_files_scan_expiry ON files (scan_state, expires_at);

CREATE TABLE doctors (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    user_id uuid UNIQUE NOT NULL REFERENCES users (id),
    name_ar text NOT NULL CHECK (btrim(name_ar) <> ''),
    name_en text NOT NULL CHECK (btrim(name_en) <> ''),
    aliases text[] NOT NULL DEFAULT ARRAY[]::text[],
    license_digest text NOT NULL CHECK (license_digest ~ '^[0-9a-f]{64}$'),
    issuer text NOT NULL CHECK (btrim(issuer) <> ''),
    photo_id uuid REFERENCES files (id),
    profile jsonb NOT NULL DEFAULT '{}'::jsonb,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'suspended', 'retired')),
    gender text CHECK (gender IS NULL OR gender IN ('female', 'male')),
    CONSTRAINT uq_doctors_issuer_license UNIQUE (issuer, license_digest)
);

CREATE INDEX ix_doctors_status_ar ON doctors (status, name_ar);
CREATE INDEX ix_doctors_status_en ON doctors (status, name_en);

CREATE TABLE doctor_branches (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    user_id uuid NOT NULL REFERENCES users (id),
    membership_id uuid NOT NULL,
    active_from date NOT NULL,
    active_until date,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'ended')),
    pricing_delegated boolean NOT NULL DEFAULT false,
    practice_photo_id uuid REFERENCES files (id),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, user_id, membership_id) REFERENCES clinic_memberships (clinic_id, user_id, id),
    CHECK (active_until IS NULL OR active_until > active_from),
    CONSTRAINT uq_doctor_branches_start UNIQUE (branch_id, doctor_id, active_from),
    CONSTRAINT ex_doctor_branches_period EXCLUDE USING gist (
        branch_id WITH =,
        doctor_id WITH =,
        daterange(active_from, active_until, '[)') WITH &&
    )
);

CREATE INDEX ix_doctor_branches_doctor ON doctor_branches (doctor_id, status);

CREATE TABLE verifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    branch_revision integer CHECK (branch_revision IS NULL OR branch_revision > 0),
    doctor_id uuid REFERENCES doctors (id),
    file_id uuid NOT NULL REFERENCES files (id),
    submitted_by uuid NOT NULL REFERENCES users (id),
    reviewer_id uuid REFERENCES users (id),
    status text NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'approved', 'declined', 'expired', 'renewal_required')
    ),
    reason_code text,
    submitted_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    decided_at timestamptz,
    expires_at timestamptz,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CONSTRAINT ck_verifications_target CHECK (
        (clinic_id IS NOT NULL AND branch_id IS NOT NULL AND branch_revision IS NOT NULL AND doctor_id IS NULL)
        OR (clinic_id IS NULL AND branch_id IS NULL AND branch_revision IS NULL AND doctor_id IS NOT NULL)
    ),
    CONSTRAINT ck_verifications_independent_reviewer CHECK (
        reviewer_id IS NULL OR reviewer_id <> submitted_by
    ),
    CONSTRAINT ck_verifications_decision_pair CHECK ((decided_at IS NULL) = (reviewer_id IS NULL))
);

CREATE INDEX ix_verifications_status_submitted ON verifications (status, submitted_at);
CREATE INDEX ix_verifications_doctor_expiry ON verifications (doctor_id, expires_at);
CREATE INDEX ix_verifications_clinic_branch ON verifications (clinic_id, branch_id, status);

CREATE TABLE doctor_qualifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    title text NOT NULL CHECK (btrim(title) <> ''),
    institution text NOT NULL CHECK (btrim(institution) <> ''),
    year integer NOT NULL CHECK (year >= 1950),
    file_id uuid REFERENCES files (id),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'withdrawn')),
    CONSTRAINT uq_doctor_qualifications UNIQUE (doctor_id, title, institution, year)
);

CREATE INDEX ix_doctor_qualifications_status ON doctor_qualifications (doctor_id, status);

CREATE TABLE specializations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    code text UNIQUE NOT NULL CHECK (code ~ '^[a-z0-9_]+$'),
    name_ar text NOT NULL CHECK (btrim(name_ar) <> ''),
    name_en text NOT NULL CHECK (btrim(name_en) <> ''),
    active boolean NOT NULL DEFAULT true
);

INSERT INTO specializations (code, name_ar, name_en) VALUES
    ('cardiology', 'أمراض القلب', 'Cardiology'),
    ('dermatology', 'الأمراض الجلدية', 'Dermatology'),
    ('pediatrics', 'طب الأطفال', 'Pediatrics'),
    ('orthopedics', 'جراحة العظام', 'Orthopedics'),
    ('internal_medicine', 'الباطنة العامة', 'Internal Medicine');

CREATE TABLE doctor_specializations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    specialization_id uuid NOT NULL REFERENCES specializations (id),
    is_primary boolean NOT NULL DEFAULT false,
    verified_at timestamptz,
    CONSTRAINT uq_doctor_specializations UNIQUE (doctor_id, specialization_id)
);

CREATE UNIQUE INDEX uq_doctor_specializations_primary ON doctor_specializations (doctor_id) WHERE is_primary;

CREATE TABLE consultation_types (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    code text UNIQUE NOT NULL CHECK (code ~ '^[a-z0-9_]+$'),
    labels jsonb NOT NULL CHECK (
        jsonb_typeof(labels) = 'object' AND labels ?& ARRAY['ar', 'en']
        AND jsonb_typeof(labels->'ar') = 'string' AND jsonb_typeof(labels->'en') = 'string'
        AND btrim(labels->>'ar') <> '' AND btrim(labels->>'en') <> ''
    ),
    channel text NOT NULL CHECK (channel IN ('in_person', 'remote')),
    active boolean NOT NULL DEFAULT true,
    default_minutes integer CHECK (default_minutes IS NULL OR default_minutes BETWEEN 1 AND 1440)
);

INSERT INTO consultation_types (code, labels, channel, active, default_minutes) VALUES
    ('new_visit', '{"ar":"كشف جديد","en":"New consultation"}'::jsonb, 'in_person', true, 30),
    ('follow_up', '{"ar":"استشارة متابعة","en":"Follow-up visit"}'::jsonb, 'in_person', true, 15),
    ('telehealth', '{"ar":"استشارة عن بُعد","en":"Remote consultation"}'::jsonb, 'remote', false, 20);

CREATE TABLE services (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    doctor_branch_id uuid NOT NULL REFERENCES doctor_branches (id),
    consultation_type_id uuid NOT NULL REFERENCES consultation_types (id),
    labels jsonb NOT NULL CHECK (
        jsonb_typeof(labels) = 'object' AND labels ?& ARRAY['ar', 'en']
        AND jsonb_typeof(labels->'ar') = 'string' AND jsonb_typeof(labels->'en') = 'string'
        AND btrim(labels->>'ar') <> '' AND btrim(labels->>'en') <> ''
    ),
    minutes integer NOT NULL CHECK (minutes BETWEEN 1 AND 1440),
    buffer_before integer NOT NULL DEFAULT 0 CHECK (buffer_before >= 0),
    buffer_after integer NOT NULL DEFAULT 0 CHECK (buffer_after >= 0),
    window_start time,
    window_end time,
    active boolean NOT NULL DEFAULT true,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CHECK ((window_start IS NULL) = (window_end IS NULL) AND (window_start IS NULL OR window_end > window_start))
);

CREATE UNIQUE INDEX uq_services_active_type ON services (doctor_branch_id, consultation_type_id) WHERE active;
CREATE INDEX ix_services_branch_active ON services (branch_id, active);

CREATE TABLE pricing (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    service_id uuid NOT NULL REFERENCES services (id),
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    currency char(3) NOT NULL DEFAULT 'EGP' CHECK (currency = 'EGP'),
    valid_from timestamptz NOT NULL,
    valid_until timestamptz,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CONSTRAINT uq_pricing_start UNIQUE (service_id, valid_from),
    CONSTRAINT ex_pricing_period EXCLUDE USING gist (
        service_id WITH =,
        tstzrange(valid_from, valid_until, '[)') WITH &&
    )
);

CREATE FUNCTION protect_historical_pricing() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE check_violation USING MESSAGE = 'Historical pricing cannot be deleted';
    END IF;
    IF (NEW.service_id, NEW.amount_minor, NEW.currency, NEW.valid_from)
        IS DISTINCT FROM (OLD.service_id, OLD.amount_minor, OLD.currency, OLD.valid_from) THEN
        RAISE check_violation USING MESSAGE = 'Monetary values and start timestamps are immutable';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER protect_pricing_immutability BEFORE UPDATE OR DELETE ON pricing
FOR EACH ROW EXECUTE FUNCTION protect_historical_pricing();

CREATE TABLE feature_flags (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    key text NOT NULL CHECK (key ~ '^[a-z0-9._-]+$'),
    enabled boolean NOT NULL,
    audience jsonb NOT NULL DEFAULT '{}'::jsonb,
    expires_at timestamptz,
    changed_by uuid NOT NULL REFERENCES users (id)
);

CREATE UNIQUE INDEX uq_feature_flags_scope ON feature_flags (clinic_id, key) NULLS NOT DISTINCT;
CREATE INDEX ix_feature_flags_expiry ON feature_flags (expires_at);

CREATE TABLE directory_continuity_obligations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    patient_ref text NOT NULL CHECK (btrim(patient_ref) <> ''),
    scheduled_at timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'follow_up_required', 'resolved')),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE INDEX ix_continuity_clinic_status ON directory_continuity_obligations (clinic_id, status, scheduled_at);

CREATE TABLE directory_schedule_import_quarantine (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    actor_id uuid NOT NULL REFERENCES users (id),
    row_index integer NOT NULL CHECK (row_index >= 0),
    reason_code text NOT NULL CHECK (btrim(reason_code) <> ''),
    summary jsonb NOT NULL DEFAULT '{}'::jsonb,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE TABLE directory_command_receipts (
    actor_id uuid NOT NULL REFERENCES users (id),
    scope_id uuid NOT NULL,
    operation text NOT NULL,
    key_digest text NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    payload_digest text NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
    outcome jsonb NOT NULL,
    PRIMARY KEY (actor_id, scope_id, operation, key_digest)
);

DO $$
DECLARE tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'areas', 'files', 'doctors', 'doctor_branches', 'verifications',
        'doctor_qualifications', 'specializations', 'doctor_specializations',
        'consultation_types', 'services', 'pricing', 'feature_flags'
    ] LOOP
        EXECUTE 'CREATE TRIGGER directory_version BEFORE UPDATE ON ' || quote_ident(tbl) ||
            ' FOR EACH ROW EXECUTE FUNCTION directory_version()';
    END LOOP;
END
$$;

ALTER TABLE permissions DROP CONSTRAINT ck_permissions_scoped_operation;
ALTER TABLE permissions ADD CONSTRAINT ck_permissions_scoped_operation CHECK (
    (scope = 'clinic' AND code IN ('roster.read', 'team.manage', 'team.elevated', 'directory.manage'))
    OR (scope = 'platform' AND code IN ('platform.accounts.read', 'directory.verify', 'directory.suspend'))
);

INSERT INTO permissions (code, scope) VALUES
    ('directory.manage', 'clinic'),
    ('directory.verify', 'platform'),
    ('directory.suspend', 'platform');

CREATE OR REPLACE FUNCTION workplace_seed_role_permissions() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    INSERT INTO role_permissions (role_id, permission_id, valid_from)
    SELECT NEW.id, p.id, statement_timestamp()
    FROM permissions p
    WHERE (NEW.code IN ('clinic_owner', 'clinic_manager') AND p.code IN ('team.manage', 'directory.manage'))
       OR (NEW.code = 'clinic_owner' AND p.code = 'team.elevated')
       OR (NEW.code = 'platform_super_admin' AND p.code IN ('platform.accounts.read', 'directory.verify', 'directory.suspend'));
    RETURN NEW;
END
$$;

INSERT INTO role_permissions (role_id, permission_id, valid_from)
SELECT r.id, p.id, statement_timestamp()
FROM roles r CROSS JOIN permissions p
WHERE (
    (r.code IN ('clinic_owner', 'clinic_manager') AND p.code = 'directory.manage')
    OR (r.code = 'platform_super_admin' AND p.code IN ('directory.verify', 'directory.suspend'))
)
AND NOT EXISTS (
    SELECT FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id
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
        'directory_continuity_read', 'directory_preview_read'
    )
);

-- =============================================================================
-- Authority helpers and publication predicate
-- =============================================================================

CREATE FUNCTION directory_has_platform_permission(p_actor uuid, p_permission text) RETURNS boolean
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM users u
        JOIN user_roles g ON g.user_id = u.id AND g.clinic_id IS NULL AND g.revoked_at IS NULL
        JOIN roles r ON r.id = g.role_id AND r.scope = 'platform' AND r.enabled
        JOIN role_permissions rp ON rp.role_id = r.id AND rp.valid_from <= clock_timestamp()
            AND (rp.valid_until IS NULL OR rp.valid_until > clock_timestamp())
        JOIN permissions p ON p.id = rp.permission_id AND p.code = p_permission
            AND p.scope = 'platform' AND p.enabled
        WHERE u.id = p_actor AND u.status = 'active' AND u.audience = 'platform'
    )
$$;

CREATE FUNCTION directory_is_practice_affiliated(p_actor uuid, p_clinic uuid) RETURNS boolean
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM clinics c WHERE c.id = p_clinic AND c.applicant_id = p_actor
    ) OR EXISTS (
        SELECT FROM clinic_memberships m WHERE m.clinic_id = p_clinic AND m.user_id = p_actor
    ) OR EXISTS (
        SELECT FROM user_roles g WHERE g.clinic_id = p_clinic AND g.user_id = p_actor
    )
$$;

CREATE FUNCTION directory_assert_valid_tz(p_tz text) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF p_tz IS NULL OR NOT EXISTS (SELECT FROM pg_timezone_names WHERE name = p_tz) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
END
$$;

CREATE FUNCTION directory_receipt_get(
    p_actor uuid, p_scope uuid, p_operation text, p_input jsonb
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_rec directory_command_receipts%ROWTYPE;
BEGIN
    IF coalesce(length(p_input->>'idempotency_key'), 0) NOT BETWEEN 1 AND 128 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_rec FROM directory_command_receipts
    WHERE actor_id = p_actor AND scope_id = p_scope AND operation = p_operation
        AND key_digest = workplace_digest(p_input->>'idempotency_key');
    IF FOUND THEN
        IF v_rec.payload_digest <> workplace_digest((p_input - ARRAY['locale', 'idempotency_key'])::text) THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        RETURN v_rec.outcome;
    END IF;
    RETURN NULL;
END
$$;

CREATE FUNCTION directory_receipt_save(
    p_actor uuid, p_scope uuid, p_operation text, p_input jsonb, p_outcome jsonb
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO directory_command_receipts (actor_id, scope_id, operation, key_digest, payload_digest, outcome)
    VALUES (
        p_actor, p_scope, p_operation,
        workplace_digest(p_input->>'idempotency_key'),
        workplace_digest((p_input - ARRAY['locale', 'idempotency_key'])::text),
        p_outcome
    )
$$;

CREATE FUNCTION directory_is_clinic_published(p_clinic uuid, p_at timestamptz) RETURNS boolean
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM clinics c WHERE c.id = p_clinic AND c.status = 'active'
    )
    AND NOT EXISTS (
        SELECT FROM feature_flags f
        WHERE f.key = 'clinic.published'
          AND f.enabled = false
          AND (f.clinic_id IS NULL OR f.clinic_id = p_clinic)
          AND (f.expires_at IS NULL OR f.expires_at > p_at)
    )
$$;

CREATE FUNCTION directory_public_preview(
    p_clinic uuid, p_locale text DEFAULT 'en-EG', p_at timestamptz DEFAULT clock_timestamp()
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_clinic clinics%ROWTYPE;
    v_branches jsonb;
BEGIN
    IF NOT directory_is_clinic_published(p_clinic, p_at) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic AND status = 'active';
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    SELECT jsonb_agg(branch_obj ORDER BY branch_code, branch_id) INTO v_branches FROM (
        SELECT
            b.id AS branch_id,
            coalesce(b.code, b.id::text) AS branch_code,
            jsonb_build_object(
                'id', b.id,
                'code', b.code,
                'name', CASE WHEN p_locale = 'ar-EG' THEN b.name_ar ELSE b.name_en END,
                'labels', jsonb_build_object('ar', b.name_ar, 'en', b.name_en),
                'area', CASE WHEN a.id IS NOT NULL THEN jsonb_build_object(
                    'code', a.code, 'ar', a.name_ar, 'en', a.name_en
                ) END,
                'address', b.address,
                'public_phone', b.public_phone,
                'tz', b.tz,
                'lat', b.lat,
                'lon', b.lon,
                'approved_revision', b.approved_revision,
                'doctors', coalesce((
                    SELECT jsonb_agg(doc_obj ORDER BY doc_name_en, doc_id) FROM (
                        SELECT
                            d.id AS doc_id,
                            d.name_en AS doc_name_en,
                            jsonb_build_object(
                                'doctor_id', d.id,
                                'assignment_id', db.id,
                                'name', CASE WHEN p_locale = 'ar-EG' THEN d.name_ar ELSE d.name_en END,
                                'labels', jsonb_build_object('ar', d.name_ar, 'en', d.name_en),
                                'gender', d.gender,
                                'photo_key', coalesce(pf.object_key, gf.object_key),
                                'specializations', coalesce((
                                    SELECT jsonb_agg(jsonb_build_object(
                                        'code', sp.code, 'ar', sp.name_ar, 'en', sp.name_en, 'is_primary', ds.is_primary
                                    ) ORDER BY ds.is_primary DESC, sp.code)
                                    FROM doctor_specializations ds
                                    JOIN specializations sp ON sp.id = ds.specialization_id AND sp.active
                                    WHERE ds.doctor_id = d.id AND ds.verified_at IS NOT NULL
                                ), '[]'::jsonb),
                                'qualifications', coalesce((
                                    SELECT jsonb_agg(jsonb_build_object(
                                        'title', q.title, 'institution', q.institution, 'year', q.year
                                    ) ORDER BY q.year DESC, q.title)
                                    FROM doctor_qualifications q
                                    WHERE q.doctor_id = d.id AND q.status = 'verified'
                                ), '[]'::jsonb),
                                'services', svc.items
                            ) AS doc_obj
                        FROM doctor_branches db
                        JOIN clinic_memberships cm ON (cm.clinic_id, cm.user_id, cm.id) = (db.clinic_id, db.user_id, db.membership_id)
                            AND cm.status = 'active'
                        JOIN doctors d ON d.id = db.doctor_id AND d.status = 'verified'
                        LEFT JOIN files pf ON pf.id = db.practice_photo_id AND pf.scan_state = 'accepted'
                            AND pf.purpose = 'doctor_portrait' AND pf.purged_at IS NULL
                        LEFT JOIN files gf ON gf.id = d.photo_id AND gf.scan_state = 'accepted'
                            AND gf.purpose = 'doctor_portrait' AND gf.purged_at IS NULL
                        CROSS JOIN LATERAL (
                            SELECT jsonb_agg(jsonb_build_object(
                                'service_id', s.id,
                                'consultation_type', ct.code,
                                'channel', ct.channel,
                                'labels', s.labels,
                                'minutes', s.minutes,
                                'buffer_before', s.buffer_before,
                                'buffer_after', s.buffer_after,
                                'price', jsonb_build_object(
                                    'id', pr.id,
                                    'amount_minor', pr.amount_minor,
                                    'currency', trim(pr.currency),
                                    'valid_from', pr.valid_from,
                                    'valid_until', pr.valid_until
                                )
                            ) ORDER BY ct.code, s.id) AS items
                            FROM services s
                            JOIN consultation_types ct ON ct.id = s.consultation_type_id AND ct.active AND ct.channel = 'in_person'
                            JOIN pricing pr ON pr.service_id = s.id
                                AND pr.valid_from <= p_at
                                AND (pr.valid_until IS NULL OR pr.valid_until > p_at)
                            WHERE s.doctor_branch_id = db.id AND s.clinic_id = b.clinic_id
                                AND s.branch_id = b.id AND s.active
                        ) svc
                        WHERE db.clinic_id = b.clinic_id AND db.branch_id = b.id AND db.status = 'active'
                          AND db.active_from <= (p_at AT TIME ZONE b.tz)::date
                          AND (db.active_until IS NULL OR db.active_until > (p_at AT TIME ZONE b.tz)::date)
                          AND EXISTS (
                              SELECT FROM verifications dv
                              JOIN files df ON df.id = dv.file_id AND df.scan_state = 'accepted' AND df.purged_at IS NULL
                              WHERE dv.doctor_id = d.id AND dv.status = 'approved'
                                AND (dv.expires_at IS NULL OR dv.expires_at > p_at)
                          )
                          AND svc.items IS NOT NULL
                    ) docs
                ), '[]'::jsonb)
            ) AS branch_obj
        FROM branches b
        LEFT JOIN areas a ON a.id = b.area_id AND a.active
        WHERE b.clinic_id = p_clinic AND b.status = 'active'
          AND b.approved_revision IS NOT NULL AND b.approved_revision = b.version
          AND EXISTS (
              SELECT FROM verifications cv
              JOIN files cf ON cf.id = cv.file_id AND cf.scan_state = 'accepted' AND cf.purged_at IS NULL
              WHERE cv.clinic_id = p_clinic AND cv.branch_id = b.id
                AND cv.branch_revision = b.version
                AND cv.status = 'approved'
                AND (cv.expires_at IS NULL OR cv.expires_at > p_at)
          )
    ) approved_branches;

    IF v_branches IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    RETURN jsonb_build_object(
        'clinic_id', v_clinic.id,
        'slug', v_clinic.slug,
        'name', CASE WHEN p_locale = 'ar-EG' THEN v_clinic.name_ar ELSE v_clinic.name_en END,
        'labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
        'public_profile', v_clinic.public_profile,
        'policy_version', v_clinic.policy_version,
        'booking_allowed', true,
        'branches', v_branches
    );
END
$$;

-- =============================================================================
-- Transactional command handlers
-- =============================================================================

CREATE FUNCTION directory_apply(p_actor uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_clinic_id uuid := (p_input->>'clinic_id')::uuid;
    v_branch jsonb := p_input->'branch';
    v_area_id uuid;
    v_branch_id uuid;
    v_branch_rev integer;
    v_replayed jsonb;
    v_out jsonb;
BEGIN
    v_replayed := directory_receipt_get(p_actor, coalesce(v_clinic_id, p_actor), 'apply', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    PERFORM directory_assert_valid_tz(coalesce(v_branch->>'tz', 'Africa/Cairo'));
    SELECT id INTO v_area_id FROM areas WHERE code = v_branch->>'area_code' AND active;
    IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;

    IF v_clinic_id IS NULL THEN
        INSERT INTO clinics (slug, legal_name, name_ar, name_en, public_profile, booking_policy, status, applicant_id)
        VALUES (
            p_input->>'slug',
            p_input->>'legal_name',
            p_input->>'name_ar',
            p_input->>'name_en',
            coalesce(p_input->'public_profile', '{}'::jsonb),
            coalesce(p_input->'booking_policy', '{}'::jsonb),
            'draft',
            p_actor
        ) RETURNING id INTO v_clinic_id;

        INSERT INTO branches (
            clinic_id, area_id, code, name_ar, name_en, address, public_phone, tz, lat, lon, status
        ) VALUES (
            v_clinic_id, v_area_id, v_branch->>'code', v_branch->>'name_ar', v_branch->>'name_en',
            coalesce(v_branch->'address', '{}'::jsonb), v_branch->>'public_phone',
            coalesce(v_branch->>'tz', 'Africa/Cairo'),
            (v_branch->>'lat')::numeric, (v_branch->>'lon')::numeric, 'active'
        ) RETURNING id, version INTO v_branch_id, v_branch_rev;
    ELSE
        PERFORM FROM clinics WHERE id = v_clinic_id AND applicant_id = p_actor AND status IN ('draft', 'review') FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        UPDATE clinics SET
            legal_name = p_input->>'legal_name',
            name_ar = p_input->>'name_ar',
            name_en = p_input->>'name_en',
            public_profile = coalesce(p_input->'public_profile', public_profile),
            booking_policy = coalesce(p_input->'booking_policy', booking_policy),
            status = 'draft'
        WHERE id = v_clinic_id;

        SELECT id INTO v_branch_id FROM branches WHERE clinic_id = v_clinic_id AND code = v_branch->>'code' FOR UPDATE;
        IF FOUND THEN
            UPDATE branches SET
                area_id = v_area_id,
                name_ar = v_branch->>'name_ar',
                name_en = v_branch->>'name_en',
                address = coalesce(v_branch->'address', '{}'::jsonb),
                public_phone = v_branch->>'public_phone',
                tz = coalesce(v_branch->>'tz', 'Africa/Cairo'),
                lat = (v_branch->>'lat')::numeric,
                lon = (v_branch->>'lon')::numeric,
                approved_revision = NULL
            WHERE id = v_branch_id RETURNING version INTO v_branch_rev;
        ELSE
            INSERT INTO branches (
                clinic_id, area_id, code, name_ar, name_en, address, public_phone, tz, lat, lon, status
            ) VALUES (
                v_clinic_id, v_area_id, v_branch->>'code', v_branch->>'name_ar', v_branch->>'name_en',
                coalesce(v_branch->'address', '{}'::jsonb), v_branch->>'public_phone',
                coalesce(v_branch->>'tz', 'Africa/Cairo'),
                (v_branch->>'lat')::numeric, (v_branch->>'lon')::numeric, 'active'
            ) RETURNING id, version INTO v_branch_id, v_branch_rev;
        END IF;
    END IF;

    v_out := jsonb_build_object(
        'id', v_clinic_id,
        'clinic_id', v_clinic_id,
        'slug', p_input->>'slug',
        'status', 'draft',
        'branch_id', v_branch_id,
        'branch_revision', v_branch_rev
    );
    PERFORM directory_receipt_save(p_actor, coalesce((p_input->>'clinic_id')::uuid, p_actor), 'apply', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_doctor_profile(p_actor uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_doctor_id uuid;
    v_photo_id uuid := (p_input->>'photo_id')::uuid;
    v_license_digest text := workplace_digest(lower(btrim(p_input->>'license_number')));
    v_replayed jsonb;
    v_spec jsonb;
    v_spec_id uuid;
    v_qual jsonb;
    v_qfile uuid;
    v_year integer;
    v_out jsonb;
BEGIN
    v_replayed := directory_receipt_get(p_actor, p_actor, 'doctor_profile', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    IF v_photo_id IS NOT NULL THEN
        PERFORM FROM files WHERE id = v_photo_id AND owner_id = p_actor
            AND purpose = 'doctor_portrait' AND scan_state = 'accepted' AND purged_at IS NULL;
        IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;
    END IF;

    SELECT id INTO v_doctor_id FROM doctors WHERE user_id = p_actor FOR UPDATE;
    IF NOT FOUND THEN
        INSERT INTO doctors (
            user_id, name_ar, name_en, aliases, license_digest, issuer, photo_id, profile, status, gender
        ) VALUES (
            p_actor, p_input->>'name_ar', p_input->>'name_en',
            coalesce(ARRAY(SELECT jsonb_array_elements_text(p_input->'aliases')), ARRAY[]::text[]),
            v_license_digest, p_input->>'issuer', v_photo_id,
            coalesce(p_input->'profile', '{}'::jsonb), 'pending', p_input->>'gender'
        ) RETURNING id INTO v_doctor_id;
    ELSE
        UPDATE doctors SET
            name_ar = p_input->>'name_ar',
            name_en = p_input->>'name_en',
            aliases = coalesce(ARRAY(SELECT jsonb_array_elements_text(p_input->'aliases')), aliases),
            photo_id = coalesce(v_photo_id, photo_id),
            profile = coalesce(p_input->'profile', profile),
            gender = coalesce(p_input->>'gender', gender)
        WHERE id = v_doctor_id;
    END IF;

    IF p_input ? 'specializations' THEN
        DELETE FROM doctor_specializations WHERE doctor_id = v_doctor_id AND verified_at IS NULL;
        FOR v_spec IN SELECT * FROM jsonb_array_elements(p_input->'specializations') LOOP
            SELECT id INTO v_spec_id FROM specializations WHERE code = v_spec->>'code' AND active;
            IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;
            INSERT INTO doctor_specializations (doctor_id, specialization_id, is_primary)
            VALUES (v_doctor_id, v_spec_id, coalesce((v_spec->>'is_primary')::boolean, false))
            ON CONFLICT (doctor_id, specialization_id)
            DO UPDATE SET is_primary = EXCLUDED.is_primary;
        END LOOP;
    END IF;

    IF p_input ? 'qualifications' THEN
        FOR v_qual IN SELECT * FROM jsonb_array_elements(p_input->'qualifications') LOOP
            v_year := (v_qual->>'year')::integer;
            IF v_year > extract(year FROM clock_timestamp())::integer THEN
                RAISE EXCEPTION 'validation_error';
            END IF;
            v_qfile := (v_qual->>'file_id')::uuid;
            IF v_qfile IS NOT NULL THEN
                PERFORM FROM files WHERE id = v_qfile AND owner_id = p_actor
                    AND purpose = 'qualification_proof' AND scan_state = 'accepted' AND purged_at IS NULL;
                IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;
            END IF;
            INSERT INTO doctor_qualifications (doctor_id, title, institution, year, file_id, status)
            VALUES (v_doctor_id, v_qual->>'title', v_qual->>'institution', v_year, v_qfile, 'pending')
            ON CONFLICT (doctor_id, title, institution, year)
            DO UPDATE SET file_id = coalesce(EXCLUDED.file_id, doctor_qualifications.file_id);
        END LOOP;
    END IF;

    v_out := jsonb_build_object(
        'id', v_doctor_id,
        'doctor_id', v_doctor_id,
        'name_ar', p_input->>'name_ar',
        'name_en', p_input->>'name_en',
        'status', (SELECT status FROM doctors WHERE id = v_doctor_id)
    );
    PERFORM directory_receipt_save(p_actor, p_actor, 'doctor_profile', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_file_register(p_actor uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_clinic_id uuid := (p_input->>'clinic_id')::uuid;
    v_replayed jsonb;
    v_id uuid;
    v_out jsonb;
BEGIN
    v_replayed := directory_receipt_get(p_actor, coalesce(v_clinic_id, p_actor), 'file_register', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    IF v_clinic_id IS NOT NULL THEN
        IF NOT (
            EXISTS (SELECT FROM clinics WHERE id = v_clinic_id AND applicant_id = p_actor)
            OR workplace_has_permission(p_actor, v_clinic_id, NULL, 'directory.manage')
            OR EXISTS (
                SELECT FROM clinic_memberships m WHERE m.clinic_id = v_clinic_id AND m.user_id = p_actor AND m.status = 'active'
            )
        ) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
    END IF;

    INSERT INTO files (owner_id, clinic_id, object_key, purpose, mime, bytes, digest, scan_state, expires_at)
    VALUES (
        p_actor, v_clinic_id, p_input->>'object_key', p_input->>'purpose',
        p_input->>'mime', (p_input->>'bytes')::bigint, p_input->>'digest',
        'quarantine', (p_input->>'expires_at')::timestamptz
    ) RETURNING id INTO v_id;

    v_out := jsonb_build_object(
        'id', v_id, 'object_key', p_input->>'object_key', 'purpose', p_input->>'purpose', 'scan_state', 'quarantine'
    );
    PERFORM directory_receipt_save(p_actor, coalesce(v_clinic_id, p_actor), 'file_register', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_file_scan(p_actor uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_file files%ROWTYPE;
    v_next text := p_input->>'scan_state';
BEGIN
    SELECT * INTO v_file FROM files WHERE id = (p_input->>'file_id')::uuid FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_file.owner_id <> p_actor AND NOT directory_has_platform_permission(p_actor, 'directory.verify') THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_file.purged_at IS NOT NULL THEN RAISE EXCEPTION 'conflict'; END IF;
    IF (v_file.scan_state = 'quarantine' AND v_next <> 'scanned')
       OR (v_file.scan_state = 'scanned' AND v_next NOT IN ('accepted', 'rejected'))
       OR v_file.scan_state IN ('accepted', 'rejected') THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    UPDATE files SET scan_state = v_next WHERE id = v_file.id;
    RETURN jsonb_build_object('id', v_file.id, 'purpose', v_file.purpose, 'scan_state', v_next);
END
$$;

CREATE FUNCTION directory_verify_submit(p_actor uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_clinic_id uuid := (p_input->>'clinic_id')::uuid;
    v_branch_id uuid := (p_input->>'branch_id')::uuid;
    v_doctor_id uuid := (p_input->>'doctor_id')::uuid;
    v_file_id uuid := (p_input->>'file_id')::uuid;
    v_file files%ROWTYPE;
    v_branch_rev integer;
    v_replayed jsonb;
    v_id uuid;
    v_out jsonb;
BEGIN
    IF (v_clinic_id IS NULL) = (v_doctor_id IS NULL) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    v_replayed := directory_receipt_get(p_actor, coalesce(v_clinic_id, v_doctor_id), 'verify_submit', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    SELECT * INTO v_file FROM files WHERE id = v_file_id FOR UPDATE;
    IF NOT FOUND OR v_file.owner_id <> p_actor THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_file.scan_state <> 'accepted' OR v_file.purged_at IS NOT NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF v_clinic_id IS NOT NULL THEN
        IF v_branch_id IS NULL OR v_file.purpose NOT IN ('clinic_license', 'founder_id') THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        PERFORM FROM clinics WHERE id = v_clinic_id FOR UPDATE;
        IF NOT (
            EXISTS (SELECT FROM clinics WHERE id = v_clinic_id AND applicant_id = p_actor)
            OR workplace_has_permission(p_actor, v_clinic_id, v_branch_id, 'directory.manage')
        ) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        SELECT version INTO v_branch_rev FROM branches WHERE clinic_id = v_clinic_id AND id = v_branch_id FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        UPDATE clinics SET status = CASE WHEN status = 'draft' THEN 'review' ELSE status END WHERE id = v_clinic_id;
    ELSE
        IF v_file.purpose <> 'doctor_license' THEN RAISE EXCEPTION 'validation_error'; END IF;
        PERFORM FROM doctors WHERE id = v_doctor_id AND user_id = p_actor FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    END IF;

    INSERT INTO verifications (
        clinic_id, branch_id, branch_revision, doctor_id, file_id, submitted_by, status, expires_at
    ) VALUES (
        v_clinic_id, v_branch_id, v_branch_rev, v_doctor_id, v_file_id, p_actor, 'pending',
        coalesce((p_input->>'expires_at')::timestamptz, clock_timestamp() + interval '365 days')
    ) RETURNING id INTO v_id;

    v_out := jsonb_build_object(
        'id', v_id, 'clinic_id', v_clinic_id, 'branch_id', v_branch_id,
        'branch_revision', v_branch_rev, 'doctor_id', v_doctor_id,
        'status', 'pending', 'revision', 1
    );
    PERFORM directory_receipt_save(p_actor, coalesce(v_clinic_id, v_doctor_id), 'verify_submit', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_verify_decide(p_actor uuid, p_mfa timestamptz, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_ver verifications%ROWTYPE;
    v_decision text := p_input->>'decision';
    v_reason text := p_input->>'reason_code';
    v_expires timestamptz := (p_input->>'expires_at')::timestamptz;
    v_replayed jsonb;
    v_owner_role uuid;
    v_applicant uuid;
    v_applicant_name text;
    v_member_id uuid;
    v_branch_rev integer;
    v_out jsonb;
BEGIN
    IF NOT directory_has_platform_permission(p_actor, 'directory.verify') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(p_mfa);
    IF v_decision NOT IN ('approved', 'declined', 'renewal_required') OR nullif(btrim(v_reason), '') IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_ver FROM verifications WHERE id = (p_input->>'verification_id')::uuid FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    v_replayed := directory_receipt_get(p_actor, v_ver.id, 'verify_decide', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    IF v_ver.version IS DISTINCT FROM (p_input->>'revision')::integer THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_ver.status <> 'pending' THEN RAISE EXCEPTION 'conflict'; END IF;

    -- Independent outside reviewer rule: never applicant, submitter, subject or practice member.
    IF p_actor = v_ver.submitted_by THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF v_ver.clinic_id IS NOT NULL AND directory_is_practice_affiliated(p_actor, v_ver.clinic_id) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_ver.doctor_id IS NOT NULL AND EXISTS (
        SELECT FROM doctors WHERE id = v_ver.doctor_id AND user_id = p_actor
    ) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- File must still be accepted & unpurged.
    PERFORM FROM files WHERE id = v_ver.file_id AND scan_state = 'accepted' AND purged_at IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION 'conflict'; END IF;

    IF v_decision = 'approved' THEN
        IF v_ver.clinic_id IS NOT NULL THEN
            PERFORM FROM clinics WHERE id = v_ver.clinic_id FOR UPDATE;
            SELECT version INTO v_branch_rev FROM branches
            WHERE clinic_id = v_ver.clinic_id AND id = v_ver.branch_id FOR UPDATE;
            IF v_branch_rev IS DISTINCT FROM v_ver.branch_revision THEN
                RAISE EXCEPTION 'conflict';
            END IF;

            -- Approve ONLY the reviewed branch revision (directory_version bumps version by +1).
            UPDATE branches SET approved_revision = version + 1, status = 'active'
            WHERE clinic_id = v_ver.clinic_id AND id = v_ver.branch_id
            RETURNING version INTO v_branch_rev;

            UPDATE verifications SET
                branch_revision = v_branch_rev,
                reviewer_id = p_actor,
                status = 'approved',
                reason_code = v_reason,
                decided_at = clock_timestamp(),
                expires_at = coalesce(v_expires, expires_at)
            WHERE id = v_ver.id;

            UPDATE clinics SET status = 'active' WHERE id = v_ver.clinic_id AND status IN ('draft', 'review');

            -- Create ONLY the reviewed founder clinic_owner link if clinic has an applicant without ownership yet.
            SELECT applicant_id INTO v_applicant FROM clinics WHERE id = v_ver.clinic_id;
            IF v_applicant IS NOT NULL THEN
                SELECT id INTO v_owner_role FROM roles WHERE code = 'clinic_owner' AND scope = 'clinic' AND enabled;
                SELECT coalesce(nullif(btrim(display_name), ''), 'Clinic Founder') INTO v_applicant_name
                FROM users WHERE id = v_applicant;
                UPDATE users SET audience = 'staff' WHERE id = v_applicant AND audience = 'patient';
                SELECT id INTO v_member_id FROM clinic_memberships
                WHERE clinic_id = v_ver.clinic_id AND user_id = v_applicant AND status <> 'revoked' FOR UPDATE;
                IF NOT FOUND THEN
                    INSERT INTO clinic_memberships (clinic_id, user_id, status, display_name, joined_at)
                    VALUES (v_ver.clinic_id, v_applicant, 'active', v_applicant_name, clock_timestamp())
                    RETURNING id INTO v_member_id;
                ELSIF (SELECT status FROM clinic_memberships WHERE id = v_member_id) <> 'active' THEN
                    UPDATE clinic_memberships SET status = 'active', joined_at = coalesce(joined_at, clock_timestamp()),
                        auth_version = auth_version + 1 WHERE id = v_member_id;
                END IF;
                IF v_owner_role IS NOT NULL AND NOT EXISTS (
                    SELECT FROM user_roles WHERE clinic_id = v_ver.clinic_id AND user_id = v_applicant
                        AND role_id = v_owner_role AND branch_id IS NULL AND revoked_at IS NULL
                ) THEN
                    INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
                    VALUES (v_applicant, v_owner_role, v_ver.clinic_id, v_member_id, NULL, p_actor);
                END IF;
            END IF;
        ELSE
            PERFORM FROM doctors WHERE id = v_ver.doctor_id FOR UPDATE;
            UPDATE verifications SET
                reviewer_id = p_actor,
                status = 'approved',
                reason_code = v_reason,
                decided_at = clock_timestamp(),
                expires_at = coalesce(v_expires, expires_at)
            WHERE id = v_ver.id;
            UPDATE doctors SET status = 'verified' WHERE id = v_ver.doctor_id;
            UPDATE doctor_specializations SET verified_at = clock_timestamp()
            WHERE doctor_id = v_ver.doctor_id AND verified_at IS NULL;
            UPDATE doctor_qualifications SET status = 'verified'
            WHERE doctor_id = v_ver.doctor_id AND status = 'pending';
        END IF;
    ELSE
        UPDATE verifications SET
            reviewer_id = p_actor,
            status = v_decision,
            reason_code = v_reason,
            decided_at = clock_timestamp()
        WHERE id = v_ver.id;
        IF v_ver.clinic_id IS NOT NULL THEN
            UPDATE clinics SET status = 'draft' WHERE id = v_ver.clinic_id AND status = 'review';
        END IF;
    END IF;

    v_out := jsonb_build_object(
        'id', v_ver.id,
        'clinic_id', v_ver.clinic_id,
        'branch_id', v_ver.branch_id,
        'branch_revision', coalesce(v_branch_rev, v_ver.branch_revision),
        'doctor_id', v_ver.doctor_id,
        'status', v_decision,
        'reviewer_id', p_actor,
        'reason_code', v_reason,
        'revision', (SELECT version FROM verifications WHERE id = v_ver.id)
    );
    PERFORM directory_receipt_save(p_actor, v_ver.id, 'verify_decide', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_clinic_control(p_actor uuid, p_mfa timestamptz, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_clinic_id uuid := (p_input->>'clinic_id')::uuid;
    v_action text := p_input->>'action';
    v_reason text := p_input->>'reason_code';
    v_replayed jsonb;
    v_clinic clinics%ROWTYPE;
    v_out jsonb;
BEGIN
    IF NOT directory_has_platform_permission(p_actor, 'directory.suspend') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(p_mfa);
    IF v_action NOT IN ('suspend', 'reopen', 'disable_publish', 'enable_publish')
        OR nullif(btrim(v_reason), '') IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_clinic FROM clinics WHERE id = v_clinic_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF directory_is_practice_affiliated(p_actor, v_clinic_id) THEN RAISE EXCEPTION 'forbidden'; END IF;

    v_replayed := directory_receipt_get(p_actor, v_clinic_id, 'clinic_control', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    IF v_action = 'suspend' THEN
        UPDATE clinics SET status = 'suspended', policy_version = policy_version + 1 WHERE id = v_clinic_id;
        UPDATE directory_continuity_obligations SET status = 'follow_up_required'
        WHERE clinic_id = v_clinic_id AND status = 'booked';
    ELSIF v_action = 'reopen' THEN
        IF v_clinic.status <> 'suspended' THEN RAISE EXCEPTION 'conflict'; END IF;
        -- Reopen only if an unexpired approved clinic verification still exists.
        IF NOT EXISTS (
            SELECT FROM verifications v JOIN branches b ON (b.clinic_id, b.id) = (v.clinic_id, v.branch_id)
            WHERE v.clinic_id = v_clinic_id AND v.status = 'approved'
              AND b.approved_revision = b.version
              AND (v.expires_at IS NULL OR v.expires_at > clock_timestamp())
        ) THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        UPDATE clinics SET status = 'active', policy_version = policy_version + 1 WHERE id = v_clinic_id;
    ELSIF v_action = 'disable_publish' THEN
        INSERT INTO feature_flags (clinic_id, key, enabled, audience, expires_at, changed_by)
        VALUES (v_clinic_id, 'clinic.published', false, jsonb_build_object('reason', v_reason),
                (p_input->>'expires_at')::timestamptz, p_actor)
        ON CONFLICT (clinic_id, key) DO UPDATE SET
            enabled = false,
            audience = EXCLUDED.audience,
            expires_at = EXCLUDED.expires_at,
            changed_by = p_actor;
        UPDATE directory_continuity_obligations SET status = 'follow_up_required'
        WHERE clinic_id = v_clinic_id AND status = 'booked';
    ELSIF v_action = 'enable_publish' THEN
        INSERT INTO feature_flags (clinic_id, key, enabled, audience, expires_at, changed_by)
        VALUES (v_clinic_id, 'clinic.published', true, jsonb_build_object('reason', v_reason),
                (p_input->>'expires_at')::timestamptz, p_actor)
        ON CONFLICT (clinic_id, key) DO UPDATE SET
            enabled = true,
            audience = EXCLUDED.audience,
            expires_at = EXCLUDED.expires_at,
            changed_by = p_actor;
    END IF;

    v_out := jsonb_build_object(
        'id', v_clinic_id,
        'clinic_id', v_clinic_id,
        'action', v_action,
        'status', (SELECT status FROM clinics WHERE id = v_clinic_id),
        'published', directory_is_clinic_published(v_clinic_id, clock_timestamp()),
        'reason_code', v_reason
    );
    PERFORM directory_receipt_save(p_actor, v_clinic_id, 'clinic_control', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_branch_create(p_actor uuid, p_clinic uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_area_id uuid;
    v_replayed jsonb;
    v_id uuid;
    v_rev integer;
    v_out jsonb;
BEGIN
    IF NOT (
        workplace_is_owner(p_actor, p_clinic)
        OR EXISTS (SELECT FROM clinics WHERE id = p_clinic AND applicant_id = p_actor AND status IN ('draft', 'review'))
    ) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_replayed := directory_receipt_get(p_actor, p_clinic, 'branch_create', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    PERFORM directory_assert_valid_tz(coalesce(p_input->>'tz', 'Africa/Cairo'));
    SELECT id INTO v_area_id FROM areas WHERE code = p_input->>'area_code' AND active;
    IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;

    -- New branch starts with approved_revision = NULL: never inherits a sibling's evidence.
    INSERT INTO branches (
        clinic_id, area_id, code, name_ar, name_en, address, public_phone, tz, lat, lon, status, approved_revision
    ) VALUES (
        p_clinic, v_area_id, p_input->>'code', p_input->>'name_ar', p_input->>'name_en',
        coalesce(p_input->'address', '{}'::jsonb), p_input->>'public_phone',
        coalesce(p_input->>'tz', 'Africa/Cairo'),
        (p_input->>'lat')::numeric, (p_input->>'lon')::numeric, 'active', NULL
    ) RETURNING id, version INTO v_id, v_rev;

    v_out := jsonb_build_object(
        'id', v_id, 'clinic_id', p_clinic, 'branch_id', v_id, 'code', p_input->>'code',
        'revision', v_rev, 'approved_revision', NULL
    );
    PERFORM directory_receipt_save(p_actor, p_clinic, 'branch_create', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_branch_update(p_actor uuid, p_clinic uuid, p_branch uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_row branches%ROWTYPE;
    v_new_rev integer;
BEGIN
    IF NOT workplace_has_permission(p_actor, p_clinic, p_branch, 'directory.manage') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    SELECT * INTO v_row FROM branches WHERE clinic_id = p_clinic AND id = p_branch FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_row.version IS DISTINCT FROM (p_input->>'revision')::integer THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF p_input ? 'tz' THEN PERFORM directory_assert_valid_tz(p_input->>'tz'); END IF;

    -- Replacing or modifying branch details clears approved_revision until re-reviewed.
    UPDATE branches SET
        name_ar = coalesce(p_input->>'name_ar', name_ar),
        name_en = coalesce(p_input->>'name_en', name_en),
        public_phone = coalesce(p_input->>'public_phone', public_phone),
        tz = coalesce(p_input->>'tz', tz),
        lat = CASE WHEN p_input ? 'lat' THEN (p_input->>'lat')::numeric ELSE lat END,
        lon = CASE WHEN p_input ? 'lon' THEN (p_input->>'lon')::numeric ELSE lon END,
        address = coalesce(p_input->'address', address),
        status = coalesce(p_input->>'status', status),
        approved_revision = NULL
    WHERE id = v_row.id RETURNING version INTO v_new_rev;

    RETURN jsonb_build_object(
        'id', v_row.id, 'clinic_id', p_clinic, 'branch_id', v_row.id,
        'revision', v_new_rev, 'approved_revision', NULL,
        'status', (SELECT status FROM branches WHERE id = v_row.id)
    );
END
$$;

CREATE FUNCTION directory_assignment_create(p_actor uuid, p_clinic uuid, p_branch uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_doctor_id uuid := (p_input->>'doctor_id')::uuid;
    v_photo_id uuid := (p_input->>'photo_id')::uuid;
    v_doc doctors%ROWTYPE;
    v_member_id uuid;
    v_replayed jsonb;
    v_id uuid;
    v_out jsonb;
BEGIN
    IF NOT workplace_has_permission(p_actor, p_clinic, p_branch, 'directory.manage') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_replayed := directory_receipt_get(p_actor, p_branch, 'assignment_create', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    SELECT * INTO v_doc FROM doctors WHERE id = v_doctor_id AND status = 'verified';
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    -- Require active clinic membership and active doctor role at this branch.
    SELECT m.id INTO v_member_id
    FROM clinic_memberships m
    JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id)
        AND g.revoked_at IS NULL
    JOIN roles r ON r.id = g.role_id AND r.code = 'doctor' AND r.enabled
    WHERE m.clinic_id = p_clinic AND m.user_id = v_doc.user_id AND m.status = 'active'
      AND g.branch_id = p_branch;
    IF NOT FOUND THEN RAISE EXCEPTION 'forbidden'; END IF;

    IF v_photo_id IS NOT NULL THEN
        PERFORM FROM files WHERE id = v_photo_id AND purpose = 'doctor_portrait'
            AND scan_state = 'accepted' AND purged_at IS NULL
            AND (clinic_id IS NULL OR clinic_id = p_clinic);
        IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;
    END IF;

    INSERT INTO doctor_branches (
        clinic_id, branch_id, doctor_id, user_id, membership_id, active_from, active_until,
        status, pricing_delegated, practice_photo_id
    ) VALUES (
        p_clinic, p_branch, v_doctor_id, v_doc.user_id, v_member_id,
        (p_input->>'active_from')::date, (p_input->>'active_until')::date,
        'active', coalesce((p_input->>'pricing_delegated')::boolean, false), v_photo_id
    ) RETURNING id INTO v_id;

    v_out := jsonb_build_object(
        'id', v_id, 'clinic_id', p_clinic, 'branch_id', p_branch, 'doctor_id', v_doctor_id,
        'membership_id', v_member_id, 'pricing_delegated', coalesce((p_input->>'pricing_delegated')::boolean, false)
    );
    PERFORM directory_receipt_save(p_actor, p_branch, 'assignment_create', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_service_create(p_actor uuid, p_clinic uuid, p_branch uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_db_id uuid := (p_input->>'doctor_branch_id')::uuid;
    v_db doctor_branches%ROWTYPE;
    v_ct consultation_types%ROWTYPE;
    v_minutes integer := (p_input->>'minutes')::integer;
    v_buf_before integer := coalesce((p_input->>'buffer_before')::integer, 0);
    v_buf_after integer := coalesce((p_input->>'buffer_after')::integer, 0);
    v_wstart time := (p_input->>'window_start')::time;
    v_wend time := (p_input->>'window_end')::time;
    v_photo_id uuid := (p_input->>'practice_photo_id')::uuid;
    v_replayed jsonb;
    v_id uuid;
    v_out jsonb;
BEGIN
    SELECT * INTO v_db FROM doctor_branches
    WHERE id = v_db_id AND clinic_id = p_clinic AND branch_id = p_branch AND status = 'active' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF NOT (
        workplace_has_permission(p_actor, p_clinic, p_branch, 'directory.manage')
        OR (v_db.user_id = p_actor)
    ) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_replayed := directory_receipt_get(p_actor, p_branch, 'service_create', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    SELECT * INTO v_ct FROM consultation_types WHERE code = p_input->>'consultation_type_code' AND active;
    IF NOT FOUND OR v_ct.channel <> 'in_person' THEN RAISE EXCEPTION 'validation_error'; END IF;

    -- Cross-clinic buffered window conflict protection for the same doctor (T02).
    IF v_wstart IS NOT NULL AND v_wend IS NOT NULL THEN
        PERFORM FROM doctors WHERE id = v_db.doctor_id FOR UPDATE;
        IF EXISTS (
            SELECT FROM services s
            JOIN doctor_branches odb ON odb.id = s.doctor_branch_id AND odb.status = 'active'
            WHERE odb.doctor_id = v_db.doctor_id
              AND s.active
              AND s.window_start IS NOT NULL AND s.window_end IS NOT NULL
              AND NOT (s.doctor_branch_id = v_db.id AND s.consultation_type_id = v_ct.id)
              AND daterange(odb.active_from, odb.active_until, '[)') && daterange(v_db.active_from, v_db.active_until, '[)')
              AND (s.window_start - make_interval(mins => s.buffer_before)) < (v_wend + make_interval(mins => v_buf_after))
              AND (v_wstart - make_interval(mins => v_buf_before)) < (s.window_end + make_interval(mins => s.buffer_after))
        ) THEN
            RAISE EXCEPTION 'conflict';
        END IF;
    END IF;

    IF v_photo_id IS NOT NULL THEN
        PERFORM FROM files WHERE id = v_photo_id AND purpose = 'doctor_portrait'
            AND scan_state = 'accepted' AND purged_at IS NULL
            AND (clinic_id IS NULL OR clinic_id = p_clinic);
        IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;
        UPDATE doctor_branches SET practice_photo_id = v_photo_id WHERE id = v_db.id;
    END IF;

    -- Deactivate prior active revision of this service type in this branch only.
    UPDATE services SET active = false
    WHERE doctor_branch_id = v_db.id AND consultation_type_id = v_ct.id AND active;

    INSERT INTO services (
        clinic_id, branch_id, doctor_branch_id, consultation_type_id, labels, minutes,
        buffer_before, buffer_after, window_start, window_end, active
    ) VALUES (
        p_clinic, p_branch, v_db.id, v_ct.id, p_input->'labels', v_minutes,
        v_buf_before, v_buf_after, v_wstart, v_wend, true
    ) RETURNING id INTO v_id;

    v_out := jsonb_build_object(
        'id', v_id, 'service_id', v_id, 'clinic_id', p_clinic, 'branch_id', p_branch,
        'doctor_branch_id', v_db.id, 'consultation_type', v_ct.code, 'minutes', v_minutes
    );
    PERFORM directory_receipt_save(p_actor, p_branch, 'service_create', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_price_create(p_actor uuid, p_clinic uuid, p_branch uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_service services%ROWTYPE;
    v_db doctor_branches%ROWTYPE;
    v_valid_from timestamptz := (p_input->>'valid_from')::timestamptz;
    v_valid_until timestamptz := (p_input->>'valid_until')::timestamptz;
    v_amount bigint := (p_input->>'amount_minor')::bigint;
    v_currency char(3) := coalesce(p_input->>'currency', 'EGP')::char(3);
    v_replayed jsonb;
    v_id uuid;
    v_out jsonb;
BEGIN
    SELECT * INTO v_service FROM services
    WHERE id = (p_input->>'service_id')::uuid AND clinic_id = p_clinic AND branch_id = p_branch FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO v_db FROM doctor_branches WHERE id = v_service.doctor_branch_id;

    -- Owner/manager with directory.manage, OR the assigned doctor ONLY with explicit pricing_delegated = true.
    IF NOT (
        workplace_has_permission(p_actor, p_clinic, p_branch, 'directory.manage')
        OR (v_db.user_id = p_actor AND v_db.pricing_delegated)
    ) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_replayed := directory_receipt_get(p_actor, p_branch, 'price_create', p_input);
    IF v_replayed IS NOT NULL THEN RETURN v_replayed; END IF;

    -- Close any open prior price ending after v_valid_from without mutating historical amounts.
    UPDATE pricing SET valid_until = v_valid_from
    WHERE service_id = v_service.id AND valid_from < v_valid_from
      AND (valid_until IS NULL OR valid_until > v_valid_from);

    INSERT INTO pricing (clinic_id, branch_id, service_id, amount_minor, currency, valid_from, valid_until)
    VALUES (p_clinic, p_branch, v_service.id, v_amount, v_currency, v_valid_from, v_valid_until)
    RETURNING id INTO v_id;

    v_out := jsonb_build_object(
        'id', v_id, 'service_id', v_service.id, 'clinic_id', p_clinic, 'branch_id', p_branch,
        'amount_minor', v_amount, 'currency', trim(v_currency),
        'valid_from', v_valid_from, 'valid_until', v_valid_until
    );
    PERFORM directory_receipt_save(p_actor, p_branch, 'price_create', p_input, v_out);
    RETURN v_out;
END
$$;

CREATE FUNCTION directory_import_preview(p_actor uuid, p_clinic uuid, p_branch uuid, p_input jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_row jsonb;
    v_idx integer := 0;
    v_reason text;
    v_doc_id uuid;
    v_name_matches integer;
    v_accepted jsonb := '[]'::jsonb;
    v_quarantined jsonb := '[]'::jsonb;
    v_start time;
    v_end time;
BEGIN
    IF NOT workplace_has_permission(p_actor, p_clinic, p_branch, 'directory.manage') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    FOR v_row IN SELECT * FROM jsonb_array_elements(coalesce(p_input->'rows', '[]'::jsonb)) LOOP
        v_reason := NULL;
        v_doc_id := NULL;
        BEGIN
            IF v_row ? 'doctor_id' AND nullif(v_row->>'doctor_id', '') IS NOT NULL THEN
                v_doc_id := (v_row->>'doctor_id')::uuid;
                IF NOT EXISTS (
                    SELECT FROM doctor_branches db JOIN doctors d ON d.id = db.doctor_id AND d.status = 'verified'
                    WHERE db.clinic_id = p_clinic AND db.branch_id = p_branch AND db.doctor_id = v_doc_id AND db.status = 'active'
                ) THEN
                    v_reason := 'unassigned_or_unverified_doctor';
                END IF;
            ELSIF nullif(btrim(coalesce(v_row->>'doctor_name', '')), '') IS NOT NULL THEN
                SELECT count(*) INTO v_name_matches FROM doctors
                WHERE status = 'verified' AND (name_en = v_row->>'doctor_name' OR name_ar = v_row->>'doctor_name');
                IF v_name_matches <> 1 THEN
                    v_reason := 'ambiguous_doctor_name';
                ELSE
                    v_reason := 'doctor_id_required';
                END IF;
            ELSE
                v_reason := 'missing_doctor_identity';
            END IF;

            IF v_reason IS NULL THEN
                IF v_row ? 'tz' AND NOT EXISTS (SELECT FROM pg_timezone_names WHERE name = v_row->>'tz') THEN
                    v_reason := 'invalid_timezone';
                ELSE
                    v_start := (v_row->>'start_time')::time;
                    v_end := (v_row->>'end_time')::time;
                    IF v_start IS NULL OR v_end IS NULL OR v_end <= v_start THEN
                        v_reason := 'invalid_hours';
                    ELSIF coalesce((v_row->>'minutes')::integer, 0) NOT BETWEEN 1 AND 1440 THEN
                        v_reason := 'invalid_duration';
                    END IF;
                END IF;
            END IF;
        EXCEPTION WHEN others THEN
            v_reason := 'malformed_row';
        END;

        IF v_reason IS NOT NULL THEN
            INSERT INTO directory_schedule_import_quarantine (clinic_id, branch_id, actor_id, row_index, reason_code, summary)
            VALUES (p_clinic, p_branch, p_actor, v_idx, v_reason, jsonb_build_object('row_index', v_idx, 'reason', v_reason));
            v_quarantined := v_quarantined || jsonb_build_array(jsonb_build_object('row_index', v_idx, 'reason_code', v_reason));
        ELSE
            v_accepted := v_accepted || jsonb_build_array(jsonb_build_object(
                'row_index', v_idx, 'doctor_id', v_doc_id, 'start_time', v_start, 'end_time', v_end
            ));
        END IF;
        v_idx := v_idx + 1;
    END LOOP;

    RETURN jsonb_build_object(
        'accepted_count', jsonb_array_length(v_accepted),
        'quarantined_count', jsonb_array_length(v_quarantined),
        'accepted', v_accepted,
        'quarantined', v_quarantined
    );
END
$$;

CREATE FUNCTION directory_continuity_read(p_actor uuid, p_clinic uuid) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_items jsonb;
BEGIN
    -- Staff of the clinic retain continuity read even when the clinic is suspended or X32 disabled.
    IF NOT EXISTS (
        SELECT FROM clinic_memberships m
        JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id) = (m.clinic_id, m.user_id, m.id)
            AND g.revoked_at IS NULL
        WHERE m.clinic_id = p_clinic AND m.user_id = p_actor AND m.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_agg(jsonb_build_object(
        'id', o.id, 'branch_id', o.branch_id, 'doctor_id', o.doctor_id,
        'patient_ref', o.patient_ref, 'scheduled_at', o.scheduled_at, 'status', o.status
    ) ORDER BY o.scheduled_at, o.id) INTO v_items
    FROM directory_continuity_obligations o
    WHERE o.clinic_id = p_clinic;

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'clinic_status', (SELECT status FROM clinics WHERE id = p_clinic),
        'booking_allowed', directory_is_clinic_published(p_clinic, clock_timestamp()),
        'items', coalesce(v_items, '[]'::jsonb)
    );
END
$$;

CREATE FUNCTION directory_execute(p_operation text, p_input jsonb, p_request_id text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_mfa timestamptz;
    v_clinic uuid := (p_input->>'clinic_id')::uuid;
    v_branch uuid := (p_input->>'branch_id')::uuid;
    v_result jsonb;
    v_audit_clinic uuid;
    v_audit_branch uuid;
BEGIN
    IF p_operation NOT IN (
        'apply', 'applications_read', 'doctor_profile', 'file_register', 'file_scan',
        'verify_submit', 'queue_read', 'verify_decide', 'clinic_control',
        'branch_create', 'branch_update', 'assignment_create', 'service_create',
        'price_create', 'import_preview', 'continuity_read'
    ) THEN RAISE EXCEPTION 'validation_error'; END IF;

    SELECT i.actor_id, i.audience, i.mfa_at INTO v_actor, v_audience, v_mfa
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp()
    JOIN users u ON u.id = i.actor_id AND u.status = 'active';
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;

    IF p_operation IN ('queue_read', 'verify_decide', 'clinic_control') THEN
        IF v_audience <> 'platform' THEN RAISE EXCEPTION 'forbidden'; END IF;
    ELSIF p_operation IN (
        'branch_update', 'assignment_create', 'service_create', 'price_create', 'import_preview', 'continuity_read'
    ) THEN
        IF v_audience <> 'staff' THEN RAISE EXCEPTION 'forbidden'; END IF;
        IF v_mfa IS NULL OR v_mfa > clock_timestamp() THEN RAISE EXCEPTION 'mfa_required'; END IF;
    END IF;

    CASE p_operation
        WHEN 'apply' THEN v_result := directory_apply(v_actor, p_input);
        WHEN 'applications_read' THEN
            SELECT jsonb_build_object('items', coalesce(jsonb_agg(jsonb_build_object(
                'clinic_id', c.id, 'slug', c.slug, 'name_ar', c.name_ar, 'name_en', c.name_en, 'status', c.status,
                'verifications', coalesce((
                    SELECT jsonb_agg(jsonb_build_object(
                        'id', v.id, 'branch_id', v.branch_id, 'status', v.status,
                        'reason_code', v.reason_code, 'expires_at', v.expires_at, 'revision', v.version
                    ) ORDER BY v.submitted_at DESC)
                    FROM verifications v WHERE v.clinic_id = c.id
                ), '[]'::jsonb)
            ) ORDER BY c.created_at DESC), '[]'::jsonb)) INTO v_result
            FROM clinics c WHERE c.applicant_id = v_actor;
        WHEN 'doctor_profile' THEN v_result := directory_doctor_profile(v_actor, p_input);
        WHEN 'file_register' THEN v_result := directory_file_register(v_actor, p_input);
        WHEN 'file_scan' THEN v_result := directory_file_scan(v_actor, p_input);
        WHEN 'verify_submit' THEN v_result := directory_verify_submit(v_actor, p_input);
        WHEN 'queue_read' THEN
            IF NOT directory_has_platform_permission(v_actor, 'directory.verify') THEN
                RAISE EXCEPTION 'forbidden';
            END IF;
            SELECT jsonb_build_object('items', coalesce(jsonb_agg(jsonb_build_object(
                'id', v.id, 'clinic_id', v.clinic_id, 'branch_id', v.branch_id,
                'branch_revision', v.branch_revision, 'doctor_id', v.doctor_id,
                'status', v.status, 'reason_code', v.reason_code, 'submitted_at', v.submitted_at,
                'expires_at', v.expires_at, 'revision', v.version
            ) ORDER BY v.submitted_at ASC, v.id), '[]'::jsonb)) INTO v_result
            FROM verifications v;
        WHEN 'verify_decide' THEN v_result := directory_verify_decide(v_actor, v_mfa, p_input);
        WHEN 'clinic_control' THEN v_result := directory_clinic_control(v_actor, v_mfa, p_input);
        WHEN 'branch_create' THEN v_result := directory_branch_create(v_actor, v_clinic, p_input);
        WHEN 'branch_update' THEN v_result := directory_branch_update(v_actor, v_clinic, v_branch, p_input);
        WHEN 'assignment_create' THEN v_result := directory_assignment_create(v_actor, v_clinic, v_branch, p_input);
        WHEN 'service_create' THEN v_result := directory_service_create(v_actor, v_clinic, v_branch, p_input);
        WHEN 'price_create' THEN v_result := directory_price_create(v_actor, v_clinic, v_branch, p_input);
        WHEN 'import_preview' THEN v_result := directory_import_preview(v_actor, v_clinic, v_branch, p_input);
        WHEN 'continuity_read' THEN v_result := directory_continuity_read(v_actor, v_clinic);
    END CASE;

    v_audit_clinic := coalesce((v_result->>'clinic_id')::uuid, v_clinic);
    v_audit_branch := CASE WHEN v_audit_clinic IS NOT NULL THEN coalesce((v_result->>'branch_id')::uuid, v_branch) END;
    INSERT INTO audit_logs (
        actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id,
        result, reason_code
    ) VALUES (
        v_actor, v_audit_clinic, v_audit_branch, p_request_id, 'directory_' || p_operation, 'directory',
        (v_result->>'id')::uuid, 'allow', 'authorized'
    );
    RETURN v_result;
END
$$;

CREATE FUNCTION directory_record_denial(p_operation text, p_reason text, p_request_id text)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_actor uuid;
BEGIN
    IF p_operation NOT IN (
        'apply', 'applications_read', 'doctor_profile', 'file_register', 'file_scan',
        'verify_submit', 'queue_read', 'verify_decide', 'clinic_control',
        'branch_create', 'branch_update', 'assignment_create', 'service_create',
        'price_create', 'import_preview', 'continuity_read', 'preview_read'
    ) THEN RAISE EXCEPTION 'validation_error'; END IF;
    SELECT actor_id INTO v_actor FROM account_session_identity();
    INSERT INTO audit_logs (actor_id, request_id, action, resource_type, result, reason_code)
    VALUES (v_actor, p_request_id, 'directory_' || p_operation, 'directory', 'deny', p_reason);
END
$$;

REVOKE ALL ON FUNCTION
    protect_historical_pricing(),
    directory_has_platform_permission(uuid, text),
    directory_is_practice_affiliated(uuid, uuid),
    directory_assert_valid_tz(text),
    directory_receipt_get(uuid, uuid, text, jsonb),
    directory_receipt_save(uuid, uuid, text, jsonb, jsonb),
    directory_is_clinic_published(uuid, timestamptz),
    directory_public_preview(uuid, text, timestamptz),
    directory_apply(uuid, jsonb),
    directory_doctor_profile(uuid, jsonb),
    directory_file_register(uuid, jsonb),
    directory_file_scan(uuid, jsonb),
    directory_verify_submit(uuid, jsonb),
    directory_verify_decide(uuid, timestamptz, jsonb),
    directory_clinic_control(uuid, timestamptz, jsonb),
    directory_branch_create(uuid, uuid, jsonb),
    directory_branch_update(uuid, uuid, uuid, jsonb),
    directory_assignment_create(uuid, uuid, uuid, jsonb),
    directory_service_create(uuid, uuid, uuid, jsonb),
    directory_price_create(uuid, uuid, uuid, jsonb),
    directory_import_preview(uuid, uuid, uuid, jsonb),
    directory_continuity_read(uuid, uuid),
    directory_execute(text, jsonb, text),
    directory_record_denial(text, text, text)
FROM PUBLIC;
