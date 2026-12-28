-- Additive PostgreSQL 16 schema, forced RLS and atomic identity functions for Feature 003 (IAM-01).

ALTER TABLE users
    ADD COLUMN display_name VARCHAR,
    ADD COLUMN email VARCHAR,
    ADD COLUMN phone VARCHAR,
    ADD COLUMN password_hash VARCHAR,
    ADD COLUMN locale VARCHAR NOT NULL DEFAULT 'ar-EG',
    ADD COLUMN verified_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN audience VARCHAR NOT NULL DEFAULT 'staff',
    ADD COLUMN legacy_review_status VARCHAR,
    ADD COLUMN legacy_patient_account_id INTEGER,
    ADD CONSTRAINT ck_users_nonblank_display_name CHECK (display_name IS NULL OR btrim(display_name) <> ''),
    ADD CONSTRAINT ck_users_normalized_email CHECK (email IS NULL OR (email = lower(btrim(email)) AND position('@' in email) > 1)),
    ADD CONSTRAINT ck_users_e164_phone CHECK (phone IS NULL OR phone ~ '^\+[1-9][0-9]{7,14}$'),
    ADD CONSTRAINT ck_users_locale CHECK (locale IN ('ar-EG', 'en-EG')),
    ADD CONSTRAINT ck_users_audience CHECK (audience IN ('patient', 'staff', 'platform')),
    ADD CONSTRAINT ck_users_legacy_review_status CHECK (legacy_review_status IS NULL OR legacy_review_status IN ('pending_review', 'approved', 'rejected')),
    ADD CONSTRAINT ck_users_legacy_patient_account_id CHECK (legacy_patient_account_id IS NULL OR legacy_patient_account_id > 0);

CREATE UNIQUE INDEX uq_users_email ON users (email) WHERE email IS NOT NULL;
CREATE UNIQUE INDEX uq_users_legacy_patient_account_id ON users (legacy_patient_account_id) WHERE legacy_patient_account_id IS NOT NULL;
CREATE INDEX ix_users_phone ON users (phone) WHERE phone IS NOT NULL;
CREATE INDEX ix_users_status ON users (status);

CREATE TABLE patients (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    user_id UUID,
    display_name VARCHAR NOT NULL,
    birth_date DATE,
    status VARCHAR DEFAULT 'active' NOT NULL,
    origin_clinic_id UUID,
    CONSTRAINT pk_patients PRIMARY KEY (id),
    CONSTRAINT ck_patients_positive_version CHECK (version > 0),
    CONSTRAINT ck_patients_nonblank_name CHECK (btrim(display_name) <> ''),
    CONSTRAINT ck_patients_status CHECK (status IN ('active', 'provisional', 'suspended', 'erased')),
    CONSTRAINT ck_patients_origin_or_user CHECK (user_id IS NOT NULL OR origin_clinic_id IS NOT NULL),
    CONSTRAINT fk_patients_user_id FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT fk_patients_origin_clinic_id FOREIGN KEY (origin_clinic_id) REFERENCES clinics (id)
);

CREATE UNIQUE INDEX uq_patients_user_id ON patients (user_id) WHERE user_id IS NOT NULL;
CREATE INDEX ix_patients_origin_clinic_status ON patients (origin_clinic_id, status);

ALTER TABLE sessions
    ADD COLUMN audience VARCHAR NOT NULL DEFAULT 'staff',
    ADD COLUMN device_label VARCHAR,
    ADD COLUMN csrf_digest VARCHAR(64),
    ADD COLUMN mfa_at TIMESTAMP WITH TIME ZONE,
    ADD CONSTRAINT ck_sessions_audience CHECK (audience IN ('patient', 'staff', 'platform')),
    ADD CONSTRAINT ck_sessions_device_label CHECK (device_label IS NULL OR length(btrim(device_label)) BETWEEN 1 AND 128),
    ADD CONSTRAINT ck_sessions_csrf_digest CHECK (csrf_digest IS NULL OR csrf_digest ~ '^[0-9a-f]{64}$');

CREATE INDEX ix_sessions_user_expires ON sessions (user_id, expires_at);

CREATE TABLE auth_challenges (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    user_id UUID NOT NULL,
    kind VARCHAR NOT NULL,
    audience VARCHAR NOT NULL,
    digest VARCHAR(64) NOT NULL,
    attempts INTEGER DEFAULT 0 NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used_at TIMESTAMP WITH TIME ZONE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_auth_challenges PRIMARY KEY (id),
    CONSTRAINT ck_auth_challenges_positive_version CHECK (version > 0),
    CONSTRAINT ck_auth_challenges_kind CHECK (kind IN ('reset', 'verify', 'mfa_step_up', 'mfa_enrol', 'mfa_recover')),
    CONSTRAINT ck_auth_challenges_audience CHECK (audience IN ('patient', 'staff', 'platform')),
    CONSTRAINT ck_auth_challenges_digest CHECK (digest ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_auth_challenges_attempts CHECK (attempts >= 0 AND attempts <= 5),
    CONSTRAINT uq_auth_challenges_digest UNIQUE (digest),
    CONSTRAINT fk_auth_challenges_user_id FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE INDEX ix_auth_challenges_user_kind_expires ON auth_challenges (user_id, kind, expires_at);

CREATE TABLE auth_factors (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    user_id UUID NOT NULL,
    kind VARCHAR NOT NULL,
    credential_ref VARCHAR NOT NULL,
    secret_payload VARCHAR,
    confirmed_at TIMESTAMP WITH TIME ZONE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_auth_factors PRIMARY KEY (id),
    CONSTRAINT ck_auth_factors_positive_version CHECK (version > 0),
    CONSTRAINT ck_auth_factors_kind CHECK (kind IN ('totp', 'recovery_code', 'passkey')),
    CONSTRAINT ck_auth_factors_credential_ref CHECK (btrim(credential_ref) <> ''),
    CONSTRAINT ck_auth_factors_secret_wiped_on_revoke CHECK (revoked_at IS NULL OR secret_payload IS NULL),
    CONSTRAINT uq_auth_factors_credential_ref UNIQUE (credential_ref),
    CONSTRAINT fk_auth_factors_user_id FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE INDEX ix_auth_factors_user_kind ON auth_factors (user_id, kind);

CREATE TABLE identity_login_throttles (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    bucket_digest VARCHAR(64) NOT NULL,
    window_start TIMESTAMP WITH TIME ZONE NOT NULL,
    attempts INTEGER DEFAULT 0 NOT NULL,
    blocked_until TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_identity_login_throttles PRIMARY KEY (id),
    CONSTRAINT ck_identity_login_throttles_positive_version CHECK (version > 0),
    CONSTRAINT ck_identity_login_throttles_bucket_digest CHECK (bucket_digest ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_identity_login_throttles_attempts CHECK (attempts >= 0),
    CONSTRAINT uq_identity_login_throttles_bucket_window UNIQUE (bucket_digest, window_start)
);

CREATE INDEX ix_identity_login_throttles_blocked_until ON identity_login_throttles (blocked_until);

CREATE TABLE consents (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    patient_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    purpose VARCHAR NOT NULL,
    policy_version VARCHAR NOT NULL,
    decision VARCHAR NOT NULL,
    effective_at TIMESTAMP WITH TIME ZONE NOT NULL,
    proof_digest VARCHAR(64) NOT NULL,
    CONSTRAINT pk_consents PRIMARY KEY (id),
    CONSTRAINT ck_consents_purpose CHECK (purpose IN ('terms', 'privacy', 'account_processing', 'platform_support')),
    CONSTRAINT ck_consents_policy_version CHECK (btrim(policy_version) <> ''),
    CONSTRAINT ck_consents_decision CHECK (decision IN ('granted', 'withdrawn')),
    CONSTRAINT ck_consents_proof_digest CHECK (proof_digest ~ '^[0-9a-f]{64}$'),
    CONSTRAINT uq_consents_patient_purpose_effective UNIQUE (patient_id, purpose, effective_at),
    CONSTRAINT fk_consents_patient_id FOREIGN KEY (patient_id) REFERENCES patients (id),
    CONSTRAINT fk_consents_actor_id FOREIGN KEY (actor_id) REFERENCES users (id)
);

CREATE INDEX ix_consents_actor_effective ON consents (actor_id, effective_at);

-- Expand audit_logs check constraints additively while retaining all Feature 001 values.
ALTER TABLE audit_logs
    DROP CONSTRAINT ck_audit_logs_action,
    DROP CONSTRAINT ck_audit_logs_resource_type,
    DROP CONSTRAINT ck_audit_logs_decision;

ALTER TABLE audit_logs
    ADD CONSTRAINT ck_audit_logs_action CHECK (action IN (
        'discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration',
        'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change',
        'reset_request', 'reset_confirm', 'session_list', 'session_revoke',
        'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle'
    )),
    ADD CONSTRAINT ck_audit_logs_resource_type CHECK (resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated'
    )),
    ADD CONSTRAINT ck_audit_logs_decision CHECK (
        (result = 'allow' AND actor_id IS NOT NULL AND reason_code = 'authorized')
        OR (result = 'deny' AND reason_code IN (
            'unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable',
            'forbidden', 'conflict', 'expired', 'stale_revision', 'throttled', 'mfa_required', 'pending_review'
        ))
    );

-- Append-only enforcement on consents and version bumps on new mutable tables.
CREATE TRIGGER append_only_consents BEFORE UPDATE OR DELETE ON consents
FOR EACH ROW EXECUTE FUNCTION protect_audit();
CREATE TRIGGER append_only_consents_truncate BEFORE TRUNCATE ON consents
FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

DO $$
DECLARE tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['patients', 'auth_challenges', 'auth_factors', 'identity_login_throttles'] LOOP
        EXECUTE 'CREATE TRIGGER directory_version BEFORE UPDATE ON ' || quote_ident(tbl) ||
            ' FOR EACH ROW EXECUTE FUNCTION directory_version()';
    END LOOP;
END
$$;

-- Live session identity verification inside PostgreSQL for Feature 003 forced RLS.
CREATE FUNCTION account_session_identity() RETURNS TABLE (
    actor_id uuid,
    session_id uuid,
    audience text,
    auth_version integer,
    mfa_at timestamp with time zone,
    session_version integer,
    csrf_digest text,
    last_seen_at timestamp with time zone,
    expires_at timestamp with time zone
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT u.id, s.id, s.audience, u.auth_version, s.mfa_at, s.version, s.csrf_digest, s.last_seen_at, s.expires_at
    FROM sessions s
    JOIN users u ON u.id = s.user_id
    WHERE s.token_digest = current_setting('caredesk.session_token_digest', true)
      AND (
          coalesce(current_setting('caredesk.audience', true), '') = ''
          OR s.audience = current_setting('caredesk.audience', true)
      )
      AND u.status = 'active'
      AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved')
      AND s.auth_version = u.auth_version
      AND s.revoked_at IS NULL
      AND s.expires_at > statement_timestamp()
      AND (
          (s.audience = 'patient'
              AND s.created_at + interval '12 hours' > statement_timestamp()
              AND s.last_seen_at + interval '30 minutes' > statement_timestamp())
          OR
          (s.audience IN ('staff', 'platform')
              AND s.created_at + interval '8 hours' > statement_timestamp()
              AND s.last_seen_at + interval '15 minutes' > statement_timestamp())
      )
$$;

-- Shared PostgreSQL abuse throttling functions (no direct runtime table access).
CREATE FUNCTION identity_throttle_state(p_bucket_digest text, p_now timestamp with time zone)
RETURNS TABLE (blocked_until timestamp with time zone, attempts integer)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT t.blocked_until, t.attempts
    FROM identity_login_throttles t
    WHERE t.bucket_digest = p_bucket_digest
      AND t.blocked_until IS NOT NULL
      AND t.blocked_until > p_now
    ORDER BY t.blocked_until DESC
    LIMIT 1
$$;

CREATE FUNCTION identity_throttle_record_failure(
    p_bucket_digest text,
    p_max_attempts integer,
    p_window_minutes integer,
    p_lock_minutes integer,
    p_now timestamp with time zone
) RETURNS TABLE (attempts integer, blocked_until timestamp with time zone)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_row RECORD;
    v_new_attempts integer;
    v_blocked timestamp with time zone;
BEGIN
    SELECT * INTO v_row
    FROM identity_login_throttles
    WHERE bucket_digest = p_bucket_digest
    ORDER BY window_start DESC
    LIMIT 1
    FOR UPDATE;

    IF NOT FOUND THEN
        v_new_attempts := 1;
        v_blocked := CASE WHEN v_new_attempts >= p_max_attempts
            THEN p_now + make_interval(mins => p_lock_minutes) ELSE NULL END;
        INSERT INTO identity_login_throttles (bucket_digest, window_start, attempts, blocked_until)
        VALUES (p_bucket_digest, p_now, v_new_attempts, v_blocked);
        RETURN QUERY SELECT v_new_attempts, v_blocked;
        RETURN;
    END IF;

    IF v_row.blocked_until IS NOT NULL AND v_row.blocked_until > p_now THEN
        RETURN QUERY SELECT v_row.attempts, v_row.blocked_until;
        RETURN;
    END IF;

    IF p_now - v_row.window_start > make_interval(mins => p_window_minutes)
       OR (v_row.blocked_until IS NOT NULL AND v_row.blocked_until <= p_now)
    THEN
        v_new_attempts := 1;
        v_blocked := CASE WHEN v_new_attempts >= p_max_attempts
            THEN p_now + make_interval(mins => p_lock_minutes) ELSE NULL END;
        UPDATE identity_login_throttles
        SET window_start = p_now, attempts = v_new_attempts, blocked_until = v_blocked
        WHERE id = v_row.id;
        RETURN QUERY SELECT v_new_attempts, v_blocked;
        RETURN;
    END IF;

    v_new_attempts := v_row.attempts + 1;
    v_blocked := CASE WHEN v_new_attempts >= p_max_attempts
        THEN p_now + make_interval(mins => p_lock_minutes) ELSE NULL END;
    UPDATE identity_login_throttles
    SET attempts = v_new_attempts, blocked_until = v_blocked
    WHERE id = v_row.id;
    RETURN QUERY SELECT v_new_attempts, v_blocked;
END
$$;

CREATE FUNCTION identity_throttle_clear(p_bucket_digest text) RETURNS void
LANGUAGE sql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    DELETE FROM identity_login_throttles WHERE bucket_digest = p_bucket_digest
$$;

-- Atomic patient self-registration without staff review.
CREATE FUNCTION identity_register_patient(
    p_display_name text,
    p_email text,
    p_phone text,
    p_password_hash text,
    p_locale text,
    p_birth_date date,
    p_policy_version text,
    p_proof_digest text,
    p_token_digest text,
    p_csrf_digest text,
    p_device_label text,
    p_now timestamp with time zone
) RETURNS TABLE (
    user_id uuid,
    patient_id uuid,
    session_id uuid,
    user_version integer,
    patient_version integer,
    expires_at timestamp with time zone
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_user_id uuid;
    v_user_version integer;
    v_patient_id uuid;
    v_patient_version integer;
    v_session_id uuid;
    v_expires timestamp with time zone;
BEGIN
    INSERT INTO users (display_name, email, phone, password_hash, locale, status, auth_version, audience, verified_at)
    VALUES (p_display_name, p_email, p_phone, p_password_hash, p_locale, 'active', 1, 'patient', p_now)
    RETURNING id, version INTO v_user_id, v_user_version;

    INSERT INTO patients (user_id, display_name, birth_date, status)
    VALUES (v_user_id, p_display_name, p_birth_date, 'active')
    RETURNING id, version INTO v_patient_id, v_patient_version;

    INSERT INTO consents (patient_id, actor_id, purpose, policy_version, decision, effective_at, proof_digest)
    VALUES (v_patient_id, v_user_id, 'terms', p_policy_version, 'granted', p_now, p_proof_digest);

    v_expires := p_now + interval '12 hours';
    INSERT INTO sessions (user_id, token_digest, auth_version, audience, device_label, csrf_digest, last_seen_at, expires_at)
    VALUES (v_user_id, p_token_digest, 1, 'patient', p_device_label, p_csrf_digest, p_now, v_expires)
    RETURNING id INTO v_session_id;

    RETURN QUERY SELECT v_user_id, v_patient_id, v_session_id, v_user_version, v_patient_version, v_expires;
END
$$;

-- Controlled credential lookup for login and neutral recovery (never exposes raw table to runtime).
CREATE FUNCTION identity_lookup_login(p_email text) RETURNS TABLE (
    user_id uuid,
    email text,
    display_name text,
    phone text,
    locale text,
    status text,
    auth_version integer,
    password_hash text,
    audience text,
    legacy_review_status text,
    legacy_patient_account_id integer,
    user_version integer,
    has_confirmed_mfa boolean
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT u.id, u.email, u.display_name, u.phone, u.locale, u.status, u.auth_version,
           u.password_hash, u.audience, u.legacy_review_status, u.legacy_patient_account_id, u.version,
           EXISTS (
               SELECT 1 FROM auth_factors f
               WHERE f.user_id = u.id AND f.kind = 'totp'
                 AND f.confirmed_at IS NOT NULL AND f.revoked_at IS NULL
           )
    FROM users u
    WHERE u.email = p_email
$$;

CREATE FUNCTION identity_rehash_password(p_user_id uuid, p_new_hash text) RETURNS void
LANGUAGE sql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    UPDATE users SET password_hash = p_new_hash WHERE id = p_user_id AND status = 'active'
$$;

CREATE FUNCTION identity_create_session(
    p_user_id uuid,
    p_audience text,
    p_token_digest text,
    p_csrf_digest text,
    p_device_label text,
    p_mfa_at timestamp with time zone,
    p_now timestamp with time zone
) RETURNS TABLE (
    session_id uuid,
    auth_version integer,
    expires_at timestamp with time zone
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_auth_version integer;
    v_expires timestamp with time zone;
    v_session_id uuid;
BEGIN
    SELECT u.auth_version INTO v_auth_version
    FROM users u
    WHERE u.id = p_user_id AND u.status = 'active'
      AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'account_inactive';
    END IF;

    v_expires := CASE WHEN p_audience = 'patient' THEN p_now + interval '12 hours' ELSE p_now + interval '8 hours' END;
    INSERT INTO sessions (user_id, token_digest, auth_version, audience, device_label, csrf_digest, mfa_at, last_seen_at, expires_at)
    VALUES (p_user_id, p_token_digest, v_auth_version, p_audience, p_device_label, p_csrf_digest, p_mfa_at, p_now, v_expires)
    RETURNING id INTO v_session_id;

    RETURN QUERY SELECT v_session_id, v_auth_version, v_expires;
END
$$;

CREATE FUNCTION identity_touch_session() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_session_id uuid;
    v_expires timestamp with time zone;
BEGIN
    SELECT i.session_id, i.expires_at INTO v_session_id, v_expires FROM account_session_identity() i;
    IF NOT FOUND THEN
        RETURN false;
    END IF;
    IF statement_timestamp() < v_expires THEN
        UPDATE sessions SET last_seen_at = statement_timestamp() WHERE id = v_session_id AND revoked_at IS NULL;
    END IF;
    RETURN true;
END
$$;

CREATE FUNCTION identity_revoke_my_session(p_target_session_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor_id uuid;
    v_updated integer;
BEGIN
    SELECT i.actor_id INTO v_actor_id FROM account_session_identity() i;
    IF NOT FOUND THEN
        RETURN false;
    END IF;
    UPDATE sessions
    SET revoked_at = statement_timestamp()
    WHERE id = p_target_session_id AND user_id = v_actor_id AND revoked_at IS NULL;
    GET DIAGNOSTICS v_updated = ROW_COUNT;
    RETURN v_updated = 1;
END
$$;

CREATE FUNCTION identity_update_my_profile(
    p_expected_version integer,
    p_display_name text,
    p_phone text,
    p_phone_set boolean,
    p_locale text,
    p_birth_date date,
    p_birth_date_set boolean
) RETURNS TABLE (
    outcome text,
    user_version integer,
    patient_version integer
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor_id uuid;
    v_current_version integer;
    v_new_user_version integer;
    v_new_patient_version integer;
BEGIN
    SELECT i.actor_id INTO v_actor_id FROM account_session_identity() i;
    IF NOT FOUND THEN
        RETURN QUERY SELECT 'unauthorized'::text, NULL::integer, NULL::integer;
        RETURN;
    END IF;

    SELECT u.version INTO v_current_version FROM users u WHERE u.id = v_actor_id FOR UPDATE;
    IF v_current_version IS DISTINCT FROM p_expected_version THEN
        RETURN QUERY SELECT 'stale_revision'::text, v_current_version, NULL::integer;
        RETURN;
    END IF;

    UPDATE users
    SET display_name = coalesce(p_display_name, display_name),
        phone = CASE WHEN p_phone_set THEN p_phone ELSE phone END,
        locale = coalesce(p_locale, locale)
    WHERE id = v_actor_id
    RETURNING version INTO v_new_user_version;

    UPDATE patients
    SET display_name = coalesce(p_display_name, display_name),
        birth_date = CASE WHEN p_birth_date_set THEN p_birth_date ELSE birth_date END
    WHERE user_id = v_actor_id
    RETURNING version INTO v_new_patient_version;

    RETURN QUERY SELECT 'ok'::text, v_new_user_version, v_new_patient_version;
END
$$;

-- Expiring single-purpose challenges and atomic single-use reset confirmation.
CREATE FUNCTION identity_create_challenge(
    p_user_id uuid,
    p_kind text,
    p_audience text,
    p_digest text,
    p_ttl_seconds integer,
    p_now timestamp with time zone
) RETURNS TABLE (challenge_id uuid, expires_at timestamp with time zone)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_id uuid;
    v_expires timestamp with time zone;
BEGIN
    v_expires := p_now + make_interval(secs => p_ttl_seconds);
    INSERT INTO auth_challenges (user_id, kind, audience, digest, attempts, expires_at)
    VALUES (p_user_id, p_kind, p_audience, p_digest, 0, v_expires)
    RETURNING id INTO v_id;
    RETURN QUERY SELECT v_id, v_expires;
END
$$;

CREATE FUNCTION identity_consume_reset(
    p_digest text,
    p_new_password_hash text,
    p_now timestamp with time zone
) RETURNS TABLE (
    outcome text,
    user_id uuid,
    new_auth_version integer
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_ch RECORD;
    v_auth_version integer;
    v_status text;
BEGIN
    SELECT * INTO v_ch
    FROM auth_challenges
    WHERE digest = p_digest AND kind = 'reset'
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT 'not_found'::text, NULL::uuid, NULL::integer;
        RETURN;
    END IF;

    IF v_ch.used_at IS NOT NULL OR v_ch.revoked_at IS NOT NULL OR v_ch.expires_at <= p_now OR v_ch.attempts >= 5 THEN
        RETURN QUERY SELECT 'expired'::text, v_ch.user_id, NULL::integer;
        RETURN;
    END IF;

    SELECT u.status INTO v_status FROM users u WHERE u.id = v_ch.user_id FOR UPDATE;
    IF v_status <> 'active' THEN
        RETURN QUERY SELECT 'forbidden'::text, v_ch.user_id, NULL::integer;
        RETURN;
    END IF;

    UPDATE auth_challenges SET used_at = p_now WHERE id = v_ch.id;
    UPDATE auth_challenges
    SET revoked_at = p_now
    WHERE auth_challenges.user_id = v_ch.user_id
      AND id <> v_ch.id
      AND used_at IS NULL
      AND revoked_at IS NULL;

    UPDATE users
    SET password_hash = p_new_password_hash, auth_version = auth_version + 1
    WHERE id = v_ch.user_id
    RETURNING auth_version INTO v_auth_version;

    UPDATE sessions
    SET revoked_at = p_now
    WHERE sessions.user_id = v_ch.user_id AND revoked_at IS NULL;

    RETURN QUERY SELECT 'ok'::text, v_ch.user_id, v_auth_version;
END
$$;

CREATE FUNCTION identity_change_my_password(
    p_new_password_hash text,
    p_new_token_digest text,
    p_new_csrf_digest text,
    p_now timestamp with time zone
) RETURNS TABLE (
    outcome text,
    new_session_id uuid,
    new_auth_version integer,
    expires_at timestamp with time zone
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor_id uuid;
    v_old_session_id uuid;
    v_audience text;
    v_device_label text;
    v_mfa_at timestamp with time zone;
    v_new_auth_version integer;
    v_new_session_id uuid;
    v_expires timestamp with time zone;
BEGIN
    SELECT i.actor_id, i.session_id, i.audience, i.mfa_at
    INTO v_actor_id, v_old_session_id, v_audience, v_mfa_at
    FROM account_session_identity() i;
    IF NOT FOUND THEN
        RETURN QUERY SELECT 'unauthorized'::text, NULL::uuid, NULL::integer, NULL::timestamp with time zone;
        RETURN;
    END IF;

    SELECT s.device_label INTO v_device_label FROM sessions s WHERE s.id = v_old_session_id;

    UPDATE users
    SET password_hash = p_new_password_hash, auth_version = auth_version + 1
    WHERE id = v_actor_id
    RETURNING auth_version INTO v_new_auth_version;

    UPDATE sessions
    SET revoked_at = p_now
    WHERE user_id = v_actor_id AND revoked_at IS NULL;

    UPDATE auth_challenges
    SET revoked_at = p_now
    WHERE user_id = v_actor_id AND kind = 'reset' AND used_at IS NULL AND revoked_at IS NULL;

    v_expires := CASE WHEN v_audience = 'patient' THEN p_now + interval '12 hours' ELSE p_now + interval '8 hours' END;
    INSERT INTO sessions (user_id, token_digest, auth_version, audience, device_label, csrf_digest, mfa_at, last_seen_at, expires_at)
    VALUES (v_actor_id, p_new_token_digest, v_new_auth_version, v_audience, v_device_label, p_new_csrf_digest, v_mfa_at, p_now, v_expires)
    RETURNING id INTO v_new_session_id;

    RETURN QUERY SELECT 'ok'::text, v_new_session_id, v_new_auth_version, v_expires;
END
$$;

-- MFA enrolment, lookup, verification, recovery and secret-destroying removal.
CREATE FUNCTION identity_enrol_mfa(
    p_totp_ref text,
    p_totp_secret text,
    p_recovery_refs text[],
    p_challenge_digest text,
    p_ttl_seconds integer,
    p_now timestamp with time zone
) RETURNS TABLE (
    factor_id uuid,
    challenge_id uuid,
    expires_at timestamp with time zone
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor_id uuid;
    v_audience text;
    v_factor_id uuid;
    v_challenge_id uuid;
    v_expires timestamp with time zone;
    v_ref text;
BEGIN
    SELECT i.actor_id, i.audience INTO v_actor_id, v_audience FROM account_session_identity() i;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;

    INSERT INTO auth_factors (user_id, kind, credential_ref, secret_payload, confirmed_at)
    VALUES (v_actor_id, 'totp', p_totp_ref, p_totp_secret, NULL)
    RETURNING id INTO v_factor_id;

    FOREACH v_ref IN ARRAY p_recovery_refs LOOP
        INSERT INTO auth_factors (user_id, kind, credential_ref, secret_payload, confirmed_at)
        VALUES (v_actor_id, 'recovery_code', v_ref, NULL, NULL);
    END LOOP;

    v_expires := p_now + make_interval(secs => p_ttl_seconds);
    INSERT INTO auth_challenges (user_id, kind, audience, digest, attempts, expires_at)
    VALUES (v_actor_id, 'mfa_enrol', v_audience, p_challenge_digest, 0, v_expires)
    RETURNING id INTO v_challenge_id;

    RETURN QUERY SELECT v_factor_id, v_challenge_id, v_expires;
END
$$;

CREATE FUNCTION identity_lookup_challenge(p_digest text) RETURNS TABLE (
    challenge_id uuid,
    user_id uuid,
    kind text,
    audience text,
    attempts integer,
    expires_at timestamp with time zone,
    used_at timestamp with time zone,
    revoked_at timestamp with time zone
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT c.id, c.user_id, c.kind, c.audience, c.attempts, c.expires_at, c.used_at, c.revoked_at
    FROM auth_challenges c
    WHERE c.digest = p_digest
$$;

CREATE FUNCTION identity_increment_challenge_attempt(p_challenge_id uuid) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_attempts integer;
BEGIN
    UPDATE auth_challenges
    SET attempts = LEAST(attempts + 1, 5),
        revoked_at = CASE WHEN attempts + 1 >= 5 THEN coalesce(revoked_at, statement_timestamp()) ELSE revoked_at END
    WHERE id = p_challenge_id
    RETURNING attempts INTO v_attempts;
    RETURN coalesce(v_attempts, 5);
END
$$;

CREATE FUNCTION identity_get_user_totp_factors(p_user_id uuid, p_include_unconfirmed boolean)
RETURNS TABLE (
    factor_id uuid,
    secret_payload text,
    confirmed_at timestamp with time zone
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT f.id, f.secret_payload, f.confirmed_at
    FROM auth_factors f
    WHERE f.user_id = p_user_id
      AND f.kind = 'totp'
      AND f.revoked_at IS NULL
      AND f.secret_payload IS NOT NULL
      AND (p_include_unconfirmed OR f.confirmed_at IS NOT NULL)
$$;

CREATE FUNCTION identity_complete_mfa_verify(
    p_user_id uuid,
    p_audience text,
    p_challenge_id uuid,
    p_confirm_factor_id uuid,
    p_old_session_id uuid,
    p_new_token_digest text,
    p_new_csrf_digest text,
    p_device_label text,
    p_now timestamp with time zone
) RETURNS TABLE (
    outcome text,
    new_session_id uuid,
    expires_at timestamp with time zone,
    mfa_at timestamp with time zone
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_ch RECORD;
    v_auth_version integer;
    v_new_session_id uuid;
    v_expires timestamp with time zone;
BEGIN
    IF p_challenge_id IS NOT NULL THEN
        SELECT * INTO v_ch FROM auth_challenges WHERE id = p_challenge_id FOR UPDATE;
        IF NOT FOUND OR v_ch.user_id <> p_user_id OR v_ch.audience <> p_audience THEN
            RETURN QUERY SELECT 'forbidden'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone;
            RETURN;
        END IF;
        IF v_ch.used_at IS NOT NULL OR v_ch.revoked_at IS NOT NULL OR v_ch.expires_at <= p_now OR v_ch.attempts >= 5 THEN
            RETURN QUERY SELECT 'expired'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone;
            RETURN;
        END IF;
        UPDATE auth_challenges SET used_at = p_now WHERE id = v_ch.id;
        UPDATE auth_challenges
        SET revoked_at = p_now
        WHERE user_id = p_user_id AND kind = v_ch.kind AND id <> v_ch.id AND used_at IS NULL AND revoked_at IS NULL;
    END IF;

    IF p_confirm_factor_id IS NOT NULL THEN
        UPDATE auth_factors
        SET confirmed_at = p_now
        WHERE id = p_confirm_factor_id AND user_id = p_user_id AND kind = 'totp' AND revoked_at IS NULL;
        UPDATE auth_factors
        SET confirmed_at = p_now
        WHERE user_id = p_user_id AND kind = 'recovery_code' AND confirmed_at IS NULL AND revoked_at IS NULL;
    END IF;

    SELECT u.auth_version INTO v_auth_version
    FROM users u
    WHERE u.id = p_user_id AND u.status = 'active';
    IF NOT FOUND THEN
        RETURN QUERY SELECT 'forbidden'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone;
        RETURN;
    END IF;

    IF p_old_session_id IS NOT NULL THEN
        UPDATE sessions SET revoked_at = p_now WHERE id = p_old_session_id AND user_id = p_user_id AND revoked_at IS NULL;
    END IF;

    v_expires := CASE WHEN p_audience = 'patient' THEN p_now + interval '12 hours' ELSE p_now + interval '8 hours' END;
    INSERT INTO sessions (user_id, token_digest, auth_version, audience, device_label, csrf_digest, mfa_at, last_seen_at, expires_at)
    VALUES (p_user_id, p_new_token_digest, v_auth_version, p_audience, p_device_label, p_new_csrf_digest, p_now, p_now, v_expires)
    RETURNING id INTO v_new_session_id;

    RETURN QUERY SELECT 'ok'::text, v_new_session_id, v_expires, p_now;
END
$$;

CREATE FUNCTION identity_consume_recovery_code(
    p_user_id uuid,
    p_audience text,
    p_code_ref text,
    p_challenge_id uuid,
    p_old_session_id uuid,
    p_new_token_digest text,
    p_new_csrf_digest text,
    p_device_label text,
    p_now timestamp with time zone
) RETURNS TABLE (
    outcome text,
    new_session_id uuid,
    expires_at timestamp with time zone,
    mfa_at timestamp with time zone,
    remaining_codes integer
) LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_factor RECORD;
    v_ch RECORD;
    v_auth_version integer;
    v_new_session_id uuid;
    v_expires timestamp with time zone;
    v_remaining integer;
BEGIN
    IF p_challenge_id IS NOT NULL THEN
        SELECT * INTO v_ch FROM auth_challenges WHERE id = p_challenge_id FOR UPDATE;
        IF NOT FOUND OR v_ch.user_id <> p_user_id OR v_ch.audience <> p_audience THEN
            RETURN QUERY SELECT 'forbidden'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone, 0;
            RETURN;
        END IF;
        IF v_ch.used_at IS NOT NULL OR v_ch.revoked_at IS NOT NULL OR v_ch.expires_at <= p_now OR v_ch.attempts >= 5 THEN
            RETURN QUERY SELECT 'expired'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone, 0;
            RETURN;
        END IF;
    END IF;

    SELECT * INTO v_factor
    FROM auth_factors
    WHERE user_id = p_user_id AND kind = 'recovery_code' AND credential_ref = p_code_ref AND confirmed_at IS NOT NULL
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT 'not_found'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone, 0;
        RETURN;
    END IF;
    IF v_factor.revoked_at IS NOT NULL THEN
        RETURN QUERY SELECT 'used'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone, 0;
        RETURN;
    END IF;

    UPDATE auth_factors SET revoked_at = p_now, secret_payload = NULL WHERE id = v_factor.id;

    IF p_challenge_id IS NOT NULL THEN
        UPDATE auth_challenges SET used_at = p_now WHERE id = p_challenge_id;
        UPDATE auth_challenges
        SET revoked_at = p_now
        WHERE user_id = p_user_id AND kind = v_ch.kind AND id <> p_challenge_id AND used_at IS NULL AND revoked_at IS NULL;
    END IF;

    SELECT u.auth_version INTO v_auth_version FROM users u WHERE u.id = p_user_id AND u.status = 'active';
    IF NOT FOUND THEN
        RETURN QUERY SELECT 'forbidden'::text, NULL::uuid, NULL::timestamp with time zone, NULL::timestamp with time zone, 0;
        RETURN;
    END IF;

    IF p_old_session_id IS NOT NULL THEN
        UPDATE sessions SET revoked_at = p_now WHERE id = p_old_session_id AND user_id = p_user_id AND revoked_at IS NULL;
    END IF;

    v_expires := CASE WHEN p_audience = 'patient' THEN p_now + interval '12 hours' ELSE p_now + interval '8 hours' END;
    INSERT INTO sessions (user_id, token_digest, auth_version, audience, device_label, csrf_digest, mfa_at, last_seen_at, expires_at)
    VALUES (p_user_id, p_new_token_digest, v_auth_version, p_audience, p_device_label, p_new_csrf_digest, p_now, p_now, v_expires)
    RETURNING id INTO v_new_session_id;

    SELECT count(*)::integer INTO v_remaining
    FROM auth_factors
    WHERE user_id = p_user_id AND kind = 'recovery_code' AND confirmed_at IS NOT NULL AND revoked_at IS NULL;

    RETURN QUERY SELECT 'ok'::text, v_new_session_id, v_expires, p_now, v_remaining;
END
$$;

CREATE FUNCTION identity_remove_my_factor(p_factor_id uuid, p_now timestamp with time zone) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor_id uuid;
    v_updated integer;
BEGIN
    SELECT i.actor_id INTO v_actor_id FROM account_session_identity() i;
    IF NOT FOUND THEN
        RETURN false;
    END IF;
    UPDATE auth_factors
    SET revoked_at = p_now, secret_payload = NULL
    WHERE id = p_factor_id AND user_id = v_actor_id AND revoked_at IS NULL;
    GET DIAGNOSTICS v_updated = ROW_COUNT;
    RETURN v_updated = 1;
END
$$;

CREATE FUNCTION identity_has_confirmed_mfa(p_user_id uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM auth_factors f
        WHERE f.user_id = p_user_id AND f.kind = 'totp'
          AND f.confirmed_at IS NOT NULL AND f.revoked_at IS NULL
    )
$$;

CREATE FUNCTION identity_password_hash_for_self() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT u.password_hash
    FROM users u
    JOIN account_session_identity() i ON i.actor_id = u.id
$$;
