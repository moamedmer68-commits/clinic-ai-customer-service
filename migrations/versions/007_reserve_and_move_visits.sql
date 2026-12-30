-- Feature 009 (APT-02): Single booking authority, atomic moves, holds, replay and outbox.

ALTER TABLE pricing
    ADD CONSTRAINT booking_pricing_scope_key UNIQUE (clinic_id, branch_id, id);

ALTER TABLE appointment_slots
    ADD CONSTRAINT booking_slot_scope_key UNIQUE (clinic_id, branch_id, id, doctor_id, service_id);

-- =============================================================================
-- 1. Canonical Feature 009 tables (all forced-RLS, owner-only direct access)
-- =============================================================================

CREATE TABLE clinic_patients (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    patient_id uuid NOT NULL REFERENCES patients (id),
    local_ref text NOT NULL CHECK (length(btrim(local_ref)) BETWEEN 1 AND 64),
    display_name text NOT NULL CHECK (length(btrim(display_name)) BETWEEN 1 AND 160),
    phone text CHECK (phone IS NULL OR length(btrim(phone)) BETWEEN 4 AND 32),
    status text NOT NULL DEFAULT 'provisional' CHECK (status IN ('provisional', 'verified', 'archived')),
    first_seen timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (clinic_id, patient_id),
    UNIQUE (clinic_id, local_ref),
    UNIQUE (clinic_id, id, patient_id)
);
CREATE INDEX ix_clinic_patients_phone ON clinic_patients (clinic_id, phone) WHERE phone IS NOT NULL;

CREATE TABLE appointments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    slot_id uuid NOT NULL,
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    patient_id uuid NOT NULL REFERENCES patients (id),
    clinic_patient_id uuid NOT NULL,
    service_id uuid NOT NULL REFERENCES services (id),
    pricing_id uuid,
    actor_id uuid REFERENCES users (id),
    public_reference text NOT NULL UNIQUE CHECK (public_reference ~ '^CD-[A-Z0-9]{10}$'),
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL,
    busy_from timestamptz NOT NULL,
    busy_until timestamptz NOT NULL,
    tz text NOT NULL CHECK (tz = 'Africa/Cairo'),
    amount_minor bigint CHECK (amount_minor IS NULL OR amount_minor >= 0),
    currency char(3) CHECK (currency IS NULL OR (length(currency) = 3 AND currency = upper(currency))),
    policy_version integer NOT NULL CHECK (policy_version > 0),
    source text NOT NULL CHECK (source IN ('online', 'phone', 'walk_in', 'assisted')),
    status text NOT NULL CHECK (status IN (
        'held', 'confirmed', 'checked_in', 'in_service',
        'completed', 'cancelled', 'expired', 'no_show', 'rescheduled'
    )),
    hold_expires_at timestamptz,
    previous_id uuid,
    price_version integer CHECK (price_version IS NULL OR price_version > 0),
    quote_expires_at timestamptz,
    CHECK (busy_from <= starts_at AND starts_at < ends_at AND ends_at <= busy_until),
    CHECK ((status = 'held' AND hold_expires_at IS NOT NULL) OR (status <> 'held' AND hold_expires_at IS NULL)),
    CHECK (previous_id IS NULL OR previous_id <> id),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, slot_id, doctor_id, service_id)
        REFERENCES appointment_slots (clinic_id, branch_id, id, doctor_id, service_id),
    FOREIGN KEY (clinic_id, clinic_patient_id, patient_id)
        REFERENCES clinic_patients (clinic_id, id, patient_id),
    FOREIGN KEY (clinic_id, branch_id, pricing_id)
        REFERENCES pricing (clinic_id, branch_id, id),
    UNIQUE (clinic_id, branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, previous_id)
        REFERENCES appointments (clinic_id, branch_id, id),
    CONSTRAINT ex_appointments_doctor_busy EXCLUDE USING gist (
        doctor_id WITH =,
        tstzrange(busy_from, busy_until, '[)') WITH &&
    ) WHERE (status IN ('held', 'confirmed', 'checked_in', 'in_service'))
);
CREATE UNIQUE INDEX uq_appointments_previous_id ON appointments (previous_id) WHERE previous_id IS NOT NULL;
CREATE UNIQUE INDEX uq_appointments_blocking_slot ON appointments (slot_id)
    WHERE status IN ('held', 'confirmed', 'checked_in', 'in_service');
CREATE INDEX ix_appointments_patient_starts ON appointments (patient_id, starts_at);
CREATE INDEX ix_appointments_branch_starts_status ON appointments (branch_id, starts_at, status);
CREATE INDEX ix_appointments_held_expiry ON appointments (status, hold_expires_at) WHERE status = 'held';

CREATE TABLE appointment_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    appointment_id uuid NOT NULL,
    sequence integer NOT NULL CHECK (sequence > 0),
    from_status text CHECK (from_status IS NULL OR from_status IN (
        'held', 'confirmed', 'checked_in', 'in_service',
        'completed', 'cancelled', 'expired', 'no_show', 'rescheduled'
    )),
    to_status text NOT NULL CHECK (to_status IN (
        'held', 'confirmed', 'checked_in', 'in_service',
        'completed', 'cancelled', 'expired', 'no_show', 'rescheduled'
    )),
    actor_id uuid REFERENCES users (id),
    reason_code text NOT NULL CHECK (reason_code ~ '^[a-z][a-z0-9_]{1,63}$'),
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    FOREIGN KEY (clinic_id, branch_id, appointment_id)
        REFERENCES appointments (clinic_id, branch_id, id),
    UNIQUE (appointment_id, sequence)
);
CREATE INDEX ix_appointment_history_request ON appointment_history (request_id);

CREATE TRIGGER append_only_appointment_history BEFORE UPDATE OR DELETE ON appointment_history
FOR EACH ROW EXECUTE FUNCTION protect_audit();
CREATE TRIGGER append_only_appointment_history_truncate BEFORE TRUNCATE ON appointment_history
FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

CREATE TABLE idempotency_keys (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    actor_id uuid NOT NULL REFERENCES users (id),
    operation text NOT NULL CHECK (operation IN (
        'booking_create', 'booking_hold', 'booking_confirm',
        'booking_cancel', 'booking_reschedule', 'booking_patient_register'
    )),
    key_digest text NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    request_digest text NOT NULL CHECK (request_digest ~ '^[0-9a-f]{64}$'),
    resource_id uuid,
    status_code integer CHECK (status_code IS NULL OR status_code BETWEEN 200 AND 599),
    result jsonb,
    expires_at timestamptz NOT NULL,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CONSTRAINT uq_idempotency_keys_scope UNIQUE NULLS NOT DISTINCT (clinic_id, actor_id, operation, key_digest)
);
CREATE INDEX ix_idempotency_keys_expires ON idempotency_keys (expires_at);

CREATE TABLE outbox_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    kind text NOT NULL CHECK (kind IN (
        'appointment.held', 'appointment.confirmed', 'appointment.cancelled',
        'appointment.expired', 'appointment.rescheduled'
    )),
    aggregate_id uuid NOT NULL,
    aggregate_version integer NOT NULL CHECK (aggregate_version > 0),
    event_key text NOT NULL CHECK (length(btrim(event_key)) BETWEEN 1 AND 128),
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'ready' CHECK (status IN ('ready', 'leased', 'published', 'dead')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    lease_until timestamptz,
    lease_owner uuid,
    schema_revision integer NOT NULL DEFAULT 1 CHECK (schema_revision > 0),
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CONSTRAINT uq_outbox_events_key UNIQUE NULLS NOT DISTINCT (clinic_id, event_key)
);
CREATE INDEX ix_outbox_events_available ON outbox_events (status, available_at);

-- =============================================================================
-- 2. Extend permissions, role seeding and audit_logs check constraints
-- =============================================================================

ALTER TABLE permissions DROP CONSTRAINT ck_permissions_scoped_operation;
ALTER TABLE permissions ADD CONSTRAINT ck_permissions_scoped_operation CHECK (
    (scope = 'clinic' AND code IN (
        'roster.read', 'team.manage', 'team.elevated', 'directory.manage',
        'booking.manage', 'clinic_patient.register'
    ))
    OR (scope = 'platform' AND code IN ('platform.accounts.read', 'directory.verify', 'directory.suspend'))
);

INSERT INTO permissions (code, scope) VALUES
    ('booking.manage', 'clinic'),
    ('clinic_patient.register', 'clinic');

CREATE OR REPLACE FUNCTION workplace_seed_role_permissions() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    INSERT INTO role_permissions (role_id, permission_id, valid_from)
    SELECT NEW.id, p.id, statement_timestamp()
    FROM permissions p
    WHERE (NEW.code IN ('clinic_owner', 'clinic_manager')
            AND p.code IN ('team.manage', 'directory.manage', 'booking.manage', 'clinic_patient.register'))
       OR (NEW.code = 'clinic_owner' AND p.code = 'team.elevated')
       OR (NEW.code = 'receptionist' AND p.code IN ('booking.manage', 'clinic_patient.register'))
       OR (NEW.code = 'doctor' AND p.code = 'booking.manage')
       OR (NEW.code = 'platform_super_admin' AND p.code IN ('platform.accounts.read', 'directory.verify', 'directory.suspend'));
    RETURN NEW;
END
$$;

INSERT INTO role_permissions (role_id, permission_id, valid_from)
SELECT r.id, p.id, statement_timestamp()
FROM roles r CROSS JOIN permissions p
WHERE (
    (r.code IN ('clinic_owner', 'clinic_manager', 'receptionist') AND p.code IN ('booking.manage', 'clinic_patient.register'))
    OR (r.code = 'doctor' AND p.code = 'booking.manage')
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

-- =============================================================================
-- 3. Internal helpers: locking, authority, terms, receipt formatting & expiry
-- =============================================================================

CREATE FUNCTION booking_next_reference() RETURNS text
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT 'CD-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10))
$$;

CREATE FUNCTION booking_audit_allow(
    p_actor uuid, p_clinic uuid, p_branch uuid, p_action text,
    p_resource_type text, p_resource_id uuid, p_request text
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (p_actor, p_clinic, p_branch, p_request, p_action, p_resource_type, p_resource_id, 'allow', 'authorized')
$$;

CREATE FUNCTION booking_record_denial(p_action text, p_reason text, p_request text)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'booking_create', 'booking_hold', 'booking_confirm', 'booking_cancel',
        'booking_reschedule', 'booking_read', 'booking_lookup',
        'booking_patient_register', 'booking_expire'
    ) THEN p_action ELSE 'booking_read' END;
    v_reason text := CASE WHEN p_reason IN (
        'unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable',
        'forbidden', 'conflict', 'expired', 'stale_revision', 'throttled', 'mfa_required', 'pending_review'
    ) THEN p_reason ELSE 'validation_error' END;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    INSERT INTO audit_logs (actor_id, request_id, action, resource_type, result, reason_code)
    VALUES (v_actor, p_request, v_action, 'appointment', 'deny', v_reason);
END
$$;

CREATE FUNCTION booking_staff_is_branch_member(p_actor uuid, p_clinic uuid, p_branch uuid)
RETURNS boolean
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM user_roles g
        JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
          AND m.status = 'active'
        JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
        WHERE g.user_id = p_actor AND g.clinic_id = p_clinic AND g.revoked_at IS NULL
          AND (g.branch_id IS NULL OR g.branch_id = p_branch)
    )
$$;

CREATE FUNCTION booking_staff_is_broad_manager_or_desk(p_actor uuid, p_clinic uuid, p_branch uuid)
RETURNS boolean
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM user_roles g
        JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
          AND m.status = 'active'
        JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
          AND r.code IN ('clinic_owner', 'clinic_manager', 'receptionist')
        WHERE g.user_id = p_actor AND g.clinic_id = p_clinic AND g.revoked_at IS NULL
          AND (g.branch_id IS NULL OR g.branch_id = p_branch)
    )
$$;

CREATE FUNCTION booking_staff_can_access_doctor(p_actor uuid, p_clinic uuid, p_branch uuid, p_doctor uuid)
RETURNS boolean
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF NOT workplace_has_permission(p_actor, p_clinic, p_branch, 'booking.manage') THEN
        RETURN false;
    END IF;
    IF booking_staff_is_broad_manager_or_desk(p_actor, p_clinic, p_branch) THEN
        RETURN true;
    END IF;
    RETURN EXISTS (
        SELECT FROM doctor_branches a
        JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (a.clinic_id, a.user_id, a.membership_id)
          AND m.status = 'active'
        JOIN user_roles g ON (g.clinic_id, g.user_id, g.membership_id, g.branch_id) = (a.clinic_id, a.user_id, a.membership_id, a.branch_id)
          AND g.revoked_at IS NULL
        JOIN roles r ON r.id = g.role_id AND r.code = 'doctor' AND r.scope = 'clinic' AND r.enabled
        WHERE (a.clinic_id, a.branch_id, a.user_id, a.doctor_id) = (p_clinic, p_branch, p_actor, p_doctor)
          AND a.status = 'active'
    );
END
$$;

CREATE FUNCTION booking_resolve_session()
RETURNS TABLE(actor_id uuid, audience text, own_patient_id uuid)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_patient uuid;
BEGIN
    SELECT i.actor_id, i.audience INTO v_actor, v_audience
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE i.audience IN ('patient', 'staff')
      AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience = 'patient' THEN
        SELECT p.id INTO v_patient FROM patients p WHERE p.user_id = v_actor AND p.status = 'active';
        IF v_patient IS NULL THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    END IF;
    RETURN QUERY SELECT v_actor, v_audience, v_patient;
END
$$;

CREATE FUNCTION booking_expire_stale_holds(
    p_doctor uuid, p_caller_clinic uuid, p_allow_foreign boolean, p_request text
) RETURNS integer
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_now timestamptz := clock_timestamp();
    v_row appointments%ROWTYPE;
    v_seq integer;
    v_count integer := 0;
BEGIN
    FOR v_row IN
        SELECT * FROM appointments a
        WHERE a.doctor_id = p_doctor
          AND a.status = 'held'
          AND a.hold_expires_at <= v_now
        ORDER BY a.id
        FOR UPDATE
    LOOP
        IF v_row.clinic_id <> p_caller_clinic AND NOT p_allow_foreign THEN
            RAISE EXCEPTION 'unavailable';
        END IF;
        UPDATE appointments
        SET status = 'expired',
            hold_expires_at = NULL,
            version = version + 1,
            updated_at = v_now
        WHERE id = v_row.id
        RETURNING * INTO v_row;

        SELECT coalesce(max(sequence), 0) + 1 INTO v_seq
        FROM appointment_history WHERE appointment_id = v_row.id;

        INSERT INTO appointment_history (
            clinic_id, branch_id, appointment_id, sequence,
            from_status, to_status, actor_id, reason_code, request_id
        ) VALUES (
            v_row.clinic_id, v_row.branch_id, v_row.id, v_seq,
            'held', 'expired', NULL, 'hold_expired', p_request
        );

        INSERT INTO outbox_events (
            clinic_id, branch_id, kind, aggregate_id, aggregate_version,
            event_key, payload, request_id
        ) VALUES (
            v_row.clinic_id, v_row.branch_id, 'appointment.expired', v_row.id, v_row.version,
            'appointment.expired:' || v_row.id || ':' || v_row.version,
            jsonb_build_object('appointment_id', v_row.id, 'status', 'expired', 'version', v_row.version),
            p_request
        );
        v_count := v_count + 1;
    END LOOP;
    RETURN v_count;
END
$$;

CREATE FUNCTION booking_slot_terms(p_clinic uuid, p_branch uuid, p_slot uuid)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_now timestamptz := clock_timestamp();
    v_visible jsonb;
    v_branch_obj jsonb;
    v_doc_obj jsonb;
    v_svc_obj jsonb;
    v_slot appointment_slots%ROWTYPE;
    v_assign doctor_branches%ROWTYPE;
    v_price pricing%ROWTYPE;
    v_slot_day date;
BEGIN
    BEGIN
        v_visible := directory_public_preview(p_clinic, 'en-EG', v_now);
    EXCEPTION WHEN raise_exception THEN
        RETURN NULL;
    END;

    SELECT * INTO v_slot FROM appointment_slots
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_slot) AND status = 'open';
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF v_slot.starts_at <= v_now THEN RETURN NULL; END IF;
    v_slot_day := (v_slot.starts_at AT TIME ZONE 'Africa/Cairo')::date;
    IF v_slot_day >= (v_now AT TIME ZONE 'Africa/Cairo')::date + 60 THEN RETURN NULL; END IF;

    SELECT b INTO v_branch_obj
    FROM jsonb_array_elements(v_visible->'branches') b
    WHERE (b->>'id')::uuid = p_branch;
    IF v_branch_obj IS NULL THEN RETURN NULL; END IF;

    SELECT d, s INTO v_doc_obj, v_svc_obj
    FROM jsonb_array_elements(v_branch_obj->'doctors') d
    CROSS JOIN LATERAL jsonb_array_elements(d->'services') s
    WHERE (d->>'doctor_id')::uuid = v_slot.doctor_id
      AND (s->>'service_id')::uuid = v_slot.service_id;
    IF v_svc_obj IS NULL THEN RETURN NULL; END IF;

    SELECT * INTO v_assign FROM doctor_branches
    WHERE id = v_slot.doctor_branch_id AND status = 'active'
      AND active_from <= v_slot_day AND (active_until IS NULL OR v_slot_day < active_until);
    IF NOT FOUND THEN RETURN NULL; END IF;

    SELECT * INTO v_price FROM pricing
    WHERE service_id = v_slot.service_id AND (clinic_id, branch_id) = (p_clinic, p_branch)
      AND valid_from <= v_slot.starts_at
      AND (valid_until IS NULL OR valid_until > v_slot.starts_at)
    ORDER BY valid_from DESC LIMIT 1;
    IF NOT FOUND THEN RETURN NULL; END IF;

    IF EXISTS (
        SELECT FROM schedule_exceptions ex
        WHERE ex.branch_id = p_branch AND ex.kind IN ('closure', 'emergency')
          AND ex.reopened_at IS NULL
          AND (ex.doctor_branch_id IS NULL OR ex.doctor_branch_id = v_assign.id)
          AND tstzrange(ex.starts_at, ex.ends_at, '[)') && tstzrange(v_slot.busy_from, v_slot.busy_until, '[)')
    ) THEN RETURN NULL; END IF;

    RETURN jsonb_build_object(
        'slot_id', v_slot.id,
        'slot_version', v_slot.schedule_revision,
        'doctor_id', v_slot.doctor_id,
        'service_id', v_slot.service_id,
        'starts_at', to_char(v_slot.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'ends_at', to_char(v_slot.ends_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'busy_from', to_char(v_slot.busy_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'busy_until', to_char(v_slot.busy_until AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'tz', v_slot.tz,
        'pricing_id', v_price.id,
        'price_version', v_price.version,
        'amount_minor', v_price.amount_minor,
        'currency', trim(v_price.currency),
        'policy_version', (v_visible->>'policy_version')::int,
        'clinic_labels', v_visible->'labels',
        'branch_labels', v_branch_obj->'labels',
        'doctor_labels', v_doc_obj->'labels',
        'service_labels', v_svc_obj->'labels'
    );
END
$$;

CREATE FUNCTION booking_permitted_actions(p_appt appointments)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_now timestamptz := clock_timestamp();
    v_actions text[] := ARRAY[]::text[];
BEGIN
    IF p_appt.status = 'held' AND p_appt.hold_expires_at > v_now AND p_appt.starts_at > v_now THEN
        v_actions := ARRAY['confirm', 'cancel'];
    ELSIF p_appt.status = 'confirmed' AND p_appt.starts_at > v_now THEN
        v_actions := ARRAY['reschedule', 'cancel'];
    END IF;
    RETURN to_jsonb(v_actions);
END
$$;

CREATE FUNCTION booking_format_receipt(p_appt appointments)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_clinic clinics%ROWTYPE;
    v_branch branches%ROWTYPE;
    v_doc doctors%ROWTYPE;
    v_svc services%ROWTYPE;
    v_cp clinic_patients%ROWTYPE;
    v_successor uuid;
    v_history jsonb;
BEGIN
    SELECT * INTO v_clinic FROM clinics WHERE id = p_appt.clinic_id;
    SELECT * INTO v_branch FROM branches WHERE id = p_appt.branch_id;
    SELECT * INTO v_doc FROM doctors WHERE id = p_appt.doctor_id;
    SELECT * INTO v_svc FROM services WHERE id = p_appt.service_id;
    SELECT * INTO v_cp FROM clinic_patients WHERE id = p_appt.clinic_patient_id;
    SELECT a.id INTO v_successor FROM appointments a WHERE a.previous_id = p_appt.id;
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'sequence', h.sequence,
        'from_status', h.from_status,
        'to_status', h.to_status,
        'reason_code', h.reason_code,
        'at', to_char(h.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY h.sequence), '[]'::jsonb) INTO v_history
    FROM appointment_history h WHERE h.appointment_id = p_appt.id;

    RETURN jsonb_build_object(
        'id', p_appt.id,
        'version', p_appt.version,
        'status', p_appt.status,
        'public_reference', p_appt.public_reference,
        'clinic_id', p_appt.clinic_id,
        'branch_id', p_appt.branch_id,
        'slot_id', p_appt.slot_id,
        'doctor_id', p_appt.doctor_id,
        'service_id', p_appt.service_id,
        'patient_id', p_appt.patient_id,
        'clinic_patient_id', p_appt.clinic_patient_id,
        'patient_name', v_cp.display_name,
        'starts_at', to_char(p_appt.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'ends_at', to_char(p_appt.ends_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'tz', p_appt.tz,
        'pricing_id', p_appt.pricing_id,
        'price_version', p_appt.price_version,
        'amount_minor', p_appt.amount_minor,
        'currency', trim(coalesce(p_appt.currency, 'EGP')),
        'policy_version', p_appt.policy_version,
        'current_clinic_policy_version', v_clinic.policy_version,
        'source', p_appt.source,
        'hold_expires_at', CASE WHEN p_appt.hold_expires_at IS NOT NULL
            THEN to_char(p_appt.hold_expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'previous_id', p_appt.previous_id,
        'successor_id', v_successor,
        'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
        'branch_labels', jsonb_build_object('ar', v_branch.name_ar, 'en', v_branch.name_en),
        'doctor_labels', jsonb_build_object('ar', v_doc.name_ar, 'en', v_doc.name_en),
        'service_labels', v_svc.labels,
        'permitted_actions', booking_permitted_actions(p_appt),
        'history', v_history
    );
END
$$;

CREATE FUNCTION booking_terms_match(p_terms jsonb, p_input jsonb)
RETURNS boolean
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT (p_terms->>'slot_version')::int = (p_input->>'expected_slot_version')::int
       AND (p_terms->>'doctor_id')::uuid = (p_input->>'doctor_id')::uuid
       AND (p_terms->>'service_id')::uuid = (p_input->>'service_id')::uuid
       AND (p_terms->>'starts_at')::timestamptz = (p_input->>'expected_starts_at')::timestamptz
       AND (p_terms->>'pricing_id')::uuid = (p_input->>'expected_pricing_id')::uuid
       AND (p_terms->>'price_version')::int = (p_input->>'expected_price_version')::int
       AND (p_terms->>'amount_minor')::bigint = (p_input->>'expected_amount_minor')::bigint
       AND upper(trim(p_terms->>'currency')) = upper(trim(p_input->>'expected_currency'))
       AND (p_terms->>'policy_version')::int = (p_input->>'expected_policy_version')::int
$$;

CREATE FUNCTION booking_idempotency_replay(
    p_clinic uuid, p_actor uuid, p_operation text, p_key_digest text, p_request_digest text
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_key idempotency_keys%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_receipt jsonb;
BEGIN
    SELECT * INTO v_key FROM idempotency_keys
    WHERE clinic_id IS NOT DISTINCT FROM p_clinic
      AND actor_id = p_actor
      AND operation = p_operation
      AND key_digest = p_key_digest
      AND expires_at > clock_timestamp()
    FOR UPDATE;
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;
    IF v_key.request_digest <> p_request_digest THEN
        RAISE EXCEPTION 'idempotency_mismatch';
    END IF;
    v_receipt := v_key.result;
    IF v_key.resource_id IS NOT NULL AND p_operation <> 'booking_patient_register' THEN
        SELECT * INTO v_appt FROM appointments WHERE id = v_key.resource_id;
        IF FOUND THEN
            v_receipt := v_receipt || jsonb_build_object(
                'current_status', v_appt.status,
                'current_version', v_appt.version,
                'permitted_actions', booking_permitted_actions(v_appt),
                'replayed', true
            );
        END IF;
    END IF;
    RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'receipt', v_receipt);
END
$$;

-- =============================================================================
-- 4. Public security-definer booking operations (runtime role only)
-- =============================================================================

CREATE FUNCTION booking_register_clinic_patient(
    p_clinic uuid, p_branch uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_replay jsonb;
    v_patient_id uuid;
    v_cp clinic_patients%ROWTYPE;
    v_local_ref text := coalesce(nullif(btrim(p_input->>'local_ref'), ''), 'CP-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8)));
    v_result jsonb;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();
    IF v_sess.audience <> 'staff' THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF NOT EXISTS (
        SELECT FROM branches b JOIN clinics c ON c.id = b.clinic_id AND c.status = 'active'
        WHERE (b.clinic_id, b.id) = (p_clinic, p_branch) AND b.status = 'active'
    ) THEN RAISE EXCEPTION 'not_found'; END IF;
    IF NOT booking_staff_is_branch_member(v_sess.actor_id, p_clinic, p_branch) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF NOT workplace_has_permission(v_sess.actor_id, p_clinic, p_branch, 'clinic_patient.register') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    v_replay := booking_idempotency_replay(
        p_clinic, v_sess.actor_id, 'booking_patient_register',
        p_input->>'key_digest', p_input->>'request_digest'
    );
    IF v_replay IS NOT NULL THEN
        PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_patient_register', 'clinic_patient', (v_replay->'receipt'->>'id')::uuid, p_request);
        RETURN v_replay;
    END IF;

    INSERT INTO patients (display_name, birth_date, status, origin_clinic_id)
    VALUES (
        btrim(p_input->>'display_name'),
        NULLIF(p_input->>'birth_date', '')::date,
        'provisional',
        p_clinic
    ) RETURNING id INTO v_patient_id;

    INSERT INTO clinic_patients (clinic_id, patient_id, local_ref, display_name, phone, status)
    VALUES (
        p_clinic, v_patient_id, v_local_ref,
        btrim(p_input->>'display_name'),
        NULLIF(btrim(p_input->>'phone'), ''),
        'provisional'
    ) RETURNING * INTO v_cp;

    v_result := jsonb_build_object(
        'id', v_cp.id,
        'clinic_id', v_cp.clinic_id,
        'patient_id', v_cp.patient_id,
        'local_ref', v_cp.local_ref,
        'display_name', v_cp.display_name,
        'status', v_cp.status
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_sess.actor_id, 'booking_patient_register',
        p_input->>'key_digest', p_input->>'request_digest',
        v_cp.id, 201, v_result, clock_timestamp() + interval '48 hours'
    );
    PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_patient_register', 'clinic_patient', v_cp.id, p_request);
    RETURN jsonb_build_object('replayed', false, 'status_code', 201, 'receipt', v_result);
END
$$;

CREATE FUNCTION booking_create_or_hold(
    p_clinic uuid, p_branch uuid, p_mode text, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_op text := CASE WHEN p_mode = 'hold' THEN 'booking_hold' ELSE 'booking_create' END;
    v_replay jsonb;
    v_slot_id uuid := (p_input->>'slot_id')::uuid;
    v_doctor_id uuid := (p_input->>'doctor_id')::uuid;
    v_source text := p_input->>'source';
    v_allow_foreign boolean := coalesce((p_input->>'allow_foreign_cleanup')::boolean, true);
    v_slot appointment_slots%ROWTYPE;
    v_terms jsonb;
    v_patient_id uuid;
    v_clinic_patient_id uuid;
    v_user_name text;
    v_now timestamptz;
    v_hold_until timestamptz;
    v_appt appointments%ROWTYPE;
    v_receipt jsonb;
BEGIN
    IF p_mode NOT IN ('confirm', 'hold') THEN RAISE EXCEPTION 'validation_error'; END IF;
    SELECT * INTO v_sess FROM booking_resolve_session();

    -- 1. Pre-lock authorization check (deriving scope from session).
    IF v_sess.audience = 'patient' THEN
        IF v_source NOT IN ('online', 'assisted') THEN RAISE EXCEPTION 'forbidden'; END IF;
        IF NULLIF(p_input->>'clinic_patient_id', '') IS NOT NULL THEN RAISE EXCEPTION 'forbidden'; END IF;
    ELSE
        IF NOT booking_staff_is_branch_member(v_sess.actor_id, p_clinic, p_branch) THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_doctor_id) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        IF NULLIF(p_input->>'clinic_patient_id', '') IS NULL THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
    END IF;

    -- 2. Scoped idempotency replay check before taking doctor lock.
    v_replay := booking_idempotency_replay(
        p_clinic, v_sess.actor_id, v_op,
        p_input->>'key_digest', p_input->>'request_digest'
    );
    IF v_replay IS NOT NULL THEN
        PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, v_op, 'appointment', (v_replay->'receipt'->>'id')::uuid, p_request);
        RETURN v_replay;
    END IF;

    -- 3. Lock order: global doctor advisory lock (namespace 805 shared with Feature 008), then slot.
    PERFORM pg_advisory_xact_lock(hashtextextended(v_doctor_id::text, 805));

    -- Recheck replay inside lock in case a concurrent duplicate key committed while waiting.
    v_replay := booking_idempotency_replay(
        p_clinic, v_sess.actor_id, v_op,
        p_input->>'key_digest', p_input->>'request_digest'
    );
    IF v_replay IS NOT NULL THEN
        PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, v_op, 'appointment', (v_replay->'receipt'->>'id')::uuid, p_request);
        RETURN v_replay;
    END IF;

    -- Recheck authority after waiting on lock!
    IF v_sess.audience = 'staff' THEN
        IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_doctor_id) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
    END IF;

    SELECT * INTO v_slot FROM appointment_slots
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, v_slot_id)
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_slot.doctor_id <> v_doctor_id THEN RAISE EXCEPTION 'conflict'; END IF;

    -- 4. Expire stale holds on this doctor using current DB wall clock after waits.
    PERFORM booking_expire_stale_holds(v_doctor_id, p_clinic, v_allow_foreign, p_request);

    -- 5. Recheck directory/schedule/pricing terms under lock.
    v_terms := booking_slot_terms(p_clinic, p_branch, v_slot_id);
    IF v_terms IS NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    IF NOT booking_terms_match(v_terms, p_input) THEN
        PERFORM booking_record_denial(v_op, 'conflict', p_request);
        RETURN jsonb_build_object('outcome', 'terms_changed', 'current_terms', v_terms);
    END IF;

    -- 6. Resolve patient and clinic_patient within clinic scope.
    IF v_sess.audience = 'patient' THEN
        v_patient_id := v_sess.own_patient_id;
        SELECT display_name INTO v_user_name FROM patients WHERE id = v_patient_id;
        INSERT INTO clinic_patients (clinic_id, patient_id, local_ref, display_name, status)
        VALUES (
            p_clinic, v_patient_id,
            'PAT-' || upper(substr(replace(v_patient_id::text, '-', ''), 1, 10)),
            v_user_name, 'verified'
        )
        ON CONFLICT (clinic_id, patient_id)
        DO UPDATE SET status = 'verified', updated_at = clock_timestamp()
        RETURNING id INTO v_clinic_patient_id;
    ELSE
        SELECT cp.id, cp.patient_id INTO v_clinic_patient_id, v_patient_id
        FROM clinic_patients cp
        JOIN patients p ON p.id = cp.patient_id AND p.status IN ('active', 'provisional')
        WHERE cp.clinic_id = p_clinic AND cp.id = (p_input->>'clinic_patient_id')::uuid
          AND cp.status IN ('provisional', 'verified');
        IF v_clinic_patient_id IS NULL THEN
            RAISE EXCEPTION 'not_found';
        END IF;
    END IF;

    -- 7. Check capacity (both real appointments & Feature 008 synthetic commitments) + GiST exclusion.
    IF EXISTS (
        SELECT FROM schedule_fixture_commitments f
        JOIN doctor_branches fa ON fa.id = f.assignment_id
        WHERE fa.doctor_id = v_doctor_id
          AND f.status IN ('held', 'confirmed', 'checked_in', 'in_service')
          AND tstzrange(f.busy_from, f.busy_until, '[)') && tstzrange(v_slot.busy_from, v_slot.busy_until, '[)')
    ) THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    v_now := clock_timestamp();
    v_hold_until := CASE WHEN p_mode = 'hold' THEN LEAST(v_now + interval '5 minutes', v_slot.starts_at) END;
    IF p_mode = 'hold' AND v_hold_until <= v_now THEN
        RAISE EXCEPTION 'expired';
    END IF;

    BEGIN
        INSERT INTO appointments (
            clinic_id, branch_id, slot_id, doctor_id, patient_id, clinic_patient_id,
            service_id, pricing_id, actor_id, public_reference,
            starts_at, ends_at, busy_from, busy_until, tz,
            amount_minor, currency, policy_version, price_version, quote_expires_at,
            source, status, hold_expires_at
        ) VALUES (
            p_clinic, p_branch, v_slot.id, v_slot.doctor_id, v_patient_id, v_clinic_patient_id,
            v_slot.service_id, (v_terms->>'pricing_id')::uuid, v_sess.actor_id, booking_next_reference(),
            v_slot.starts_at, v_slot.ends_at, v_slot.busy_from, v_slot.busy_until, v_slot.tz,
            (v_terms->>'amount_minor')::bigint, v_terms->>'currency',
            (v_terms->>'policy_version')::int, (v_terms->>'price_version')::int,
            v_hold_until,
            v_source, CASE WHEN p_mode = 'hold' THEN 'held' ELSE 'confirmed' END, v_hold_until
        ) RETURNING * INTO v_appt;
    EXCEPTION WHEN exclusion_violation OR unique_violation THEN
        RAISE EXCEPTION 'conflict';
    END;

    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        p_clinic, p_branch, v_appt.id, 1,
        NULL, v_appt.status, v_sess.actor_id,
        CASE WHEN p_mode = 'hold' THEN 'hold_created' ELSE 'booking_confirmed' END,
        p_request
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, request_id
    ) VALUES (
        p_clinic, p_branch,
        CASE WHEN p_mode = 'hold' THEN 'appointment.held' ELSE 'appointment.confirmed' END,
        v_appt.id, v_appt.version,
        CASE WHEN p_mode = 'hold' THEN 'appointment.held:' ELSE 'appointment.confirmed:' END || v_appt.id,
        jsonb_build_object(
            'appointment_id', v_appt.id, 'public_reference', v_appt.public_reference,
            'status', v_appt.status, 'version', v_appt.version
        ),
        p_request
    );

    v_receipt := booking_format_receipt(v_appt);

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_sess.actor_id, v_op,
        p_input->>'key_digest', p_input->>'request_digest',
        v_appt.id, 201, v_receipt, clock_timestamp() + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, v_op, 'appointment', v_appt.id, p_request);
    RETURN jsonb_build_object('replayed', false, 'status_code', 201, 'receipt', v_receipt);
END
$$;

CREATE FUNCTION booking_confirm_hold(
    p_clinic uuid, p_branch uuid, p_appointment uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_replay jsonb;
    v_appt appointments%ROWTYPE;
    v_terms jsonb;
    v_now timestamptz;
    v_seq integer;
    v_receipt jsonb;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();

    -- Replay check first (after verifying caller still owns or can manage appointment).
    v_replay := booking_idempotency_replay(
        p_clinic, v_sess.actor_id, 'booking_confirm',
        p_input->>'key_digest', p_input->>'request_digest'
    );
    SELECT * INTO v_appt FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF v_sess.audience = 'patient' THEN
        IF v_appt.patient_id <> v_sess.own_patient_id THEN RAISE EXCEPTION 'not_found'; END IF;
    ELSE
        IF NOT booking_staff_is_branch_member(v_sess.actor_id, p_clinic, p_branch) THEN RAISE EXCEPTION 'not_found'; END IF;
        IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_appt.doctor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
    END IF;

    IF v_replay IS NOT NULL THEN
        PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_confirm', 'appointment', p_appointment, p_request);
        RETURN v_replay;
    END IF;

    -- Lock doctor -> slot -> appointment in deterministic order.
    PERFORM pg_advisory_xact_lock(hashtextextended(v_appt.doctor_id::text, 805));
    PERFORM FROM appointment_slots WHERE id = v_appt.slot_id FOR UPDATE;
    SELECT * INTO v_appt FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment)
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    -- Recheck authority under lock!
    IF v_sess.audience = 'staff' AND NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_appt.doctor_id) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    v_now := clock_timestamp();

    -- If already expired or deadline reached/passed at confirmation wall clock, persist expiry & return 410 with fresh terms!
    IF v_appt.status = 'expired' THEN
        v_terms := booking_slot_terms(p_clinic, p_branch, v_appt.slot_id);
        PERFORM booking_record_denial('booking_confirm', 'expired', p_request);
        RETURN jsonb_build_object('outcome', 'expired', 'current_terms', v_terms);
    END IF;
    IF v_appt.status = 'held' AND v_appt.hold_expires_at <= v_now THEN
        UPDATE appointments
        SET status = 'expired', hold_expires_at = NULL, version = version + 1, updated_at = v_now
        WHERE id = v_appt.id RETURNING * INTO v_appt;

        SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM appointment_history WHERE appointment_id = v_appt.id;
        INSERT INTO appointment_history (
            clinic_id, branch_id, appointment_id, sequence,
            from_status, to_status, actor_id, reason_code, request_id
        ) VALUES (
            p_clinic, p_branch, v_appt.id, v_seq,
            'held', 'expired', v_sess.actor_id, 'hold_expired', p_request
        );
        INSERT INTO outbox_events (
            clinic_id, branch_id, kind, aggregate_id, aggregate_version,
            event_key, payload, request_id
        ) VALUES (
            p_clinic, p_branch, 'appointment.expired', v_appt.id, v_appt.version,
            'appointment.expired:' || v_appt.id || ':' || v_appt.version,
            jsonb_build_object('appointment_id', v_appt.id, 'status', 'expired', 'version', v_appt.version),
            p_request
        );
        v_terms := booking_slot_terms(p_clinic, p_branch, v_appt.slot_id);
        PERFORM booking_record_denial('booking_confirm', 'expired', p_request);
        RETURN jsonb_build_object('outcome', 'expired', 'current_terms', v_terms);
    END IF;

    IF v_appt.version IS DISTINCT FROM (p_input->>'revision')::int THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_appt.status <> 'held' THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    v_terms := booking_slot_terms(p_clinic, p_branch, v_appt.slot_id);
    IF v_terms IS NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    IF NOT booking_terms_match(v_terms, p_input) THEN
        PERFORM booking_record_denial('booking_confirm', 'conflict', p_request);
        RETURN jsonb_build_object('outcome', 'terms_changed', 'current_terms', v_terms);
    END IF;

    UPDATE appointments
    SET status = 'confirmed',
        hold_expires_at = NULL,
        pricing_id = (v_terms->>'pricing_id')::uuid,
        price_version = (v_terms->>'price_version')::int,
        amount_minor = (v_terms->>'amount_minor')::bigint,
        currency = v_terms->>'currency',
        policy_version = (v_terms->>'policy_version')::int,
        version = version + 1,
        updated_at = v_now
    WHERE id = v_appt.id RETURNING * INTO v_appt;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM appointment_history WHERE appointment_id = v_appt.id;
    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        p_clinic, p_branch, v_appt.id, v_seq,
        'held', 'confirmed', v_sess.actor_id, 'hold_confirmed', p_request
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, request_id
    ) VALUES (
        p_clinic, p_branch, 'appointment.confirmed', v_appt.id, v_appt.version,
        'appointment.confirmed:' || v_appt.id,
        jsonb_build_object(
            'appointment_id', v_appt.id, 'public_reference', v_appt.public_reference,
            'status', v_appt.status, 'version', v_appt.version
        ),
        p_request
    );

    v_receipt := booking_format_receipt(v_appt);
    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_sess.actor_id, 'booking_confirm',
        p_input->>'key_digest', p_input->>'request_digest',
        v_appt.id, 200, v_receipt, clock_timestamp() + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_confirm', 'appointment', v_appt.id, p_request);
    RETURN jsonb_build_object('replayed', false, 'status_code', 200, 'receipt', v_receipt);
END
$$;

CREATE FUNCTION booking_cancel(
    p_clinic uuid, p_branch uuid, p_appointment uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_replay jsonb;
    v_appt appointments%ROWTYPE;
    v_clinic clinics%ROWTYPE;
    v_old_status text;
    v_now timestamptz;
    v_seq integer;
    v_receipt jsonb;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();

    SELECT * INTO v_appt FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF v_sess.audience = 'patient' THEN
        IF v_appt.patient_id <> v_sess.own_patient_id THEN RAISE EXCEPTION 'not_found'; END IF;
    ELSE
        IF NOT booking_staff_is_branch_member(v_sess.actor_id, p_clinic, p_branch) THEN RAISE EXCEPTION 'not_found'; END IF;
        IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_appt.doctor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
    END IF;

    v_replay := booking_idempotency_replay(
        p_clinic, v_sess.actor_id, 'booking_cancel',
        p_input->>'key_digest', p_input->>'request_digest'
    );
    IF v_replay IS NOT NULL THEN
        PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_cancel', 'appointment', p_appointment, p_request);
        RETURN v_replay;
    END IF;

    PERFORM pg_advisory_xact_lock(hashtextextended(v_appt.doctor_id::text, 805));
    SELECT * INTO v_appt FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment)
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF v_sess.audience = 'staff' AND NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_appt.doctor_id) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF v_appt.version IS DISTINCT FROM (p_input->>'revision')::int THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    v_now := clock_timestamp();
    IF v_appt.status NOT IN ('held', 'confirmed') OR v_appt.starts_at <= v_now THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic;
    IF (p_input->>'expected_policy_version')::int IS DISTINCT FROM v_clinic.policy_version THEN
        PERFORM booking_record_denial('booking_cancel', 'conflict', p_request);
        RETURN jsonb_build_object(
            'outcome', 'terms_changed',
            'current_terms', jsonb_build_object(
                'appointment_id', v_appt.id,
                'version', v_appt.version,
                'policy_version', v_clinic.policy_version,
                'cancellation_fee_minor', 0,
                'currency', trim(coalesce(v_appt.currency, 'EGP')),
                'free_before_start', true
            )
        );
    END IF;

    v_old_status := v_appt.status;
    UPDATE appointments
    SET status = 'cancelled',
        hold_expires_at = NULL,
        version = version + 1,
        updated_at = v_now
    WHERE id = v_appt.id RETURNING * INTO v_appt;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM appointment_history WHERE appointment_id = v_appt.id;
    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        p_clinic, p_branch, v_appt.id, v_seq,
        v_old_status, 'cancelled', v_sess.actor_id, p_input->>'reason_code', p_request
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, request_id
    ) VALUES (
        p_clinic, p_branch, 'appointment.cancelled', v_appt.id, v_appt.version,
        'appointment.cancelled:' || v_appt.id,
        jsonb_build_object(
            'appointment_id', v_appt.id, 'public_reference', v_appt.public_reference,
            'status', 'cancelled', 'reason_code', p_input->>'reason_code', 'version', v_appt.version
        ),
        p_request
    );

    v_receipt := booking_format_receipt(v_appt);
    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_sess.actor_id, 'booking_cancel',
        p_input->>'key_digest', p_input->>'request_digest',
        v_appt.id, 200, v_receipt, clock_timestamp() + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_cancel', 'appointment', v_appt.id, p_request);
    RETURN jsonb_build_object('replayed', false, 'status_code', 200, 'receipt', v_receipt);
END
$$;

-- Two-step internal functions executed inside ONE PostgreSQL transaction by BookingService.reschedule
-- so a test-only fault injector can force failure between retiring the original and inserting the successor.
CREATE FUNCTION booking_reschedule_retire(
    p_clinic uuid, p_branch uuid, p_appointment uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_replay jsonb;
    v_orig appointments%ROWTYPE;
    v_target_slot_id uuid := (p_input->>'target_slot_id')::uuid;
    v_target_slot appointment_slots%ROWTYPE;
    v_allow_foreign boolean := coalesce((p_input->>'allow_foreign_cleanup')::boolean, true);
    v_terms jsonb;
    v_now timestamptz;
    v_seq integer;
    v_lock_slot uuid;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();

    SELECT * INTO v_orig FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF v_sess.audience = 'patient' THEN
        IF v_orig.patient_id <> v_sess.own_patient_id THEN RAISE EXCEPTION 'not_found'; END IF;
    ELSE
        IF NOT booking_staff_is_branch_member(v_sess.actor_id, p_clinic, p_branch) THEN RAISE EXCEPTION 'not_found'; END IF;
        IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_orig.doctor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
    END IF;

    v_replay := booking_idempotency_replay(
        p_clinic, v_sess.actor_id, 'booking_reschedule',
        p_input->>'key_digest', p_input->>'request_digest'
    );
    IF v_replay IS NOT NULL THEN
        PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_reschedule', 'appointment', p_appointment, p_request);
        RETURN v_replay;
    END IF;

    IF v_target_slot_id = v_orig.slot_id THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Lock order: doctor -> both slots in UUID order -> original appointment.
    PERFORM pg_advisory_xact_lock(hashtextextended(v_orig.doctor_id::text, 805));
    FOR v_lock_slot IN
        SELECT s.id FROM appointment_slots s
        WHERE s.id IN (v_orig.slot_id, v_target_slot_id)
        ORDER BY s.id
    LOOP
        PERFORM FROM appointment_slots WHERE id = v_lock_slot FOR UPDATE;
    END LOOP;

    SELECT * INTO v_orig FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment)
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF v_sess.audience = 'staff' AND NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_orig.doctor_id) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF v_orig.version IS DISTINCT FROM (p_input->>'revision')::int THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    v_now := clock_timestamp();
    IF v_orig.status <> 'confirmed' OR v_orig.starts_at <= v_now THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    -- Pilot move boundary: same clinic, same branch, same doctor, same service, distinct target slot.
    SELECT * INTO v_target_slot FROM appointment_slots
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, v_target_slot_id);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_target_slot.doctor_id <> v_orig.doctor_id OR v_target_slot.service_id <> v_orig.service_id THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    PERFORM booking_expire_stale_holds(v_orig.doctor_id, p_clinic, v_allow_foreign, p_request);

    v_terms := booking_slot_terms(p_clinic, p_branch, v_target_slot_id);
    IF v_terms IS NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    IF NOT booking_terms_match(v_terms, p_input) THEN
        PERFORM booking_record_denial('booking_reschedule', 'conflict', p_request);
        RETURN jsonb_build_object('outcome', 'terms_changed', 'current_terms', v_terms);
    END IF;

    IF EXISTS (
        SELECT FROM schedule_fixture_commitments f
        JOIN doctor_branches fa ON fa.id = f.assignment_id
        WHERE fa.doctor_id = v_orig.doctor_id
          AND f.status IN ('held', 'confirmed', 'checked_in', 'in_service')
          AND tstzrange(f.busy_from, f.busy_until, '[)') && tstzrange(v_target_slot.busy_from, v_target_slot.busy_until, '[)')
    ) THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    -- Retire original inside transaction (releases original slot/range for adjacent/overlapping move on same doctor).
    UPDATE appointments
    SET status = 'rescheduled',
        version = version + 1,
        updated_at = v_now
    WHERE id = v_orig.id RETURNING * INTO v_orig;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq FROM appointment_history WHERE appointment_id = v_orig.id;
    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        p_clinic, p_branch, v_orig.id, v_seq,
        'confirmed', 'rescheduled', v_sess.actor_id,
        coalesce(nullif(p_input->>'reason_code', ''), 'visit_rescheduled'),
        p_request
    );

    RETURN jsonb_build_object(
        'outcome', 'retired',
        'actor_id', v_sess.actor_id,
        'original_id', v_orig.id,
        'original_version', v_orig.version,
        'patient_id', v_orig.patient_id,
        'clinic_patient_id', v_orig.clinic_patient_id,
        'source', v_orig.source,
        'terms', v_terms
    );
END
$$;

CREATE FUNCTION booking_reschedule_commit_successor(
    p_clinic uuid, p_branch uuid, p_appointment uuid, p_prepared jsonb, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_terms jsonb := p_prepared->'terms';
    v_actor uuid := (p_prepared->>'actor_id')::uuid;
    v_successor appointments%ROWTYPE;
    v_receipt jsonb;
BEGIN
    BEGIN
        INSERT INTO appointments (
            clinic_id, branch_id, slot_id, doctor_id, patient_id, clinic_patient_id,
            service_id, pricing_id, actor_id, public_reference,
            starts_at, ends_at, busy_from, busy_until, tz,
            amount_minor, currency, policy_version, price_version,
            source, status, previous_id
        ) VALUES (
            p_clinic, p_branch, (v_terms->>'slot_id')::uuid, (v_terms->>'doctor_id')::uuid,
            (p_prepared->>'patient_id')::uuid, (p_prepared->>'clinic_patient_id')::uuid,
            (v_terms->>'service_id')::uuid, (v_terms->>'pricing_id')::uuid, v_actor, booking_next_reference(),
            (v_terms->>'starts_at')::timestamptz, (v_terms->>'ends_at')::timestamptz,
            (v_terms->>'busy_from')::timestamptz, (v_terms->>'busy_until')::timestamptz,
            v_terms->>'tz',
            (v_terms->>'amount_minor')::bigint, v_terms->>'currency',
            (v_terms->>'policy_version')::int, (v_terms->>'price_version')::int,
            p_prepared->>'source', 'confirmed', p_appointment
        ) RETURNING * INTO v_successor;
    EXCEPTION WHEN exclusion_violation OR unique_violation THEN
        RAISE EXCEPTION 'conflict';
    END;

    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        p_clinic, p_branch, v_successor.id, 1,
        NULL, 'confirmed', v_actor, 'rescheduled_successor', p_request
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, request_id
    ) VALUES (
        p_clinic, p_branch, 'appointment.rescheduled', v_successor.id, v_successor.version,
        'appointment.rescheduled:' || p_appointment || ':' || v_successor.id,
        jsonb_build_object(
            'previous_id', p_appointment,
            'appointment_id', v_successor.id,
            'public_reference', v_successor.public_reference,
            'status', 'confirmed',
            'version', v_successor.version
        ),
        p_request
    );

    v_receipt := booking_format_receipt(v_successor);
    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_actor, 'booking_reschedule',
        p_input->>'key_digest', p_input->>'request_digest',
        v_successor.id, 200, v_receipt, clock_timestamp() + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_actor, p_clinic, p_branch, 'booking_reschedule', 'appointment', v_successor.id, p_request);
    RETURN jsonb_build_object('replayed', false, 'status_code', 200, 'receipt', v_receipt);
END
$$;

CREATE FUNCTION booking_read(p_clinic uuid, p_branch uuid, p_appointment uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_appt appointments%ROWTYPE;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();
    SELECT * INTO v_appt FROM appointments
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_appointment);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    IF v_sess.audience = 'patient' THEN
        IF v_appt.patient_id <> v_sess.own_patient_id THEN RAISE EXCEPTION 'not_found'; END IF;
    ELSE
        IF NOT booking_staff_is_branch_member(v_sess.actor_id, p_clinic, p_branch) THEN RAISE EXCEPTION 'not_found'; END IF;
        IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_appt.doctor_id) THEN RAISE EXCEPTION 'not_found'; END IF;
    END IF;

    PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_read', 'appointment', v_appt.id, p_request);
    RETURN booking_format_receipt(v_appt);
END
$$;

CREATE FUNCTION booking_patient_read(p_appointment uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_appt appointments%ROWTYPE;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();
    IF v_sess.audience <> 'patient' THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO v_appt FROM appointments
    WHERE id = p_appointment AND patient_id = v_sess.own_patient_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    PERFORM booking_audit_allow(v_sess.actor_id, v_appt.clinic_id, v_appt.branch_id, 'booking_read', 'appointment', v_appt.id, p_request);
    RETURN booking_format_receipt(v_appt);
END
$$;

CREATE FUNCTION booking_lookup_operation(
    p_clinic uuid, p_branch uuid, p_operation text, p_key_digest text, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_key idempotency_keys%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_receipt jsonb;
BEGIN
    SELECT * INTO v_sess FROM booking_resolve_session();
    SELECT * INTO v_key FROM idempotency_keys
    WHERE clinic_id IS NOT DISTINCT FROM p_clinic
      AND branch_id IS NOT DISTINCT FROM p_branch
      AND actor_id = v_sess.actor_id
      AND operation = p_operation
      AND key_digest = p_key_digest
      AND expires_at > clock_timestamp();
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    v_receipt := v_key.result;
    IF v_key.resource_id IS NOT NULL AND p_operation <> 'booking_patient_register' THEN
        SELECT * INTO v_appt FROM appointments
        WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, v_key.resource_id);
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        IF v_sess.audience = 'patient' THEN
            IF v_appt.patient_id <> v_sess.own_patient_id THEN RAISE EXCEPTION 'not_found'; END IF;
        ELSE
            IF NOT booking_staff_can_access_doctor(v_sess.actor_id, p_clinic, p_branch, v_appt.doctor_id) THEN
                RAISE EXCEPTION 'not_found';
            END IF;
        END IF;
        v_receipt := v_receipt || jsonb_build_object(
            'current_status', v_appt.status,
            'current_version', v_appt.version,
            'permitted_actions', booking_permitted_actions(v_appt)
        );
    ELSIF v_sess.audience = 'staff' THEN
        IF NOT workplace_has_permission(v_sess.actor_id, p_clinic, p_branch, 'clinic_patient.register') THEN
            RAISE EXCEPTION 'not_found';
        END IF;
    END IF;

    PERFORM booking_audit_allow(v_sess.actor_id, p_clinic, p_branch, 'booking_lookup', 'operation', v_key.resource_id, p_request);
    RETURN jsonb_build_object(
        'operation', v_key.operation,
        'status_code', v_key.status_code,
        'resource_id', v_key.resource_id,
        'receipt', v_receipt
    );
END
$$;

-- =============================================================================
-- 5. Subtract live blocking appointments from Feature 008 slots & Feature 007 availability
-- =============================================================================

CREATE OR REPLACE FUNCTION schedule_public_slots(p_clinic uuid,p_branch uuid,p_service uuid,p_start date,p_end date)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,@schema@,pg_temp AS $$
DECLARE
    visible jsonb;
    branch jsonb;
    service jsonb;
    offers jsonb;
    doctor_labels jsonb;
BEGIN
    IF p_end<p_start OR p_end-p_start>=31 THEN RAISE EXCEPTION 'validation_error'; END IF;
    visible := directory_public_preview(p_clinic,'en-EG',clock_timestamp());
    SELECT b INTO branch FROM jsonb_array_elements(visible->'branches') b WHERE (b->>'id')::uuid=p_branch;
    SELECT s,d->'labels' INTO service,doctor_labels FROM jsonb_array_elements(branch->'doctors') d
    CROSS JOIN LATERAL jsonb_array_elements(d->'services') s WHERE (s->>'service_id')::uuid=p_service;
    IF service IS NULL THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id',s.id,'doctor_id',s.doctor_id,'starts_at',s.starts_at,'ends_at',s.ends_at,'tz',s.tz,
        'slot_version',s.schedule_revision,'pricing_id',pr.id,'price_version',pr.version,
        'amount_minor',pr.amount_minor,'currency',trim(pr.currency),'policy_version',visible->'policy_version'
    ) ORDER BY s.starts_at,s.id),'[]'::jsonb) INTO offers
    FROM appointment_slots s
    JOIN doctor_branches a ON a.id=s.doctor_branch_id
    JOIN pricing pr ON pr.service_id=s.service_id AND (pr.clinic_id,pr.branch_id)=(p_clinic,p_branch)
       AND pr.valid_from<=s.starts_at AND (pr.valid_until IS NULL OR pr.valid_until>s.starts_at)
    WHERE (s.clinic_id,s.branch_id,s.service_id)=(p_clinic,p_branch,p_service) AND s.status='open'
      AND s.starts_at>=greatest(clock_timestamp(),p_start::timestamp AT TIME ZONE 'Africa/Cairo')
      AND s.starts_at<(p_end+1)::timestamp AT TIME ZONE 'Africa/Cairo'
      AND (s.starts_at AT TIME ZONE 'Africa/Cairo')::date>=a.active_from
      AND (a.active_until IS NULL OR (s.starts_at AT TIME ZONE 'Africa/Cairo')::date<a.active_until)
      AND NOT EXISTS (
        SELECT FROM schedule_exceptions e WHERE e.branch_id=p_branch AND e.kind IN ('closure','emergency')
          AND e.reopened_at IS NULL AND (e.doctor_branch_id IS NULL OR e.doctor_branch_id=a.id)
          AND tstzrange(e.starts_at,e.ends_at,'[)') && tstzrange(s.busy_from,s.busy_until,'[)')
      )
      AND NOT EXISTS (
        SELECT FROM schedule_fixture_commitments f JOIN doctor_branches fa ON fa.id=f.assignment_id
        WHERE fa.doctor_id=s.doctor_id AND f.status IN ('held','confirmed','checked_in','in_service')
          AND tstzrange(f.busy_from,f.busy_until,'[)') && tstzrange(s.busy_from,s.busy_until,'[)')
      )
      AND NOT EXISTS (
        SELECT FROM appointments ap
        WHERE ap.doctor_id=s.doctor_id AND ap.status IN ('held','confirmed','checked_in','in_service')
          AND (ap.status<>'held' OR ap.hold_expires_at>clock_timestamp())
          AND tstzrange(ap.busy_from,ap.busy_until,'[)') && tstzrange(s.busy_from,s.busy_until,'[)')
      );
    RETURN jsonb_build_object('items',offers,'branch_labels',branch->'labels','service_labels',service->'labels','doctor_labels',doctor_labels);
END
$$;

CREATE OR REPLACE FUNCTION schedule_live_next_times(p_services uuid[],p_start date,p_end date)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,@schema@,pg_temp SET jit=off AS $$
DECLARE
    now_at timestamptz := clock_timestamp();
    horizon_end date := (now_at AT TIME ZONE 'Africa/Cairo')::date + 60;
    result jsonb;
BEGIN
    IF p_services IS NULL OR coalesce(array_length(p_services,1),0)=0 THEN
        RETURN '{}'::jsonb;
    END IF;
    IF p_start IS NOT NULL AND p_end IS NOT NULL AND (p_end<=p_start OR p_end-p_start>60) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    WITH eligible AS MATERIALIZED (
        SELECT
            (preview->>'clinic_id')::uuid AS clinic_id,
            (branch->>'id')::uuid AS branch_id,
            (svc->>'service_id')::uuid AS service_id
        FROM catalog_current_previews() preview
        CROSS JOIN LATERAL jsonb_array_elements(preview->'branches') branch
        CROSS JOIN LATERAL jsonb_array_elements(branch->'doctors') doc
        CROSS JOIN LATERAL jsonb_array_elements(doc->'services') svc
        WHERE (svc->>'service_id')::uuid = ANY(p_services)
    ),
    next_open AS (
        SELECT s.service_id, min(s.starts_at) AS earliest
        FROM eligible e
        JOIN appointment_slots s
          ON (s.clinic_id,s.branch_id,s.service_id)=(e.clinic_id,e.branch_id,e.service_id)
        JOIN doctor_branches a ON a.id=s.doctor_branch_id AND a.status='active'
        JOIN pricing pr
          ON pr.service_id=s.service_id AND (pr.clinic_id,pr.branch_id)=(s.clinic_id,s.branch_id)
         AND pr.valid_from<=s.starts_at AND (pr.valid_until IS NULL OR pr.valid_until>s.starts_at)
        WHERE s.status='open'
          AND s.starts_at>now_at
          AND (s.starts_at AT TIME ZONE 'Africa/Cairo')::date<horizon_end
          AND (p_start IS NULL OR s.starts_at>=p_start::timestamp AT TIME ZONE 'Africa/Cairo')
          AND (p_end IS NULL OR s.starts_at<p_end::timestamp AT TIME ZONE 'Africa/Cairo')
          AND (s.starts_at AT TIME ZONE 'Africa/Cairo')::date>=a.active_from
          AND (a.active_until IS NULL OR (s.starts_at AT TIME ZONE 'Africa/Cairo')::date<a.active_until)
          AND NOT EXISTS (
            SELECT FROM schedule_exceptions ex
            WHERE ex.branch_id=s.branch_id AND ex.kind IN ('closure','emergency')
              AND ex.reopened_at IS NULL AND (ex.doctor_branch_id IS NULL OR ex.doctor_branch_id=a.id)
              AND tstzrange(ex.starts_at,ex.ends_at,'[)') && tstzrange(s.busy_from,s.busy_until,'[)')
          )
          AND NOT EXISTS (
            SELECT FROM schedule_fixture_commitments f JOIN doctor_branches fa ON fa.id=f.assignment_id
            WHERE fa.doctor_id=s.doctor_id AND f.status IN ('held','confirmed','checked_in','in_service')
              AND tstzrange(f.busy_from,f.busy_until,'[)') && tstzrange(s.busy_from,s.busy_until,'[)')
          )
          AND NOT EXISTS (
            SELECT FROM appointments ap
            WHERE ap.doctor_id=s.doctor_id AND ap.status IN ('held','confirmed','checked_in','in_service')
              AND (ap.status<>'held' OR ap.hold_expires_at>now_at)
              AND tstzrange(ap.busy_from,ap.busy_until,'[)') && tstzrange(s.busy_from,s.busy_until,'[)')
          )
        GROUP BY s.service_id
    )
    SELECT coalesce(
        jsonb_object_agg(service_id::text, to_char(earliest AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS"Z"')),
        '{}'::jsonb
    ) INTO result FROM next_open;
    RETURN result;
END
$$;

REVOKE ALL ON FUNCTION
    booking_next_reference(),
    booking_audit_allow(uuid, uuid, uuid, text, text, uuid, text),
    booking_record_denial(text, text, text),
    booking_staff_is_branch_member(uuid, uuid, uuid),
    booking_staff_is_broad_manager_or_desk(uuid, uuid, uuid),
    booking_staff_can_access_doctor(uuid, uuid, uuid, uuid),
    booking_resolve_session(),
    booking_expire_stale_holds(uuid, uuid, boolean, text),
    booking_slot_terms(uuid, uuid, uuid),
    booking_permitted_actions(appointments),
    booking_format_receipt(appointments),
    booking_terms_match(jsonb, jsonb),
    booking_idempotency_replay(uuid, uuid, text, text, text),
    booking_register_clinic_patient(uuid, uuid, jsonb, text),
    booking_create_or_hold(uuid, uuid, text, jsonb, text),
    booking_confirm_hold(uuid, uuid, uuid, jsonb, text),
    booking_cancel(uuid, uuid, uuid, jsonb, text),
    booking_reschedule_retire(uuid, uuid, uuid, jsonb, text),
    booking_reschedule_commit_successor(uuid, uuid, uuid, jsonb, jsonb, text),
    booking_read(uuid, uuid, uuid, text),
    booking_patient_read(uuid, text),
    booking_lookup_operation(uuid, uuid, text, text, text) FROM PUBLIC;
