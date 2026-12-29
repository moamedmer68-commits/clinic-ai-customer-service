-- Feature 011 (PAT-02): Fulfil privacy rights — consents, contact correction, atomic one-use exports,
-- scoped legal holds, non-overlapping retention rules (D04 boundary), tombstones and erasure ledger.

-- =============================================================================
-- 1. Extend consents, files, idempotency_keys and audit_logs check constraints
-- =============================================================================

ALTER TABLE consents DROP CONSTRAINT ck_consents_purpose;
ALTER TABLE consents ADD CONSTRAINT ck_consents_purpose CHECK (
    purpose IN (
        'terms', 'privacy', 'account_processing', 'platform_support',
        'reminders', 'clinic_updates', 'feedback'
    )
);

ALTER TABLE files DROP CONSTRAINT files_purpose_check;
ALTER TABLE files ADD CONSTRAINT files_purpose_check CHECK (
    purpose IN (
        'clinic_license', 'founder_id', 'doctor_license', 'qualification_proof', 'doctor_portrait',
        'privacy_export', 'privacy_attachment'
    )
);

ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
    operation IN (
        'booking_create', 'booking_hold', 'booking_confirm',
        'booking_cancel', 'booking_reschedule', 'booking_patient_register',
        'support_ticket_create', 'support_ticket_reply', 'support_ticket_close',
        'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct',
        'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
        'privacy_retention_create', 'privacy_export_reissue'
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
        'support_ticket_reply', 'support_ticket_close',
        'privacy_request_create', 'privacy_request_read', 'privacy_export_download',
        'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct',
        'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
        'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay',
        'privacy_audit_read'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
    resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
        'appointment', 'clinic_patient', 'operation', 'support_ticket',
        'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone'
    )
);

-- =============================================================================
-- 2. Canonical Feature 011 tables (all forced-RLS, owner-only direct access)
-- =============================================================================

CREATE TABLE privacy_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    user_id uuid NOT NULL REFERENCES users (id),
    patient_id uuid REFERENCES patients (id),
    public_reference text NOT NULL UNIQUE CHECK (public_reference ~ '^PR-[A-Z0-9]{10}$'),
    kind text NOT NULL CHECK (kind IN ('export', 'correction', 'erasure')),
    status text NOT NULL DEFAULT 'submitted' CHECK (status IN (
        'submitted', 'in_review', 'ready', 'completed', 'partially_completed', 'deferred', 'rejected', 'withdrawn'
    )),
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    due_at timestamptz NOT NULL,
    verified_at timestamptz,
    result_file_id uuid REFERENCES files (id),
    download_generated_at timestamptz,
    download_expires_at timestamptz,
    download_consumed_at timestamptz,
    archive_payload jsonb,
    partial_result jsonb NOT NULL DEFAULT '{}'::jsonb,
    decision_reason text CHECK (decision_reason IS NULL OR length(btrim(decision_reason)) BETWEEN 1 AND 1000),
    appeal_path text NOT NULL DEFAULT '/me/help?topic=privacy_appeal' CHECK (length(btrim(appeal_path)) BETWEEN 1 AND 256),
    reviewer_id uuid REFERENCES users (id),
    closed_at timestamptz,
    CHECK (reviewer_id IS NULL OR reviewer_id <> user_id),
    CHECK (
        download_expires_at IS NULL
        OR (
            download_generated_at IS NOT NULL
            AND download_expires_at > download_generated_at
            AND download_expires_at <= download_generated_at + interval '24 hours'
        )
    )
);
CREATE INDEX ix_privacy_requests_user_status ON privacy_requests (user_id, status);
CREATE INDEX ix_privacy_requests_status_due ON privacy_requests (status, due_at);
CREATE INDEX ix_privacy_requests_result_file ON privacy_requests (result_file_id) WHERE result_file_id IS NOT NULL;

CREATE TABLE legal_holds (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    subject_user_id uuid REFERENCES users (id),
    resource_type text NOT NULL CHECK (resource_type IN (
        'invoice', 'billing_record', 'appointment', 'patient', 'file', 'support_ticket', 'privacy_request'
    )),
    resource_id uuid NOT NULL,
    authority_ref text NOT NULL CHECK (length(btrim(authority_ref)) BETWEEN 1 AND 200),
    scope_reason text NOT NULL CHECK (length(btrim(scope_reason)) BETWEEN 1 AND 1000),
    authorized_by uuid NOT NULL REFERENCES users (id),
    review_at timestamptz NOT NULL,
    released_at timestamptz,
    released_by uuid REFERENCES users (id),
    release_reason text CHECK (release_reason IS NULL OR length(btrim(release_reason)) BETWEEN 1 AND 1000),
    CHECK (
        (released_at IS NULL AND released_by IS NULL AND release_reason IS NULL)
        OR (released_at IS NOT NULL AND released_by IS NOT NULL AND release_reason IS NOT NULL)
    )
);
CREATE UNIQUE INDEX uq_legal_holds_active_resource ON legal_holds (resource_type, resource_id) WHERE released_at IS NULL;
CREATE INDEX ix_legal_holds_resource ON legal_holds (resource_type, resource_id);
CREATE INDEX ix_legal_holds_review_at ON legal_holds (review_at);
CREATE INDEX ix_legal_holds_subject ON legal_holds (subject_user_id) WHERE subject_user_id IS NOT NULL;

CREATE TABLE retention_rules (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid REFERENCES clinics (id),
    scope_key uuid NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::uuid,
    class text NOT NULL CHECK (class IN (
        'I', 'A', 'D', 'M', 'S', 'J', 'clinical_record', 'billing_invoice', 'export_archive', 'support_case'
    )),
    purpose text NOT NULL CHECK (length(btrim(purpose)) BETWEEN 1 AND 120),
    days integer CHECK (days IS NULL OR days > 0),
    disposition text NOT NULL CHECK (disposition IN ('erase', 'anonymize', 'archive_restricted', 'retain_under_hold')),
    d04_approved boolean NOT NULL DEFAULT false,
    approved_by uuid NOT NULL REFERENCES users (id),
    valid_from timestamptz NOT NULL,
    valid_until timestamptz,
    CHECK (scope_key = coalesce(clinic_id, '00000000-0000-0000-0000-000000000000'::uuid)),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CONSTRAINT uq_retention_rules_start UNIQUE NULLS NOT DISTINCT (clinic_id, class, purpose, valid_from),
    CONSTRAINT ex_retention_rules_window EXCLUDE USING gist (
        scope_key WITH =,
        class WITH =,
        purpose WITH =,
        tstzrange(valid_from, valid_until, '[)') WITH &&
    )
);
CREATE INDEX ix_retention_rules_valid_until ON retention_rules (valid_until);

CREATE TABLE privacy_tombstones (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    request_id uuid REFERENCES privacy_requests (id),
    subject_user_id uuid NOT NULL REFERENCES users (id),
    resource_type text NOT NULL CHECK (resource_type IN (
        'file', 'archive', 'search_index', 'user', 'patient', 'attachment', 'retrieval_entry'
    )),
    resource_ref text NOT NULL CHECK (length(btrim(resource_ref)) BETWEEN 1 AND 256),
    reason_code text NOT NULL CHECK (length(btrim(reason_code)) BETWEEN 1 AND 64),
    erased_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    last_replayed_at timestamptz,
    replay_count integer NOT NULL DEFAULT 0 CHECK (replay_count >= 0),
    UNIQUE (subject_user_id, resource_type, resource_ref)
);
CREATE INDEX ix_privacy_tombstones_subject ON privacy_tombstones (subject_user_id, resource_type);
CREATE INDEX ix_privacy_tombstones_ref ON privacy_tombstones (resource_type, resource_ref);

CREATE TABLE privacy_erasure_ledger (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    privacy_request_id uuid NOT NULL REFERENCES privacy_requests (id),
    subject_user_id uuid NOT NULL REFERENCES users (id),
    copy_path text NOT NULL CHECK (copy_path IN (
        'live_db', 'replicas', 'search_indexes', 'delivery_queues', 'files', 'exports', 'backup_restore'
    )),
    copy_state text NOT NULL CHECK (copy_state IN (
        'erased', 'restricted_by_hold', 'replayed_denied', 'released_eligible'
    )),
    owner_role text NOT NULL CHECK (length(btrim(owner_role)) BETWEEN 1 AND 80),
    hold_id uuid REFERENCES legal_holds (id),
    next_review_at timestamptz,
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 500),
    UNIQUE (privacy_request_id, copy_path)
);
CREATE INDEX ix_privacy_erasure_ledger_request ON privacy_erasure_ledger (privacy_request_id);
CREATE INDEX ix_privacy_erasure_ledger_hold ON privacy_erasure_ledger (hold_id) WHERE hold_id IS NOT NULL;

-- =============================================================================
-- 3. Internal helpers (all prefixed privacy_)
-- =============================================================================

CREATE FUNCTION privacy_next_request_ref() RETURNS text
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT 'PR-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10))
$$;

CREATE FUNCTION privacy_audit_allow(
    p_actor uuid,
    p_clinic uuid,
    p_branch uuid,
    p_action text,
    p_resource_type text,
    p_resource_id uuid,
    p_request text
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO audit_logs (actor_id, clinic_id, branch_id, request_id, action, resource_type, resource_id, result, reason_code)
    VALUES (p_actor, p_clinic, p_branch, p_request, p_action, p_resource_type, p_resource_id, 'allow', 'authorized')
$$;

CREATE FUNCTION privacy_resolve_patient(p_require_fresh_mfa boolean DEFAULT false)
RETURNS TABLE(actor_id uuid, patient_id uuid, verified_at timestamptz, mfa_at timestamptz)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_verified timestamptz;
    v_mfa timestamptz;
    v_patient uuid;
BEGIN
    SELECT i.actor_id, i.audience, u.verified_at, i.mfa_at
    INTO v_actor, v_audience, v_verified, v_mfa
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience <> 'patient' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    SELECT p.id INTO v_patient
    FROM patients p
    WHERE p.user_id = v_actor AND p.status = 'active';
    IF v_patient IS NULL THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF p_require_fresh_mfa THEN
        IF v_verified IS NULL OR v_mfa IS NULL OR v_mfa < clock_timestamp() - interval '15 minutes' THEN
            RAISE EXCEPTION 'mfa_required';
        END IF;
    END IF;
    RETURN QUERY SELECT v_actor, v_patient, v_verified, v_mfa;
END
$$;

CREATE FUNCTION privacy_resolve_reviewer(p_require_fresh_mfa boolean DEFAULT true)
RETURNS TABLE(actor_id uuid, mfa_at timestamptz)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_mfa timestamptz;
    v_allowed boolean;
BEGIN
    SELECT i.actor_id, i.audience, i.mfa_at
    INTO v_actor, v_audience, v_mfa
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active';
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience <> 'platform' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    SELECT EXISTS (
        SELECT FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        WHERE ur.user_id = v_actor
          AND ur.clinic_id IS NULL
          AND ur.revoked_at IS NULL
          AND r.code = 'platform_super_admin'
          AND r.scope = 'platform'
          AND r.enabled
    ) INTO v_allowed;
    IF NOT v_allowed THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF p_require_fresh_mfa AND (v_mfa IS NULL OR v_mfa < clock_timestamp() - interval '15 minutes') THEN
        RAISE EXCEPTION 'mfa_required';
    END IF;
    RETURN QUERY SELECT v_actor, v_mfa;
END
$$;

CREATE FUNCTION privacy_format_hold(p_hold legal_holds)
RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object(
        'id', p_hold.id,
        'version', p_hold.version,
        'clinic_id', p_hold.clinic_id,
        'subject_user_id', p_hold.subject_user_id,
        'resource_type', p_hold.resource_type,
        'resource_id', p_hold.resource_id,
        'authority_ref', p_hold.authority_ref,
        'scope_reason', p_hold.scope_reason,
        'authorized_by', p_hold.authorized_by,
        'active', (p_hold.released_at IS NULL),
        'review_at', to_char(p_hold.review_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'released_at', CASE WHEN p_hold.released_at IS NOT NULL
            THEN to_char(p_hold.released_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'released_by', p_hold.released_by,
        'release_reason', p_hold.release_reason,
        'created_at', to_char(p_hold.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    )
$$;

CREATE FUNCTION privacy_format_request(p_req privacy_requests)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_now timestamptz := clock_timestamp();
    v_ledger jsonb;
    v_download_available boolean := false;
    v_tombstoned boolean := false;
BEGIN
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', l.id,
        'copy_path', l.copy_path,
        'copy_state', l.copy_state,
        'owner_role', l.owner_role,
        'hold_id', l.hold_id,
        'next_review_at', CASE WHEN l.next_review_at IS NOT NULL
            THEN to_char(l.next_review_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'reason', l.reason
    ) ORDER BY l.copy_path), '[]'::jsonb)
    INTO v_ledger
    FROM privacy_erasure_ledger l
    WHERE l.privacy_request_id = p_req.id;

    IF p_req.result_file_id IS NOT NULL THEN
        SELECT EXISTS (
            SELECT FROM privacy_tombstones t
            WHERE t.subject_user_id = p_req.user_id
              AND (
                  t.resource_type IN ('user', 'patient')
                  OR (t.resource_type IN ('file', 'archive') AND t.resource_ref = p_req.result_file_id::text)
              )
        ) INTO v_tombstoned;

        v_download_available := (
            NOT v_tombstoned
            AND p_req.kind = 'export'
            AND p_req.status IN ('ready', 'completed')
            AND p_req.download_consumed_at IS NULL
            AND p_req.download_expires_at IS NOT NULL
            AND p_req.download_expires_at > v_now
        );
    END IF;

    RETURN jsonb_build_object(
        'id', p_req.id,
        'version', p_req.version,
        'public_reference', p_req.public_reference,
        'user_id', p_req.user_id,
        'patient_id', p_req.patient_id,
        'kind', p_req.kind,
        'status', p_req.status,
        'details', p_req.details,
        'due_at', to_char(p_req.due_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'verified_at', CASE WHEN p_req.verified_at IS NOT NULL
            THEN to_char(p_req.verified_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'result_file_id', p_req.result_file_id,
        'download_available', v_download_available,
        'download_expires_at', CASE WHEN p_req.download_expires_at IS NOT NULL
            THEN to_char(p_req.download_expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'download_consumed_at', CASE WHEN p_req.download_consumed_at IS NOT NULL
            THEN to_char(p_req.download_consumed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'partial_result', p_req.partial_result,
        'decision_reason', p_req.decision_reason,
        'appeal_path', p_req.appeal_path,
        'reviewer_id', p_req.reviewer_id,
        'closed_at', CASE WHEN p_req.closed_at IS NOT NULL
            THEN to_char(p_req.closed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'created_at', to_char(p_req.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'updated_at', to_char(p_req.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'erasure_ledger', v_ledger
    );
END
$$;

CREATE FUNCTION privacy_build_export_payload(p_user_id uuid, p_patient_id uuid)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_user users%ROWTYPE;
    v_patient patients%ROWTYPE;
    v_consents jsonb;
    v_appointments jsonb;
    v_tickets jsonb;
    v_holds jsonb;
    v_appt_count integer := 0;
BEGIN
    SELECT * INTO v_user FROM users WHERE id = p_user_id AND status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    SELECT * INTO v_patient FROM patients WHERE id = p_patient_id AND user_id = p_user_id AND status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Strictly own consents only (never other users or internal security proofs).
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'purpose', c.purpose,
        'policy_version', c.policy_version,
        'decision', c.decision,
        'effective_at', to_char(c.effective_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY c.effective_at DESC, c.id DESC), '[]'::jsonb)
    INTO v_consents
    FROM consents c
    WHERE c.patient_id = p_patient_id;

    -- Strictly own verified appointments only (exclude internal staff/clinic notes and other patients).
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'public_reference', a.public_reference,
        'clinic_name_ar', cl.name_ar,
        'clinic_name_en', cl.name_en,
        'branch_name_ar', br.name_ar,
        'branch_name_en', br.name_en,
        'starts_at', to_char(a.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'ends_at', to_char(a.ends_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'tz', a.tz,
        'status', a.status,
        'amount_minor', a.amount_minor,
        'currency', trim(coalesce(a.currency, 'EGP'))
    ) ORDER BY a.starts_at DESC), '[]'::jsonb), count(*)
    INTO v_appointments, v_appt_count
    FROM appointments a
    JOIN clinics cl ON cl.id = a.clinic_id
    JOIN branches br ON br.clinic_id = a.clinic_id AND br.id = a.branch_id
    WHERE a.patient_id = p_patient_id;

    -- Strictly own support tickets (exclude internal staff security metadata).
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'public_reference', t.public_reference,
        'kind', t.kind,
        'summary', t.summary,
        'status', t.status,
        'created_at', to_char(t.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY t.created_at DESC), '[]'::jsonb)
    INTO v_tickets
    FROM support_tickets t
    WHERE t.opened_by = p_user_id;

    -- Active scoped holds explaining any retained obligations.
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'resource_type', h.resource_type,
        'resource_id', h.resource_id,
        'authority_ref', h.authority_ref,
        'scope_reason', h.scope_reason,
        'review_at', to_char(h.review_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY h.review_at ASC), '[]'::jsonb)
    INTO v_holds
    FROM legal_holds h
    WHERE h.subject_user_id = p_user_id AND h.released_at IS NULL;

    RETURN jsonb_build_object(
        'schema_version', '1.0',
        'generated_at', to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'subject', jsonb_build_object(
            'user_id', v_user.id,
            'patient_id', v_patient.id,
            'display_name', v_patient.display_name,
            'email', v_user.email,
            'phone', v_user.phone,
            'locale', v_user.locale,
            'birth_date', v_patient.birth_date
        ),
        'consents', v_consents,
        'appointments', v_appointments,
        'support_tickets', v_tickets,
        'retained_under_hold', v_holds,
        'excluded_categories', jsonb_build_array(
            'other_patients_and_third_parties',
            'internal_clinic_and_staff_notes',
            'security_credentials_and_audit_evidence'
        ),
        'summary', jsonb_build_object(
            'ar-EG', 'ملخص بياناتك الشخصية في كير ديسك: عدد المواعيد ' || v_appt_count || '. تم استبعاد بيانات الآخرين والملاحظات الداخلية وأدلة الأمان.',
            'en-EG', 'CareDesk personal data export summary: ' || v_appt_count || ' appointment(s). Other people, internal notes, and security evidence are excluded.'
        )
    );
END
$$;

-- =============================================================================
-- 4. Runtime SECURITY DEFINER operations (all prefixed privacy_)
-- =============================================================================

CREATE FUNCTION privacy_record_denial(
    p_action text, p_resource_type text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'privacy_request_create', 'privacy_request_read', 'privacy_export_download',
        'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct',
        'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
        'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay',
        'privacy_audit_read'
    ) THEN p_action ELSE 'privacy_request_read' END;
    v_resource text := CASE WHEN p_resource_type IN (
        'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone', 'consent', 'patient', 'user'
    ) THEN p_resource_type ELSE 'privacy_request' END;
    v_reason text := CASE WHEN p_reason IN (
        'unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable',
        'forbidden', 'conflict', 'expired', 'stale_revision', 'throttled', 'mfa_required', 'pending_review'
    ) THEN p_reason ELSE 'validation_error' END;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    INSERT INTO audit_logs (actor_id, request_id, action, resource_type, result, reason_code)
    VALUES (v_actor, p_request, v_action, v_resource, 'deny', v_reason);
END
$$;

CREATE FUNCTION privacy_list_consents(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_required jsonb := '[]'::jsonb;
    v_optional jsonb := '[]'::jsonb;
    v_history jsonb := '[]'::jsonb;
    v_rec record;
    v_latest consents%ROWTYPE;
    v_item jsonb;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(false) s;

    FOR v_rec IN
        SELECT * FROM (VALUES
            ('terms', true, 'الشروط والأحكام الأساسية', 'Core terms of service', 'مطلوب لتشغيل الحساب وتأكيد المواعيد.', 'Required to operate your account and confirm visits.'),
            ('privacy', true, 'سياسة الخصوصية الأساسية', 'Core privacy notice', 'مطلوب لمعالجة بيانات حسابك وحقوق الخصوصية.', 'Required to process your account and privacy rights.'),
            ('account_processing', true, 'معالجة بيانات الحساب', 'Account data processing', 'مطلوب لتسجيل الدخول وإدارة مواعيدك.', 'Required for sign-in and managing your visits.'),
            ('platform_support', true, 'دعم المنصة الأساسي', 'Platform support handling', 'مطلوب للرد على طلبات الدعم والشكاوى.', 'Required to respond to your support and appeal requests.'),
            ('reminders', false, 'تذكيرات المواعيد (اختياري)', 'Appointment reminders (optional)', 'رسائل تذكير قبل الموعد. يمكنك سحب الموافقة في أي وقت.', 'Reminder messages before visits. You may withdraw at any time.'),
            ('clinic_updates', false, 'تحديثات العيادات (اختياري)', 'Clinic updates (optional)', 'إشعارات عامة من العيادات حول المواعيد والخدمات الجديدة.', 'General updates from clinics about hours and services.'),
            ('feedback', false, 'استطلاعات الرأي (اختياري)', 'Experience feedback (optional)', 'دعوات اختيارية لتقييم تجربتك بعد الزيارة.', 'Optional invitations to share feedback after a visit.')
        ) AS catalog(purpose, required, label_ar, label_en, desc_ar, desc_en)
    LOOP
        SELECT * INTO v_latest
        FROM consents c
        WHERE c.patient_id = v_patient AND c.purpose = v_rec.purpose
        ORDER BY c.effective_at DESC, c.created_at DESC, c.id DESC
        LIMIT 1;

        v_item := jsonb_build_object(
            'purpose', v_rec.purpose,
            'required', v_rec.required,
            'labels', jsonb_build_object('ar', v_rec.label_ar, 'en', v_rec.label_en),
            'descriptions', jsonb_build_object('ar', v_rec.desc_ar, 'en', v_rec.desc_en),
            'decision', CASE
                WHEN FOUND THEN v_latest.decision
                WHEN v_rec.required THEN 'granted'
                ELSE 'withdrawn'
            END,
            'policy_version', CASE WHEN FOUND THEN v_latest.policy_version ELSE '2026-12-v1' END,
            'effective_at', CASE WHEN FOUND
                THEN to_char(v_latest.effective_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
        );

        IF v_rec.required THEN
            v_required := v_required || jsonb_build_array(v_item);
        ELSE
            v_optional := v_optional || jsonb_build_array(v_item);
        END IF;
    END LOOP;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', c.id,
        'purpose', c.purpose,
        'policy_version', c.policy_version,
        'decision', c.decision,
        'effective_at', to_char(c.effective_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    ) ORDER BY c.effective_at DESC, c.id DESC), '[]'::jsonb)
    INTO v_history
    FROM consents c
    WHERE c.patient_id = v_patient;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_read', 'consent', v_patient, p_request);

    RETURN jsonb_build_object(
        'subject_user_id', v_actor,
        'patient_id', v_patient,
        'required_purposes', v_required,
        'optional_purposes', v_optional,
        'history', v_history
    );
END
$$;

CREATE FUNCTION privacy_record_consent(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_purpose text := btrim(coalesce(p_body->>'purpose', ''));
    v_decision text := btrim(coalesce(p_body->>'decision', ''));
    v_policy_version text := btrim(coalesce(p_body->>'policy_version', '2026-12-v1'));
    v_proof_digest text := coalesce(p_body->>'proof_digest', '');
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_max_eff timestamptz;
    v_eff timestamptz;
    v_consent_id uuid;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(false) s;

    IF v_purpose NOT IN ('terms', 'privacy', 'account_processing', 'platform_support', 'reminders', 'clinic_updates', 'feedback')
       OR v_decision NOT IN ('granted', 'withdrawn')
       OR length(v_policy_version) < 1 OR length(v_policy_version) > 64
       OR v_proof_digest !~ '^[0-9a-f]{64}$' THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'result', ik.result)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_consent_record'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200) || (v_replay->'result');
    END IF;

    -- Guarantee strictly monotonic effective_at per (patient_id, purpose) on append-only consents.
    SELECT max(c.effective_at) INTO v_max_eff
    FROM consents c
    WHERE c.patient_id = v_patient AND c.purpose = v_purpose;
    v_eff := CASE WHEN v_max_eff IS NOT NULL AND v_max_eff >= v_now
        THEN v_max_eff + interval '1 microsecond' ELSE v_now END;

    INSERT INTO consents (patient_id, actor_id, purpose, policy_version, decision, effective_at, proof_digest)
    VALUES (v_patient, v_actor, v_purpose, v_policy_version, v_decision, v_eff, v_proof_digest)
    RETURNING id INTO v_consent_id;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_consent_record', v_key_digest, v_req_digest,
        v_consent_id, 201,
        jsonb_build_object(
            'consent_id', v_consent_id,
            'purpose', v_purpose,
            'decision', v_decision,
            'policy_version', v_policy_version,
            'effective_at', to_char(v_eff AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ),
        v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_consent_record', 'consent', v_consent_id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'consent_id', v_consent_id,
        'purpose', v_purpose,
        'decision', v_decision,
        'policy_version', v_policy_version,
        'effective_at', to_char(v_eff AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION privacy_check_send_permitted(p_patient_id uuid, p_purpose text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_patient patients%ROWTYPE;
    v_user users%ROWTYPE;
    v_latest consents%ROWTYPE;
    v_tombstoned boolean;
BEGIN
    IF p_purpose NOT IN ('reminders', 'clinic_updates', 'feedback') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_patient FROM patients WHERE id = p_patient_id;
    IF NOT FOUND OR v_patient.status <> 'active' OR v_patient.user_id IS NULL THEN
        RETURN jsonb_build_object('permitted', false, 'reason', 'subject_inactive_or_erased');
    END IF;
    SELECT * INTO v_user FROM users WHERE id = v_patient.user_id;
    IF NOT FOUND OR v_user.status <> 'active' THEN
        RETURN jsonb_build_object('permitted', false, 'reason', 'subject_inactive_or_erased');
    END IF;
    SELECT EXISTS (
        SELECT FROM privacy_tombstones t
        WHERE t.subject_user_id = v_user.id AND t.resource_type IN ('user', 'patient')
    ) INTO v_tombstoned;
    IF v_tombstoned THEN
        RETURN jsonb_build_object('permitted', false, 'reason', 'subject_erased_tombstone');
    END IF;
    SELECT * INTO v_latest
    FROM consents c
    WHERE c.patient_id = p_patient_id AND c.purpose = p_purpose
    ORDER BY c.effective_at DESC, c.created_at DESC, c.id DESC
    LIMIT 1;
    IF NOT FOUND THEN
        RETURN jsonb_build_object('permitted', false, 'reason', 'no_active_consent');
    END IF;
    IF v_latest.decision <> 'granted' THEN
        RETURN jsonb_build_object(
            'permitted', false,
            'reason', 'consent_withdrawn',
            'effective_at', to_char(v_latest.effective_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        );
    END IF;
    RETURN jsonb_build_object(
        'permitted', true,
        'reason', 'consent_granted',
        'policy_version', v_latest.policy_version,
        'effective_at', to_char(v_latest.effective_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION privacy_correct_contact(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_phone text := NULLIF(btrim(coalesce(p_body->>'phone', '')), '');
    v_display_name text := NULLIF(btrim(coalesce(p_body->>'display_name', '')), '');
    v_reason text := btrim(coalesce(p_body->>'reason', ''));
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_user users%ROWTYPE;
    v_pat patients%ROWTYPE;
    v_req privacy_requests%ROWTYPE;
    v_changed text[] := ARRAY[]::text[];
    v_optional_snapshot jsonb;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(false) s;

    IF (v_phone IS NULL AND v_display_name IS NULL) OR length(v_reason) < 3 OR length(v_reason) > 500 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_phone IS NOT NULL AND v_phone !~ '^\+[1-9][0-9]{7,14}$' THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_display_name IS NOT NULL AND length(v_display_name) > 160 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'result', ik.result)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_contact_correct'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200) || (v_replay->'result');
    END IF;

    SELECT * INTO v_user FROM users WHERE id = v_actor FOR UPDATE;
    SELECT * INTO v_pat FROM patients WHERE id = v_patient FOR UPDATE;

    IF v_phone IS NOT NULL THEN
        UPDATE users SET phone = v_phone, version = version + 1, updated_at = v_now
        WHERE id = v_actor RETURNING * INTO v_user;
        v_changed := array_append(v_changed, 'phone');
    END IF;
    IF v_display_name IS NOT NULL THEN
        UPDATE users SET display_name = v_display_name, version = version + 1, updated_at = v_now
        WHERE id = v_actor RETURNING * INTO v_user;
        UPDATE patients SET display_name = v_display_name, version = version + 1, updated_at = v_now
        WHERE id = v_patient RETURNING * INTO v_pat;
        v_changed := array_append(v_changed, 'display_name');
    END IF;

    -- Record an attributable correction privacy_request entry WITHOUT altering any optional consent!
    INSERT INTO privacy_requests (
        user_id, patient_id, public_reference, kind, status, details,
        due_at, verified_at, decision_reason, closed_at
    ) VALUES (
        v_actor, v_patient, privacy_next_request_ref(), 'correction', 'completed',
        jsonb_build_object(
            'corrected_fields', to_jsonb(v_changed),
            'attributed_actor_id', v_actor,
            'optional_consents_untouched', true
        ),
        v_now + interval '30 days', v_now, v_reason, v_now
    ) RETURNING * INTO v_req;

    SELECT coalesce(jsonb_object_agg(p, dec), '{}'::jsonb) INTO v_optional_snapshot
    FROM (
        SELECT DISTINCT ON (purpose) purpose AS p, decision AS dec
        FROM consents
        WHERE patient_id = v_patient AND purpose IN ('reminders', 'clinic_updates', 'feedback')
        ORDER BY purpose, effective_at DESC, created_at DESC, id DESC
    ) sub;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_contact_correct', v_key_digest, v_req_digest,
        v_req.id, 200,
        jsonb_build_object(
            'request_reference', v_req.public_reference,
            'request_id_record', v_req.id,
            'attributed_actor_id', v_actor,
            'corrected_fields', to_jsonb(v_changed),
            'phone', v_user.phone,
            'display_name', v_pat.display_name,
            'optional_consents_preserved', v_optional_snapshot
        ),
        v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_contact_correct', 'patient', v_patient, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 200,
        'request_reference', v_req.public_reference,
        'request_id_record', v_req.id,
        'attributed_actor_id', v_actor,
        'corrected_fields', to_jsonb(v_changed),
        'phone', v_user.phone,
        'display_name', v_pat.display_name,
        'optional_consents_preserved', v_optional_snapshot
    );
END
$$;

CREATE FUNCTION privacy_create_request(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_verified timestamptz;
    v_now timestamptz := clock_timestamp();
    v_kind text := btrim(coalesce(p_body->>'kind', ''));
    v_note text := NULLIF(btrim(coalesce(p_body->>'note', '')), '');
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_req privacy_requests%ROWTYPE;
    v_active_visits integer := 0;
BEGIN
    -- Require verified subject + fresh MFA step-up for sensitive privacy requests.
    SELECT s.actor_id, s.patient_id, s.verified_at INTO v_actor, v_patient, v_verified
    FROM privacy_resolve_patient(true) s;

    IF v_kind NOT IN ('export', 'correction', 'erasure') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_note IS NOT NULL AND length(v_note) > 1000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'resource_id', ik.resource_id)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_request_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_req FROM privacy_requests WHERE id = (v_replay->>'resource_id')::uuid AND user_id = v_actor;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'privacy_request', privacy_format_request(v_req));
    END IF;

    SELECT count(*) INTO v_active_visits
    FROM appointments a
    WHERE a.patient_id = v_patient
      AND a.status IN ('confirmed', 'checked_in', 'in_service')
      AND a.ends_at >= v_now;

    INSERT INTO privacy_requests (
        user_id, patient_id, public_reference, kind, status, details,
        due_at, verified_at, appeal_path
    ) VALUES (
        v_actor, v_patient, privacy_next_request_ref(), v_kind, 'submitted',
        jsonb_build_object(
            'note', coalesce(v_note, ''),
            'active_visits_at_submission', v_active_visits
        ),
        v_now + interval '30 days', v_now, '/me/help?topic=privacy_appeal'
    ) RETURNING * INTO v_req;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_request_create', v_key_digest, v_req_digest,
        v_req.id, 202,
        jsonb_build_object('privacy_request_id', v_req.id, 'public_reference', v_req.public_reference),
        v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_create', 'privacy_request', v_req.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 202,
        'privacy_request', privacy_format_request(v_req)
    );
END
$$;

CREATE FUNCTION privacy_list_requests(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_items jsonb := '[]'::jsonb;
    v_row privacy_requests%ROWTYPE;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(false) s;

    FOR v_row IN
        SELECT * FROM privacy_requests pr
        WHERE pr.user_id = v_actor
        ORDER BY pr.created_at DESC, pr.id DESC
        LIMIT 50
    LOOP
        v_items := v_items || jsonb_build_array(privacy_format_request(v_row));
    END LOOP;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_read', 'privacy_request', NULL, p_request);

    RETURN jsonb_build_object('subject_user_id', v_actor, 'items', v_items);
END
$$;

CREATE FUNCTION privacy_get_request(p_req_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_req privacy_requests%ROWTYPE;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(false) s;

    SELECT * INTO v_req
    FROM privacy_requests pr
    WHERE pr.id = p_req_id AND pr.user_id = v_actor;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_read', 'privacy_request', v_req.id, p_request);

    RETURN privacy_format_request(v_req);
END
$$;

CREATE FUNCTION privacy_download_export(p_file_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_file files%ROWTYPE;
    v_req privacy_requests%ROWTYPE;
    v_tombstoned boolean;
    v_privacy_withdrawn boolean;
    v_exists_own boolean;
BEGIN
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(false) s;

    SELECT * INTO v_file
    FROM files f
    WHERE f.id = p_file_id AND f.owner_id = v_actor AND f.purpose = 'privacy_export';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Check tombstone first (T17 restore defense).
    SELECT EXISTS (
        SELECT FROM privacy_tombstones t
        WHERE t.subject_user_id = v_actor
          AND (
              t.resource_type IN ('user', 'patient')
              OR (t.resource_type IN ('file', 'archive', 'attachment')
                  AND t.resource_ref IN (p_file_id::text, v_file.object_key))
          )
    ) INTO v_tombstoned;
    IF v_tombstoned OR v_file.purged_at IS NOT NULL OR v_file.scan_state <> 'accepted' THEN
        RAISE EXCEPTION 'expired';
    END IF;

    -- Check whether core privacy consent was withdrawn.
    SELECT coalesce((
        SELECT c.decision = 'withdrawn'
        FROM consents c
        WHERE c.patient_id = v_patient AND c.purpose = 'privacy'
        ORDER BY c.effective_at DESC, c.created_at DESC, c.id DESC
        LIMIT 1
    ), false) INTO v_privacy_withdrawn;
    IF v_privacy_withdrawn THEN
        RAISE EXCEPTION 'expired';
    END IF;

    -- Atomic single-use claim: PostgreSQL row lock ensures exact-1 winner under concurrent downloads.
    UPDATE privacy_requests
    SET download_consumed_at = v_now,
        updated_at = v_now,
        version = version + 1
    WHERE result_file_id = p_file_id
      AND user_id = v_actor
      AND kind = 'export'
      AND status IN ('ready', 'completed')
      AND download_consumed_at IS NULL
      AND download_expires_at IS NOT NULL
      AND download_expires_at > v_now
      AND archive_payload IS NOT NULL
    RETURNING * INTO v_req;

    IF NOT FOUND THEN
        SELECT EXISTS (
            SELECT FROM privacy_requests pr
            WHERE pr.result_file_id = p_file_id AND pr.user_id = v_actor
        ) INTO v_exists_own;
        IF v_exists_own THEN
            RAISE EXCEPTION 'expired';
        END IF;
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Audit decision WITHOUT storing any archive content in audit_logs.
    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_export_download', 'file', p_file_id, p_request);

    RETURN jsonb_build_object(
        'file_id', v_file.id,
        'privacy_request_id', v_req.id,
        'public_reference', v_req.public_reference,
        'mime', v_file.mime,
        'digest', v_file.digest,
        'consumed_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'archive', v_req.archive_payload
    );
END
$$;

CREATE FUNCTION privacy_reissue_export(p_req_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_now timestamptz := clock_timestamp();
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_req privacy_requests%ROWTYPE;
    v_payload jsonb;
    v_file_id uuid;
    v_obj_key text;
    v_digest text;
    v_tombstoned boolean;
BEGIN
    -- Fresh step-up verification is mandatory before reissuing any export download.
    SELECT s.actor_id, s.patient_id INTO v_actor, v_patient
    FROM privacy_resolve_patient(true) s;

    SELECT EXISTS (
        SELECT FROM privacy_tombstones t
        WHERE t.subject_user_id = v_actor AND t.resource_type IN ('user', 'patient')
    ) INTO v_tombstoned;
    IF v_tombstoned THEN
        RAISE EXCEPTION 'expired';
    END IF;

    SELECT * INTO v_req
    FROM privacy_requests pr
    WHERE pr.id = p_req_id AND pr.user_id = v_actor
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_req.kind <> 'export' OR v_req.status NOT IN ('ready', 'completed') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_export_reissue'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'privacy_request', privacy_format_request(v_req));
    END IF;

    -- Mark previous export file purged so old file ID can never be replayed.
    IF v_req.result_file_id IS NOT NULL THEN
        UPDATE files SET purged_at = v_now, updated_at = v_now
        WHERE id = v_req.result_file_id AND purged_at IS NULL;
    END IF;

    v_payload := privacy_build_export_payload(v_actor, v_patient);
    v_obj_key := 'privacy-exports/' || v_actor::text || '/' || replace(gen_random_uuid()::text, '-', '') || '.json';
    v_digest := encode(sha256(convert_to(v_payload::text, 'UTF8')), 'hex');

    INSERT INTO files (owner_id, object_key, purpose, mime, bytes, digest, scan_state, expires_at)
    VALUES (
        v_actor, v_obj_key, 'privacy_export', 'application/json',
        greatest(1, octet_length(v_payload::text)), v_digest, 'accepted', v_now + interval '24 hours'
    ) RETURNING id INTO v_file_id;

    UPDATE privacy_requests
    SET result_file_id = v_file_id,
        download_generated_at = v_now,
        download_expires_at = v_now + interval '24 hours',
        download_consumed_at = NULL,
        archive_payload = v_payload,
        verified_at = v_now,
        updated_at = v_now,
        version = version + 1
    WHERE id = v_req.id
    RETURNING * INTO v_req;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_export_reissue', v_key_digest, v_req_digest,
        v_req.id, 200, jsonb_build_object('result_file_id', v_file_id), v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_export_reissue', 'privacy_request', v_req.id, p_request);

    RETURN jsonb_build_object('replayed', false, 'status_code', 200, 'privacy_request', privacy_format_request(v_req));
END
$$;

CREATE FUNCTION privacy_admin_list_requests(p_status text, p_limit integer, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_limit integer := greatest(1, least(coalesce(p_limit, 30), 100));
    v_items jsonb := '[]'::jsonb;
    v_row privacy_requests%ROWTYPE;
    v_hold_count integer;
    v_visit_count integer;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    IF p_status IS NOT NULL AND p_status NOT IN (
        'submitted', 'in_review', 'ready', 'completed', 'partially_completed', 'deferred', 'rejected', 'withdrawn'
    ) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    FOR v_row IN
        SELECT * FROM privacy_requests pr
        WHERE (p_status IS NULL OR pr.status = p_status)
        ORDER BY pr.due_at ASC, pr.created_at ASC
        LIMIT v_limit
    LOOP
        SELECT count(*) INTO v_hold_count
        FROM legal_holds h
        WHERE h.subject_user_id = v_row.user_id AND h.released_at IS NULL;

        SELECT count(*) INTO v_visit_count
        FROM appointments a
        WHERE a.patient_id = v_row.patient_id
          AND a.status IN ('confirmed', 'checked_in', 'in_service')
          AND a.ends_at >= clock_timestamp();

        v_items := v_items || jsonb_build_array(
            privacy_format_request(v_row) || jsonb_build_object(
                'active_legal_holds_count', v_hold_count,
                'active_visits_count', v_visit_count
            )
        );
    END LOOP;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_read', 'privacy_request', NULL, p_request);

    RETURN jsonb_build_object('reviewer_id', v_actor, 'items', v_items);
END
$$;

CREATE FUNCTION privacy_admin_apply_decision(p_req_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_now timestamptz := clock_timestamp();
    v_decision text := btrim(coalesce(p_body->>'decision', ''));
    v_reason text := btrim(coalesce(p_body->>'reason', ''));
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_req privacy_requests%ROWTYPE;
    v_payload jsonb;
    v_file_id uuid;
    v_obj_key text;
    v_digest text;
    v_active_visits integer := 0;
    v_holds jsonb := '[]'::jsonb;
    v_hold_count integer := 0;
    v_file_hold_count integer := 0;
    v_primary_hold_id uuid;
    v_next_review timestamptz;
    v_purged_file record;
    v_opt_purpose text;
    v_max_eff timestamptz;
    v_eff timestamptz;
    v_new_status text;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    IF v_decision NOT IN ('approve', 'defer', 'reject')
       OR length(v_reason) < 3 OR length(v_reason) > 1000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_req FROM privacy_requests WHERE id = p_req_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_req.user_id = v_actor THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_decision_apply'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'privacy_request', privacy_format_request(v_req));
    END IF;

    IF v_req.status NOT IN ('submitted', 'in_review', 'deferred') THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF v_decision = 'defer' THEN
        UPDATE privacy_requests
        SET status = 'deferred', reviewer_id = v_actor, decision_reason = v_reason,
            updated_at = v_now, version = version + 1
        WHERE id = v_req.id RETURNING * INTO v_req;
    ELSIF v_decision = 'reject' THEN
        UPDATE privacy_requests
        SET status = 'rejected', reviewer_id = v_actor, decision_reason = v_reason,
            closed_at = v_now, updated_at = v_now, version = version + 1
        WHERE id = v_req.id RETURNING * INTO v_req;
    ELSIF v_req.kind = 'export' THEN
        v_payload := privacy_build_export_payload(v_req.user_id, v_req.patient_id);
        v_obj_key := 'privacy-exports/' || v_req.user_id::text || '/' || replace(gen_random_uuid()::text, '-', '') || '.json';
        v_digest := encode(sha256(convert_to(v_payload::text, 'UTF8')), 'hex');

        INSERT INTO files (owner_id, object_key, purpose, mime, bytes, digest, scan_state, expires_at)
        VALUES (
            v_req.user_id, v_obj_key, 'privacy_export', 'application/json',
            greatest(1, octet_length(v_payload::text)), v_digest, 'accepted', v_now + interval '24 hours'
        ) RETURNING id INTO v_file_id;

        UPDATE privacy_requests
        SET status = 'ready',
            reviewer_id = v_actor,
            decision_reason = v_reason,
            result_file_id = v_file_id,
            download_generated_at = v_now,
            download_expires_at = v_now + interval '24 hours',
            download_consumed_at = NULL,
            archive_payload = v_payload,
            updated_at = v_now,
            version = version + 1
        WHERE id = v_req.id RETURNING * INTO v_req;
    ELSIF v_req.kind = 'correction' THEN
        UPDATE privacy_requests
        SET status = 'completed', reviewer_id = v_actor, decision_reason = v_reason,
            closed_at = v_now, updated_at = v_now, version = version + 1
        WHERE id = v_req.id RETURNING * INTO v_req;
    ELSIF v_req.kind = 'erasure' THEN
        -- 1. Active confirmed/in-progress visits continue through clinic staff (never silently deleted).
        SELECT count(*) INTO v_active_visits
        FROM appointments a
        WHERE a.patient_id = v_req.patient_id
          AND a.status IN ('confirmed', 'checked_in', 'in_service')
          AND a.ends_at >= v_now;

        -- Cancel unconfirmed held proposals so no unconfirmed booking lingers after erasure.
        UPDATE appointments
        SET status = 'cancelled', hold_expires_at = NULL, updated_at = v_now, version = version + 1
        WHERE patient_id = v_req.patient_id AND status = 'held';

        -- 2. Inspect active legal holds scoped to this subject.
        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'hold_id', h.id,
            'resource_type', h.resource_type,
            'resource_id', h.resource_id,
            'authority_ref', h.authority_ref,
            'scope_reason', h.scope_reason,
            'review_at', to_char(h.review_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'explanation_en', 'Retained under active legal hold (' || h.authority_ref || ') for ' || h.resource_type || ' only; credentials, reminders, and staff browsing remain disabled.',
            'explanation_ar', 'تم الاحتفاظ بالسجل مؤقتاً بموجب حجز قانوني (' || h.authority_ref || ') لـ ' || h.resource_type || ' فقط، مع استمرار إيقاف الدخول والتذكيرات وتصفح الموظفين.'
        ) ORDER BY h.review_at ASC), '[]'::jsonb),
        count(*),
        min(h.review_at),
        (array_agg(h.id ORDER BY h.review_at ASC))[1]
        INTO v_holds, v_hold_count, v_next_review, v_primary_hold_id
        FROM legal_holds h
        WHERE h.subject_user_id = v_req.user_id AND h.released_at IS NULL;

        SELECT count(*) INTO v_file_hold_count
        FROM legal_holds h
        WHERE h.subject_user_id = v_req.user_id AND h.released_at IS NULL AND h.resource_type = 'file';

        -- 3. Revoke credentials, sessions, factors, challenges, pending outbox sends, optional consents & exports.
        UPDATE sessions SET revoked_at = v_now, updated_at = v_now
        WHERE user_id = v_req.user_id AND revoked_at IS NULL;

        UPDATE auth_factors SET revoked_at = v_now, secret_payload = NULL, updated_at = v_now
        WHERE user_id = v_req.user_id AND revoked_at IS NULL;

        UPDATE auth_challenges SET revoked_at = v_now, updated_at = v_now
        WHERE user_id = v_req.user_id AND revoked_at IS NULL;

        UPDATE outbox_events SET status = 'dead'
        WHERE aggregate_id IN (SELECT id FROM appointments WHERE patient_id = v_req.patient_id)
          AND status IN ('ready', 'leased');

        IF v_req.patient_id IS NOT NULL THEN
            FOREACH v_opt_purpose IN ARRAY ARRAY['reminders', 'clinic_updates', 'feedback'] LOOP
                SELECT max(c.effective_at) INTO v_max_eff
                FROM consents c WHERE c.patient_id = v_req.patient_id AND c.purpose = v_opt_purpose;
                v_eff := CASE WHEN v_max_eff IS NOT NULL AND v_max_eff >= v_now
                    THEN v_max_eff + interval '1 microsecond' ELSE v_now END;
                INSERT INTO consents (patient_id, actor_id, purpose, policy_version, decision, effective_at, proof_digest)
                VALUES (
                    v_req.patient_id, v_actor, v_opt_purpose, 'erasure-revocation', 'withdrawn', v_eff,
                    encode(sha256(convert_to(v_req.id::text || ':' || v_opt_purpose, 'UTF8')), 'hex')
                );
            END LOOP;
        END IF;

        -- Clear all prior export payloads & consume any open downloads for this user.
        UPDATE privacy_requests
        SET archive_payload = NULL,
            download_consumed_at = coalesce(download_consumed_at, v_now),
            updated_at = v_now,
            version = version + 1
        WHERE user_id = v_req.user_id AND kind = 'export';

        -- Purge all non-held files owned by the user and write tombstones for every file & archive key.
        FOR v_purged_file IN
            UPDATE files f
            SET purged_at = v_now, scan_state = 'rejected', updated_at = v_now
            WHERE f.owner_id = v_req.user_id
              AND f.purged_at IS NULL
              AND NOT EXISTS (
                  SELECT FROM legal_holds h
                  WHERE h.released_at IS NULL AND h.resource_type = 'file' AND h.resource_id = f.id
              )
            RETURNING f.id, f.object_key, f.purpose
        LOOP
            INSERT INTO privacy_tombstones (request_id, subject_user_id, resource_type, resource_ref, reason_code, erased_at)
            VALUES (v_req.id, v_req.user_id, 'file', v_purged_file.id::text, 'erasure_approved', v_now)
            ON CONFLICT (subject_user_id, resource_type, resource_ref) DO NOTHING;

            INSERT INTO privacy_tombstones (request_id, subject_user_id, resource_type, resource_ref, reason_code, erased_at)
            VALUES (
                v_req.id, v_req.user_id,
                CASE WHEN v_purged_file.purpose = 'privacy_export' THEN 'archive' ELSE 'attachment' END,
                v_purged_file.object_key, 'erasure_approved', v_now
            )
            ON CONFLICT (subject_user_id, resource_type, resource_ref) DO NOTHING;
        END LOOP;

        -- Durable subject & search/retrieval index tombstones (T17 backup restore replay).
        INSERT INTO privacy_tombstones (request_id, subject_user_id, resource_type, resource_ref, reason_code, erased_at)
        VALUES
            (v_req.id, v_req.user_id, 'user', v_req.user_id::text, 'erasure_approved', v_now),
            (v_req.id, v_req.user_id, 'retrieval_entry', 'user:' || v_req.user_id::text, 'erasure_approved', v_now)
        ON CONFLICT (subject_user_id, resource_type, resource_ref) DO NOTHING;

        IF v_req.patient_id IS NOT NULL THEN
            INSERT INTO privacy_tombstones (request_id, subject_user_id, resource_type, resource_ref, reason_code, erased_at)
            VALUES
                (v_req.id, v_req.user_id, 'patient', v_req.patient_id::text, 'erasure_approved', v_now),
                (v_req.id, v_req.user_id, 'search_index', 'patient:' || v_req.patient_id::text, 'erasure_approved', v_now)
            ON CONFLICT (subject_user_id, resource_type, resource_ref) DO NOTHING;
        END IF;

        -- Erase PII on user & patient rows while keeping referential integrity for active visits & held records.
        UPDATE users
        SET status = 'erased', auth_version = auth_version + 1, password_hash = NULL,
            email = NULL, phone = NULL, display_name = 'Erased Subject', updated_at = v_now
        WHERE id = v_req.user_id;

        IF v_req.patient_id IS NOT NULL THEN
            UPDATE patients
            SET status = 'erased', display_name = 'Erased Subject', birth_date = NULL, updated_at = v_now
            WHERE id = v_req.patient_id;
        END IF;

        -- 4. Populate all 7 copy paths in privacy_erasure_ledger.
        INSERT INTO privacy_erasure_ledger (
            privacy_request_id, subject_user_id, copy_path, copy_state, owner_role, hold_id, next_review_at, reason
        ) VALUES
            (v_req.id, v_req.user_id, 'live_db',
                CASE WHEN v_hold_count > 0 THEN 'restricted_by_hold' ELSE 'erased' END,
                'platform_privacy_officer',
                CASE WHEN v_hold_count > 0 THEN v_primary_hold_id END,
                CASE WHEN v_hold_count > 0 THEN v_next_review END,
                CASE WHEN v_hold_count > 0
                    THEN 'PII erased; matching legal-hold obligation restricted until hold release.'
                    ELSE 'Subject PII erased and credentials revoked in primary database.' END),
            (v_req.id, v_req.user_id, 'replicas',
                CASE WHEN v_hold_count > 0 THEN 'restricted_by_hold' ELSE 'erased' END,
                'platform_database_owner',
                CASE WHEN v_hold_count > 0 THEN v_primary_hold_id END,
                CASE WHEN v_hold_count > 0 THEN v_next_review END,
                CASE WHEN v_hold_count > 0
                    THEN 'Replica mirrors primary erasure; held evidence restricted only.'
                    ELSE 'Replica stream reflects primary erasure.' END),
            (v_req.id, v_req.user_id, 'search_indexes', 'erased', 'platform_search_owner', NULL, NULL,
                'Search and retrieval index entries tombstoned; legal holds never permit staff browsing.'),
            (v_req.id, v_req.user_id, 'delivery_queues', 'erased', 'platform_messaging_owner', NULL, NULL,
                'Pending sends cancelled and optional consents withdrawn; legal holds never restore reminders.'),
            (v_req.id, v_req.user_id, 'files',
                CASE WHEN v_file_hold_count > 0 THEN 'restricted_by_hold' ELSE 'erased' END,
                'platform_storage_owner',
                CASE WHEN v_file_hold_count > 0 THEN v_primary_hold_id END,
                CASE WHEN v_file_hold_count > 0 THEN v_next_review END,
                CASE WHEN v_file_hold_count > 0
                    THEN 'Non-held files purged and tombstoned; held file restricted.'
                    ELSE 'Owned files and attachments purged and tombstoned.' END),
            (v_req.id, v_req.user_id, 'exports', 'erased', 'platform_privacy_officer', NULL, NULL,
                'Prior export archives wiped, consumed, and tombstoned.'),
            (v_req.id, v_req.user_id, 'backup_restore',
                CASE WHEN v_hold_count > 0 THEN 'restricted_by_hold' ELSE 'erased' END,
                'platform_recovery_owner',
                CASE WHEN v_hold_count > 0 THEN v_primary_hold_id END,
                CASE WHEN v_hold_count > 0 THEN v_next_review END,
                'Durable tombstones registered for mandatory post-restore replay (T17).');

        v_new_status := CASE WHEN v_hold_count > 0 THEN 'partially_completed' ELSE 'completed' END;

        UPDATE privacy_requests
        SET status = v_new_status,
            reviewer_id = v_actor,
            decision_reason = v_reason,
            partial_result = jsonb_build_object(
                'active_visits_protected', v_active_visits,
                'care_continuity_en', CASE WHEN v_active_visits > 0
                    THEN 'Active confirmed visits remain coordinated through clinic staff while self-service access is revoked.'
                    ELSE 'No active visits required staff continuity handoff.' END,
                'care_continuity_ar', CASE WHEN v_active_visits > 0
                    THEN 'تستمر رعاية المواعيد المؤكدة النشطة من خلال فريق العيادة رغم إيقاف الدخول الذاتي.'
                    ELSE 'لا توجد مواعيد نشطة تتطلب استمرار رعاية.' END,
                'credentials_revoked', true,
                'reminders_disabled', true,
                'retained_items', v_holds
            ),
            closed_at = v_now,
            updated_at = v_now,
            version = version + 1
        WHERE id = v_req.id RETURNING * INTO v_req;

        PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_erasure_execute', 'privacy_request', v_req.id, p_request);
    END IF;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_decision_apply', v_key_digest, v_req_digest,
        v_req.id, 200, jsonb_build_object('status', v_req.status), v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_decision_apply', 'privacy_request', v_req.id, p_request);

    RETURN jsonb_build_object('replayed', false, 'status_code', 200, 'privacy_request', privacy_format_request(v_req));
END
$$;

CREATE FUNCTION privacy_admin_list_holds(p_include_released boolean, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_items jsonb := '[]'::jsonb;
    v_row legal_holds%ROWTYPE;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    FOR v_row IN
        SELECT * FROM legal_holds h
        WHERE (coalesce(p_include_released, false) OR h.released_at IS NULL)
        ORDER BY h.review_at ASC, h.created_at DESC
    LOOP
        v_items := v_items || jsonb_build_array(privacy_format_hold(v_row));
    END LOOP;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_read', 'legal_hold', NULL, p_request);

    RETURN jsonb_build_object('reviewer_id', v_actor, 'items', v_items);
END
$$;

CREATE FUNCTION privacy_admin_create_hold(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_now timestamptz := clock_timestamp();
    v_clinic_id uuid := NULLIF(p_body->>'clinic_id', '')::uuid;
    v_subject_user_id uuid := NULLIF(p_body->>'subject_user_id', '')::uuid;
    v_resource_type text := btrim(coalesce(p_body->>'resource_type', ''));
    v_resource_id uuid := NULLIF(p_body->>'resource_id', '')::uuid;
    v_authority_ref text := btrim(coalesce(p_body->>'authority_ref', ''));
    v_scope_reason text := btrim(coalesce(p_body->>'scope_reason', ''));
    v_review_at timestamptz := NULLIF(p_body->>'review_at', '')::timestamptz;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_hold legal_holds%ROWTYPE;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    IF v_resource_type NOT IN ('invoice', 'billing_record', 'appointment', 'patient', 'file', 'support_ticket', 'privacy_request')
       OR v_resource_id IS NULL
       OR length(v_authority_ref) < 2 OR length(v_authority_ref) > 200
       OR length(v_scope_reason) < 3 OR length(v_scope_reason) > 1000
       OR v_review_at IS NULL OR v_review_at <= v_now THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    IF v_clinic_id IS NOT NULL AND NOT EXISTS (SELECT FROM clinics WHERE id = v_clinic_id) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_subject_user_id IS NOT NULL AND NOT EXISTS (SELECT FROM users WHERE id = v_subject_user_id) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'resource_id', ik.resource_id)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_hold_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_hold FROM legal_holds WHERE id = (v_replay->>'resource_id')::uuid;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'legal_hold', privacy_format_hold(v_hold));
    END IF;

    INSERT INTO legal_holds (
        clinic_id, subject_user_id, resource_type, resource_id,
        authority_ref, scope_reason, authorized_by, review_at
    ) VALUES (
        v_clinic_id, v_subject_user_id, v_resource_type, v_resource_id,
        v_authority_ref, v_scope_reason, v_actor, v_review_at
    ) RETURNING * INTO v_hold;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_hold_create', v_key_digest, v_req_digest,
        v_hold.id, 201, jsonb_build_object('hold_id', v_hold.id), v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, v_clinic_id, NULL, 'privacy_hold_create', 'legal_hold', v_hold.id, p_request);

    RETURN jsonb_build_object('replayed', false, 'status_code', 201, 'legal_hold', privacy_format_hold(v_hold));
END
$$;

CREATE FUNCTION privacy_admin_release_hold(p_hold_id uuid, p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_now timestamptz := clock_timestamp();
    v_reason text := btrim(coalesce(p_body->>'release_reason', ''));
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_hold legal_holds%ROWTYPE;
    v_remaining_holds integer := 0;
    v_reevaluated integer := 0;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    IF length(v_reason) < 3 OR length(v_reason) > 1000 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_hold FROM legal_holds WHERE id = p_hold_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_hold_release'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'legal_hold', privacy_format_hold(v_hold));
    END IF;

    IF v_hold.released_at IS NOT NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    UPDATE legal_holds
    SET released_at = v_now,
        released_by = v_actor,
        release_reason = v_reason,
        updated_at = v_now,
        version = version + 1
    WHERE id = v_hold.id
    RETURNING * INTO v_hold;

    -- Policy re-evaluation on hold release: release restricted erasure ledger rows if no other active hold remains.
    IF v_hold.subject_user_id IS NOT NULL THEN
        SELECT count(*) INTO v_remaining_holds
        FROM legal_holds h
        WHERE h.subject_user_id = v_hold.subject_user_id AND h.released_at IS NULL;

        IF v_remaining_holds = 0 THEN
            UPDATE privacy_erasure_ledger
            SET copy_state = 'released_eligible',
                hold_id = NULL,
                next_review_at = NULL,
                reason = 'Legal hold released (' || v_hold.authority_ref || '); eligible for policy purge.',
                updated_at = v_now,
                version = version + 1
            WHERE subject_user_id = v_hold.subject_user_id
              AND copy_state = 'restricted_by_hold';
            GET DIAGNOSTICS v_reevaluated = ROW_COUNT;

            UPDATE privacy_requests
            SET status = 'completed',
                partial_result = partial_result || jsonb_build_object(
                    'retained_items', '[]'::jsonb,
                    'hold_released_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                    'policy_reevaluated', true
                ),
                updated_at = v_now,
                version = version + 1
            WHERE user_id = v_hold.subject_user_id
              AND kind = 'erasure'
              AND status = 'partially_completed';
        END IF;
    END IF;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_hold_release', v_key_digest, v_req_digest,
        v_hold.id, 200, jsonb_build_object('reevaluated_ledger_rows', v_reevaluated), v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, v_hold.clinic_id, NULL, 'privacy_hold_release', 'legal_hold', v_hold.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 200,
        'legal_hold', privacy_format_hold(v_hold),
        'policy_reevaluation', jsonb_build_object(
            'remaining_active_holds', v_remaining_holds,
            'ledger_rows_released', v_reevaluated
        )
    );
END
$$;

CREATE FUNCTION privacy_admin_list_retention_rules(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_items jsonb;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', rr.id,
        'clinic_id', rr.clinic_id,
        'class', rr.class,
        'purpose', rr.purpose,
        'days', rr.days,
        'disposition', rr.disposition,
        'd04_approved', rr.d04_approved,
        'approved_by', rr.approved_by,
        'valid_from', to_char(rr.valid_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'valid_until', CASE WHEN rr.valid_until IS NOT NULL
            THEN to_char(rr.valid_until AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
    ) ORDER BY rr.class, rr.purpose, rr.valid_from DESC), '[]'::jsonb)
    INTO v_items
    FROM retention_rules rr;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_request_read', 'retention_rule', NULL, p_request);

    RETURN jsonb_build_object(
        'reviewer_id', v_actor,
        'd04_production_purge_blocked', true,
        'd04_notice_en', 'Production automated expiry schedules remain blocked until Risk Register decision D04 approves each retention class and region.',
        'd04_notice_ar', 'جداول المسح التلقائي الإنتاجية متوقفة حتى اعتماد قرار D04 لكل فئة بيانات والمنطقة القانونية.',
        'items', v_items
    );
END
$$;

CREATE FUNCTION privacy_admin_create_retention_rule(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_now timestamptz := clock_timestamp();
    v_clinic_id uuid := NULLIF(p_body->>'clinic_id', '')::uuid;
    v_class text := btrim(coalesce(p_body->>'class', ''));
    v_purpose text := btrim(coalesce(p_body->>'purpose', ''));
    v_days integer := NULLIF(p_body->>'days', '')::integer;
    v_disposition text := btrim(coalesce(p_body->>'disposition', ''));
    v_valid_from timestamptz := NULLIF(p_body->>'valid_from', '')::timestamptz;
    v_valid_until timestamptz := NULLIF(p_body->>'valid_until', '')::timestamptz;
    v_key_digest text := coalesce(p_body->>'key_digest', '');
    v_req_digest text := coalesce(p_body->>'request_digest', '');
    v_replay jsonb;
    v_rule retention_rules%ROWTYPE;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    IF v_class NOT IN ('I', 'A', 'D', 'M', 'S', 'J', 'clinical_record', 'billing_invoice', 'export_archive', 'support_case')
       OR length(v_purpose) < 2 OR length(v_purpose) > 120
       OR (v_days IS NOT NULL AND v_days <= 0)
       OR v_disposition NOT IN ('erase', 'anonymize', 'archive_restricted', 'retain_under_hold')
       OR v_valid_from IS NULL
       OR (v_valid_until IS NOT NULL AND v_valid_until <= v_valid_from) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    IF v_clinic_id IS NOT NULL AND NOT EXISTS (SELECT FROM clinics WHERE id = v_clinic_id) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT jsonb_build_object('request_digest', ik.request_digest, 'resource_id', ik.resource_id)
    INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id IS NULL
      AND ik.actor_id = v_actor
      AND ik.operation = 'privacy_retention_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now;
    IF v_replay IS NOT NULL THEN
        IF v_replay->>'request_digest' <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_rule FROM retention_rules WHERE id = (v_replay->>'resource_id')::uuid;
        RETURN jsonb_build_object(
            'replayed', true, 'status_code', 200,
            'retention_rule', jsonb_build_object(
                'id', v_rule.id, 'clinic_id', v_rule.clinic_id, 'class', v_rule.class,
                'purpose', v_rule.purpose, 'days', v_rule.days, 'disposition', v_rule.disposition,
                'd04_approved', v_rule.d04_approved,
                'valid_from', to_char(v_rule.valid_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                'valid_until', CASE WHEN v_rule.valid_until IS NOT NULL
                    THEN to_char(v_rule.valid_until AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
            )
        );
    END IF;

    INSERT INTO retention_rules (
        clinic_id, scope_key, class, purpose, days, disposition,
        d04_approved, approved_by, valid_from, valid_until
    ) VALUES (
        v_clinic_id, coalesce(v_clinic_id, '00000000-0000-0000-0000-000000000000'::uuid),
        v_class, v_purpose, v_days, v_disposition,
        false, v_actor, v_valid_from, v_valid_until
    ) RETURNING * INTO v_rule;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        NULL, NULL, v_actor, 'privacy_retention_create', v_key_digest, v_req_digest,
        v_rule.id, 201, jsonb_build_object('rule_id', v_rule.id), v_now + interval '48 hours'
    );

    PERFORM privacy_audit_allow(v_actor, v_clinic_id, NULL, 'privacy_retention_create', 'retention_rule', v_rule.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'retention_rule', jsonb_build_object(
            'id', v_rule.id, 'clinic_id', v_rule.clinic_id, 'class', v_rule.class,
            'purpose', v_rule.purpose, 'days', v_rule.days, 'disposition', v_rule.disposition,
            'd04_approved', v_rule.d04_approved,
            'valid_from', to_char(v_rule.valid_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'valid_until', CASE WHEN v_rule.valid_until IS NOT NULL
                THEN to_char(v_rule.valid_until AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
        )
    );
END
$$;

CREATE FUNCTION privacy_admin_replay_tombstones(p_body jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_now timestamptz := clock_timestamp();
    v_subject_filter uuid := NULLIF(p_body->>'subject_user_id', '')::uuid;
    v_tomb privacy_tombstones%ROWTYPE;
    v_replayed_count integer := 0;
    v_files_repurged integer := 0;
    v_exports_rewiped integer := 0;
    v_subjects_reerased integer := 0;
    v_denied_refs jsonb := '[]'::jsonb;
    v_retained_holds jsonb := '[]'::jsonb;
    v_rows integer;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    FOR v_tomb IN
        SELECT * FROM privacy_tombstones t
        WHERE (v_subject_filter IS NULL OR t.subject_user_id = v_subject_filter)
        ORDER BY t.created_at ASC
        FOR UPDATE
    LOOP
        v_replayed_count := v_replayed_count + 1;

        IF v_tomb.resource_type = 'file' THEN
            UPDATE files
            SET purged_at = coalesce(purged_at, v_now), scan_state = 'rejected', updated_at = v_now
            WHERE id::text = v_tomb.resource_ref
              AND (purged_at IS NULL OR scan_state <> 'rejected')
              AND NOT EXISTS (
                  SELECT FROM legal_holds h
                  WHERE h.released_at IS NULL AND h.resource_type = 'file' AND h.resource_id = files.id
              );
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            v_files_repurged := v_files_repurged + v_rows;
        ELSIF v_tomb.resource_type IN ('archive', 'attachment') THEN
            UPDATE files
            SET purged_at = coalesce(purged_at, v_now), scan_state = 'rejected', updated_at = v_now
            WHERE object_key = v_tomb.resource_ref
              AND (purged_at IS NULL OR scan_state <> 'rejected')
              AND NOT EXISTS (
                  SELECT FROM legal_holds h
                  WHERE h.released_at IS NULL AND h.resource_type = 'file' AND h.resource_id = files.id
              );
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            v_files_repurged := v_files_repurged + v_rows;
        ELSIF v_tomb.resource_type = 'user' THEN
            UPDATE users
            SET status = 'erased', password_hash = NULL, email = NULL, phone = NULL,
                display_name = 'Erased Subject', updated_at = v_now
            WHERE id = v_tomb.subject_user_id
              AND (status <> 'erased' OR email IS NOT NULL OR phone IS NOT NULL OR password_hash IS NOT NULL);
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            v_subjects_reerased := v_subjects_reerased + v_rows;

            UPDATE sessions SET revoked_at = coalesce(revoked_at, v_now), updated_at = v_now
            WHERE user_id = v_tomb.subject_user_id AND revoked_at IS NULL;

            UPDATE privacy_requests
            SET archive_payload = NULL,
                download_consumed_at = coalesce(download_consumed_at, v_now),
                updated_at = v_now,
                version = version + 1
            WHERE user_id = v_tomb.subject_user_id
              AND kind = 'export'
              AND (archive_payload IS NOT NULL OR download_consumed_at IS NULL);
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            v_exports_rewiped := v_exports_rewiped + v_rows;
        ELSIF v_tomb.resource_type = 'patient' THEN
            UPDATE patients
            SET status = 'erased', display_name = 'Erased Subject', birth_date = NULL, updated_at = v_now
            WHERE id::text = v_tomb.resource_ref
              AND (status <> 'erased' OR birth_date IS NOT NULL OR display_name <> 'Erased Subject');
            GET DIAGNOSTICS v_rows = ROW_COUNT;
            v_subjects_reerased := v_subjects_reerased + v_rows;
        END IF;

        v_denied_refs := v_denied_refs || jsonb_build_array(jsonb_build_object(
            'resource_type', v_tomb.resource_type,
            'resource_ref', v_tomb.resource_ref,
            'status', 'denied_by_tombstone'
        ));

        UPDATE privacy_tombstones
        SET last_replayed_at = v_now, replay_count = replay_count + 1
        WHERE id = v_tomb.id;
    END LOOP;

    -- Update backup_restore ledger entry when tombstones are replayed.
    UPDATE privacy_erasure_ledger
    SET copy_state = CASE
            WHEN EXISTS (
                SELECT FROM legal_holds h
                WHERE h.subject_user_id = privacy_erasure_ledger.subject_user_id AND h.released_at IS NULL
            ) THEN 'restricted_by_hold'
            ELSE 'replayed_denied'
        END,
        updated_at = v_now,
        version = version + 1
    WHERE copy_path = 'backup_restore'
      AND (v_subject_filter IS NULL OR subject_user_id = v_subject_filter);

    -- Report any active holds that remain restricted & explained after restore replay.
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'hold_id', h.id,
        'resource_type', h.resource_type,
        'resource_id', h.resource_id,
        'authority_ref', h.authority_ref,
        'scope_reason', h.scope_reason,
        'status', 'restricted_by_hold'
    ) ORDER BY h.review_at ASC), '[]'::jsonb)
    INTO v_retained_holds
    FROM legal_holds h
    WHERE h.released_at IS NULL
      AND (v_subject_filter IS NULL OR h.subject_user_id = v_subject_filter);

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_tombstone_replay', 'erasure_tombstone', v_subject_filter, p_request);

    RETURN jsonb_build_object(
        'replayed_tombstones', v_replayed_count,
        'files_repurged', v_files_repurged,
        'exports_rewiped', v_exports_rewiped,
        'subjects_reerased', v_subjects_reerased,
        'denied_refs', v_denied_refs,
        'retained_under_hold', v_retained_holds,
        'replayed_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION privacy_admin_check_retrieval_access(
    p_resource_type text, p_resource_ref text, p_subject_user_id uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_hold legal_holds%ROWTYPE;
    v_tomb privacy_tombstones%ROWTYPE;
BEGIN
    SELECT * INTO v_tomb
    FROM privacy_tombstones t
    WHERE (t.resource_type = p_resource_type AND t.resource_ref = p_resource_ref)
       OR (p_subject_user_id IS NOT NULL AND t.subject_user_id = p_subject_user_id
           AND t.resource_type IN ('user', 'patient')
           AND p_resource_type IN ('archive', 'attachment', 'file', 'search_index', 'retrieval_entry'))
    LIMIT 1;
    IF FOUND THEN
        RETURN jsonb_build_object(
            'allowed', false,
            'reason', 'denied_by_tombstone',
            'tombstone_id', v_tomb.id,
            'erased_at', to_char(v_tomb.erased_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        );
    END IF;

    SELECT * INTO v_hold
    FROM legal_holds h
    WHERE h.released_at IS NULL
      AND h.resource_type = p_resource_type
      AND h.resource_id::text = p_resource_ref
    LIMIT 1;
    IF FOUND THEN
        RETURN jsonb_build_object(
            'allowed', false,
            'reason', 'restricted_by_hold',
            'hold_id', v_hold.id,
            'authority_ref', v_hold.authority_ref,
            'scope_reason', v_hold.scope_reason,
            'review_at', to_char(v_hold.review_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        );
    END IF;

    RETURN jsonb_build_object('allowed', true, 'reason', 'permitted');
END
$$;

CREATE FUNCTION privacy_admin_list_audit(p_limit integer, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 200));
    v_items jsonb;
BEGIN
    SELECT r.actor_id INTO v_actor FROM privacy_resolve_reviewer(true) r;

    PERFORM privacy_audit_allow(v_actor, NULL, NULL, 'privacy_audit_read', 'privacy_request', NULL, p_request);

    -- Strictly minimal structured audit fields only (zero archive contents, zero email/phone/PII).
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', a.id,
        'created_at', to_char(a.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'actor_id', a.actor_id,
        'clinic_id', a.clinic_id,
        'action', a.action,
        'resource_type', a.resource_type,
        'resource_id', a.resource_id,
        'result', a.result,
        'reason_code', a.reason_code,
        'request_id', a.request_id
    ) ORDER BY a.created_at DESC, a.id DESC), '[]'::jsonb)
    INTO v_items
    FROM (
        SELECT * FROM audit_logs
        WHERE action IN (
            'privacy_request_create', 'privacy_request_read', 'privacy_export_download',
            'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct',
            'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
            'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay',
            'privacy_audit_read'
        )
        ORDER BY created_at DESC, id DESC
        LIMIT v_limit
    ) a;

    RETURN jsonb_build_object('reviewer_id', v_actor, 'items', v_items);
END
$$;
