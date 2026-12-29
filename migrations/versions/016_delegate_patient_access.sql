-- Feature 018 (PAT-03): Patient saved doctors (P05), reviewed family delegations (P04),
-- delegated booking & read/cancel boundaries, erasure cleanup triggers and append-only audit.

-- =============================================================================
-- 1. Extend files purpose constraint for delegation evidence documents
-- =============================================================================

ALTER TABLE files DROP CONSTRAINT files_purpose_check;
ALTER TABLE files ADD CONSTRAINT files_purpose_check CHECK (
    purpose IN (
        'clinic_license', 'founder_id', 'doctor_license', 'qualification_proof', 'doctor_portrait',
        'privacy_export', 'privacy_attachment', 'delegation_evidence'
    )
);

-- =============================================================================
-- 2. Rights validation helper (immutable for table CHECK constraint)
-- =============================================================================

CREATE FUNCTION delegation_rights_valid(p_rights jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT p_rights IS NOT NULL
       AND jsonb_typeof(p_rights) = 'array'
       AND jsonb_array_length(p_rights) BETWEEN 1 AND 4
       AND NOT EXISTS (
           SELECT 1
           FROM jsonb_array_elements(p_rights) e
           WHERE jsonb_typeof(e) <> 'string'
              OR (e #>> '{}') NOT IN ('view', 'book', 'reschedule', 'cancel')
       )
       AND (
           SELECT count(DISTINCT (e #>> '{}'))
           FROM jsonb_array_elements(p_rights) e
       ) = jsonb_array_length(p_rights)
$$;

-- =============================================================================
-- 3. Canonical Feature 018 tables (forced RLS, zero direct runtime SELECT)
-- =============================================================================

CREATE TABLE favorites (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id uuid NOT NULL REFERENCES patients (id),
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    UNIQUE (patient_id, doctor_id)
);
CREATE INDEX ix_favorites_patient_created ON favorites (patient_id, created_at DESC, id DESC);

CREATE TABLE patient_delegations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id uuid NOT NULL REFERENCES patients (id),
    delegate_id uuid NOT NULL REFERENCES users (id),
    requested_by uuid NOT NULL REFERENCES users (id),
    authority text NOT NULL CHECK (
        authority IN ('parent_guardian', 'caregiver', 'family_member', 'power_of_attorney')
    ),
    rights jsonb NOT NULL CHECK (delegation_rights_valid(rights)),
    evidence_file_id uuid NOT NULL REFERENCES files (id),
    status text NOT NULL DEFAULT 'pending_review' CHECK (
        status IN ('pending_review', 'active', 'declined', 'revoked', 'expired')
    ),
    reviewer_id uuid REFERENCES users (id),
    reviewed_at timestamptz,
    reason_code text CHECK (reason_code IS NULL OR length(btrim(reason_code)) BETWEEN 1 AND 120),
    valid_from timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    revoked_by uuid REFERENCES users (id),
    key_digest text CHECK (key_digest IS NULL OR key_digest ~ '^[0-9a-f]{64}$'),
    request_digest text CHECK (request_digest IS NULL OR request_digest ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    CHECK (valid_from < expires_at),
    CHECK (status <> 'active' OR (reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL)),
    CHECK (reviewer_id IS NULL OR (reviewer_id <> requested_by AND reviewer_id <> delegate_id)),
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL)),
    UNIQUE (patient_id, delegate_id, valid_from)
);
CREATE UNIQUE INDEX uq_patient_delegations_active_pair
    ON patient_delegations (patient_id, delegate_id)
    WHERE status = 'active' AND revoked_at IS NULL;
CREATE UNIQUE INDEX uq_patient_delegations_idempotency
    ON patient_delegations (requested_by, key_digest)
    WHERE key_digest IS NOT NULL;
CREATE INDEX ix_patient_delegations_delegate_expires
    ON patient_delegations (delegate_id, expires_at);
CREATE INDEX ix_patient_delegations_patient_status
    ON patient_delegations (patient_id, status);

CREATE TABLE delegation_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor_id uuid REFERENCES users (id),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    delegation_id uuid,
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    action text NOT NULL CHECK (action IN (
        'favorite_list', 'favorite_add', 'favorite_remove',
        'delegation_list', 'delegation_request', 'delegation_approve',
        'delegation_decline', 'delegation_revoke', 'delegation_erasure_cleanup',
        'delegated_booking_create', 'delegated_visits_list',
        'delegated_visit_read', 'delegated_visit_cancel'
    )),
    resource_type text NOT NULL CHECK (resource_type IN ('favorite', 'delegation', 'appointment')),
    resource_id uuid,
    result text NOT NULL CHECK (result IN ('allow', 'deny')),
    reason_code text,
    CHECK (result <> 'deny' OR resource_id IS NULL),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);
CREATE INDEX ix_delegation_audit_request ON delegation_audit (request_id);
CREATE INDEX ix_delegation_audit_actor ON delegation_audit (actor_id, created_at DESC);

CREATE TRIGGER append_only_delegation_audit BEFORE UPDATE OR DELETE ON delegation_audit
FOR EACH ROW EXECUTE FUNCTION protect_audit();
CREATE TRIGGER append_only_delegation_audit_truncate BEFORE TRUNCATE ON delegation_audit
FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

-- =============================================================================
-- 4. Erasure cleanup hooks (remove favorites & revoke grants without touching historic appointments.actor_id)
-- =============================================================================

CREATE FUNCTION delegation_cleanup_on_patient_erasure() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_now timestamptz := clock_timestamp();
    v_revoked integer := 0;
BEGIN
    DELETE FROM favorites WHERE patient_id = NEW.id;

    UPDATE patient_delegations
    SET status = 'revoked',
        revoked_at = coalesce(revoked_at, v_now),
        reason_code = coalesce(reason_code, 'patient_erased'),
        updated_at = v_now,
        version = version + 1
    WHERE patient_id = NEW.id
      AND status IN ('pending_review', 'active')
      AND revoked_at IS NULL;
    GET DIAGNOSTICS v_revoked = ROW_COUNT;

    IF v_revoked > 0 THEN
        INSERT INTO delegation_audit (
            actor_id, request_id, action, resource_type, resource_id, result, reason_code
        ) VALUES (
            NULL, 'erasure-' || substr(replace(NEW.id::text, '-', ''), 1, 16),
            'delegation_erasure_cleanup', 'delegation', NEW.id, 'allow', 'patient_erased'
        );
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_delegation_patient_erasure
AFTER UPDATE OF status ON patients
FOR EACH ROW
WHEN (NEW.status = 'erased' AND OLD.status IS DISTINCT FROM 'erased')
EXECUTE FUNCTION delegation_cleanup_on_patient_erasure();

CREATE FUNCTION delegation_cleanup_on_user_erasure() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_now timestamptz := clock_timestamp();
    v_revoked integer := 0;
BEGIN
    UPDATE patient_delegations
    SET status = 'revoked',
        revoked_at = coalesce(revoked_at, v_now),
        reason_code = coalesce(reason_code, 'delegate_erased'),
        updated_at = v_now,
        version = version + 1
    WHERE delegate_id = NEW.id
      AND status IN ('pending_review', 'active')
      AND revoked_at IS NULL;
    GET DIAGNOSTICS v_revoked = ROW_COUNT;

    IF v_revoked > 0 THEN
        INSERT INTO delegation_audit (
            actor_id, request_id, action, resource_type, resource_id, result, reason_code
        ) VALUES (
            NULL, 'erasure-' || substr(replace(NEW.id::text, '-', ''), 1, 16),
            'delegation_erasure_cleanup', 'delegation', NEW.id, 'allow', 'delegate_erased'
        );
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_delegation_user_erasure
AFTER UPDATE OF status ON users
FOR EACH ROW
WHEN (NEW.status = 'erased' AND OLD.status IS DISTINCT FROM 'erased')
EXECUTE FUNCTION delegation_cleanup_on_user_erasure();

-- =============================================================================
-- 5. Internal helpers (all prefixed delegation_)
-- =============================================================================

CREATE FUNCTION delegation_audit_append(
    p_actor uuid,
    p_clinic uuid,
    p_branch uuid,
    p_delegation uuid,
    p_action text,
    p_resource_type text,
    p_resource_id uuid,
    p_request text,
    p_result text,
    p_reason text
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO delegation_audit (
        actor_id, clinic_id, branch_id, delegation_id, request_id,
        action, resource_type, resource_id, result, reason_code
    ) VALUES (
        p_actor, p_clinic, p_branch, p_delegation, p_request,
        p_action, p_resource_type,
        CASE WHEN p_result = 'deny' THEN NULL ELSE p_resource_id END,
        p_result, p_reason
    )
$$;

CREATE FUNCTION delegation_resolve_patient()
RETURNS TABLE(actor_id uuid, patient_id uuid, display_name text)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_user_name text;
    v_patient uuid;
    v_patient_name text;
BEGIN
    SELECT i.actor_id, i.audience, u.display_name
    INTO v_actor, v_audience, v_user_name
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
    SELECT p.id, p.display_name INTO v_patient, v_patient_name
    FROM patients p
    WHERE p.user_id = v_actor AND p.status = 'active';
    IF v_patient IS NULL THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    RETURN QUERY SELECT v_actor, v_patient, coalesce(nullif(btrim(v_patient_name), ''), v_user_name);
END
$$;

CREATE FUNCTION delegation_resolve_reviewer()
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
    IF v_mfa IS NULL OR v_mfa < clock_timestamp() - interval '15 minutes' THEN
        RAISE EXCEPTION 'mfa_required';
    END IF;
    RETURN QUERY SELECT v_actor, v_mfa;
END
$$;

CREATE FUNCTION delegation_doctor_published_summary(p_doctor uuid, p_now timestamptz)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_doc doctors%ROWTYPE;
    v_clinic_id uuid;
    v_preview jsonb;
    v_branch jsonb;
    v_doc_entry jsonb;
    v_svc jsonb;
    v_places jsonb := '[]'::jsonb;
    v_specs jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_doc FROM doctors WHERE id = p_doctor AND status = 'verified';
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    FOR v_clinic_id IN
        SELECT DISTINCT db.clinic_id
        FROM doctor_branches db
        JOIN clinics c ON c.id = db.clinic_id AND c.status = 'active'
        WHERE db.doctor_id = p_doctor AND db.status = 'active'
        ORDER BY db.clinic_id
    LOOP
        BEGIN
            v_preview := directory_public_preview(v_clinic_id, 'en-EG', p_now);
        EXCEPTION WHEN raise_exception THEN
            CONTINUE;
        END;

        FOR v_branch IN SELECT value FROM jsonb_array_elements(v_preview->'branches') LOOP
            FOR v_doc_entry IN SELECT value FROM jsonb_array_elements(v_branch->'doctors') LOOP
                IF (v_doc_entry->>'doctor_id')::uuid = p_doctor THEN
                    IF jsonb_array_length(v_specs) = 0 AND jsonb_typeof(v_doc_entry->'specializations') = 'array' THEN
                        v_specs := v_doc_entry->'specializations';
                    END IF;
                    FOR v_svc IN SELECT value FROM jsonb_array_elements(v_doc_entry->'services') LOOP
                        v_places := v_places || jsonb_build_array(jsonb_build_object(
                            'clinic_id', v_clinic_id,
                            'clinic_slug', v_preview->>'slug',
                            'clinic_labels', v_preview->'labels',
                            'branch_id', (v_branch->>'id')::uuid,
                            'branch_labels', v_branch->'labels',
                            'service_id', (v_svc->>'service_id')::uuid,
                            'service_labels', v_svc->'labels',
                            'amount_minor', (v_svc->'price'->>'amount_minor')::bigint,
                            'currency', v_svc->'price'->>'currency',
                            'availability_path', '/book/' || (v_svc->>'service_id') || '?clinic=' || v_clinic_id::text || '&branch=' || (v_branch->>'id')
                        ));
                    END LOOP;
                END IF;
            END LOOP;
        END LOOP;
    END LOOP;

    IF jsonb_array_length(v_places) = 0 THEN
        RETURN NULL;
    END IF;

    RETURN jsonb_build_object(
        'doctor_id', v_doc.id,
        'doctor_labels', jsonb_build_object('ar', v_doc.name_ar, 'en', v_doc.name_en),
        'gender', v_doc.gender,
        'specializations', v_specs,
        'availability_links', v_places
    );
END
$$;

CREATE FUNCTION delegation_effective_status(p_row patient_delegations, p_now timestamptz)
RETURNS text
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT CASE
        WHEN p_row.revoked_at IS NOT NULL OR p_row.status = 'revoked' THEN 'revoked'
        WHEN p_row.status = 'active' AND p_row.expires_at <= p_now THEN 'expired'
        ELSE p_row.status
    END
$$;

CREATE FUNCTION delegation_format_row(
    p_row patient_delegations,
    p_viewer_role text,
    p_viewer_user_id uuid,
    p_viewer_name text,
    p_now timestamptz
) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_eff text := delegation_effective_status(p_row, p_now);
    v_beneficiary_name text;
    v_beneficiary_active boolean;
    v_delegate_name text;
    v_active_now boolean;
    v_permitted jsonb;
BEGIN
    SELECT p.display_name, (p.status IN ('active', 'provisional'))
    INTO v_beneficiary_name, v_beneficiary_active
    FROM patients p WHERE p.id = p_row.patient_id;

    SELECT u.display_name INTO v_delegate_name
    FROM users u WHERE u.id = p_row.delegate_id;

    v_active_now := (
        v_eff = 'active'
        AND p_row.revoked_at IS NULL
        AND p_row.valid_from <= p_now
        AND p_now < p_row.expires_at
        AND coalesce(v_beneficiary_active, false)
    );
    v_permitted := CASE WHEN v_active_now THEN p_row.rights ELSE '[]'::jsonb END;

    RETURN jsonb_build_object(
        'id', p_row.id,
        'version', p_row.version,
        'patient_id', p_row.patient_id,
        'beneficiary_name', CASE
            WHEN p_viewer_role = 'beneficiary' OR v_eff IN ('pending_review', 'active') THEN v_beneficiary_name
            ELSE NULL
        END,
        'delegate_id', p_row.delegate_id,
        'delegate_name', v_delegate_name,
        'requested_by', p_row.requested_by,
        'role_for_caller', p_viewer_role,
        'acting_user', jsonb_build_object('user_id', p_viewer_user_id, 'display_name', p_viewer_name),
        'authority', p_row.authority,
        'rights', p_row.rights,
        'permitted_actions', v_permitted,
        'can_book_now', (v_active_now AND (p_row.rights ? 'book')),
        'evidence_file_id', p_row.evidence_file_id,
        'status', v_eff,
        'reason_code', p_row.reason_code,
        'valid_from', to_char(p_row.valid_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'expires_at', to_char(p_row.expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'reviewed_at', CASE WHEN p_row.reviewed_at IS NOT NULL
            THEN to_char(p_row.reviewed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'revoked_at', CASE WHEN p_row.revoked_at IS NOT NULL
            THEN to_char(p_row.revoked_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'created_at', to_char(p_row.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION delegation_visit_actions(p_appt appointments, p_rights jsonb)
RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT coalesce(jsonb_agg(act), '[]'::jsonb)
    FROM jsonb_array_elements_text(booking_permitted_actions(p_appt)) act
    WHERE p_rights ? act
$$;

-- =============================================================================
-- 6. Public SECURITY DEFINER operations (granted ONLY to restricted runtime role)
-- =============================================================================

CREATE FUNCTION delegation_record_denial(
    p_action text, p_resource_type text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'favorite_list', 'favorite_add', 'favorite_remove',
        'delegation_list', 'delegation_request', 'delegation_approve',
        'delegation_decline', 'delegation_revoke',
        'delegated_booking_create', 'delegated_visits_list',
        'delegated_visit_read', 'delegated_visit_cancel'
    ) THEN p_action ELSE 'delegation_list' END;
    v_resource text := CASE WHEN p_resource_type IN ('favorite', 'delegation', 'appointment')
        THEN p_resource_type ELSE 'delegation' END;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    PERFORM delegation_audit_append(v_actor, NULL, NULL, NULL, v_action, v_resource, NULL, p_request, 'deny', p_reason);
END
$$;

-- ---- P05: Self-only Favorites ----

CREATE FUNCTION delegation_list_favorites(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_now timestamptz := clock_timestamp();
    v_fav favorites%ROWTYPE;
    v_summary jsonb;
    v_items jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    FOR v_fav IN
        SELECT * FROM favorites f
        WHERE f.patient_id = v_sess.patient_id
        ORDER BY f.created_at DESC, f.id DESC
    LOOP
        v_summary := delegation_doctor_published_summary(v_fav.doctor_id, v_now);
        IF v_summary IS NOT NULL THEN
            v_items := v_items || jsonb_build_array(
                v_summary || jsonb_build_object(
                    'id', v_fav.id,
                    'version', v_fav.version,
                    'saved_at', to_char(v_fav.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
                )
            );
        END IF;
    END LOOP;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, NULL, 'favorite_list', 'favorite', v_sess.patient_id, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object(
        'subject_user_id', v_sess.actor_id,
        'patient_id', v_sess.patient_id,
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION delegation_put_favorite(p_doctor_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_now timestamptz := clock_timestamp();
    v_summary jsonb;
    v_fav favorites%ROWTYPE;
    v_created boolean := false;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    v_summary := delegation_doctor_published_summary(p_doctor_id, v_now);
    IF v_summary IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_fav
    FROM favorites
    WHERE patient_id = v_sess.patient_id AND doctor_id = p_doctor_id;

    IF NOT FOUND THEN
        INSERT INTO favorites (patient_id, doctor_id)
        VALUES (v_sess.patient_id, p_doctor_id)
        ON CONFLICT (patient_id, doctor_id) DO NOTHING
        RETURNING * INTO v_fav;
        IF FOUND THEN
            v_created := true;
        ELSE
            SELECT * INTO STRICT v_fav
            FROM favorites
            WHERE patient_id = v_sess.patient_id AND doctor_id = p_doctor_id;
        END IF;
    END IF;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, NULL, 'favorite_add', 'favorite', v_fav.id, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object(
        'created', v_created,
        'status_code', CASE WHEN v_created THEN 201 ELSE 200 END,
        'favorite', v_summary || jsonb_build_object(
            'id', v_fav.id,
            'version', v_fav.version,
            'saved_at', to_char(v_fav.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        )
    );
END
$$;

CREATE FUNCTION delegation_delete_favorite(p_doctor_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_deleted uuid;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    DELETE FROM favorites
    WHERE patient_id = v_sess.patient_id AND doctor_id = p_doctor_id
    RETURNING id INTO v_deleted;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, NULL, 'favorite_remove', 'favorite', v_deleted, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object('removed', v_deleted IS NOT NULL);
END
$$;

-- ---- P04: Delegations Lifecycle ----

CREATE FUNCTION delegation_list_mine(p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_now timestamptz := clock_timestamp();
    v_row patient_delegations%ROWTYPE;
    v_granted jsonb := '[]'::jsonb;
    v_received jsonb := '[]'::jsonb;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    FOR v_row IN
        SELECT * FROM patient_delegations
        WHERE patient_id = v_sess.patient_id
        ORDER BY created_at DESC, id DESC
    LOOP
        v_granted := v_granted || jsonb_build_array(
            delegation_format_row(v_row, 'beneficiary', v_sess.actor_id, v_sess.display_name, v_now)
        );
    END LOOP;

    FOR v_row IN
        SELECT * FROM patient_delegations
        WHERE delegate_id = v_sess.actor_id
        ORDER BY created_at DESC, id DESC
    LOOP
        v_received := v_received || jsonb_build_array(
            delegation_format_row(v_row, 'delegate', v_sess.actor_id, v_sess.display_name, v_now)
        );
    END LOOP;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, NULL, 'delegation_list', 'delegation', v_sess.patient_id, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object(
        'acting_user', jsonb_build_object(
            'user_id', v_sess.actor_id,
            'patient_id', v_sess.patient_id,
            'display_name', v_sess.display_name
        ),
        'granted', v_granted,
        'received', v_received,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION delegation_request_create(p_input jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_now timestamptz := clock_timestamp();
    v_beneficiary_input uuid := NULLIF(p_input->>'beneficiary_patient_id', '')::uuid;
    v_delegate_input uuid := NULLIF(p_input->>'delegate_user_id', '')::uuid;
    v_authority text := btrim(coalesce(p_input->>'authority', ''));
    v_rights jsonb := p_input->'rights';
    v_evidence_id uuid := NULLIF(p_input->>'evidence_file_id', '')::uuid;
    v_valid_from timestamptz := (p_input->>'valid_from')::timestamptz;
    v_expires_at timestamptz := (p_input->>'expires_at')::timestamptz;
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_patient_id uuid;
    v_delegate_id uuid;
    v_ben_user_id uuid;
    v_file files%ROWTYPE;
    v_existing patient_delegations%ROWTYPE;
    v_row patient_delegations%ROWTYPE;
    v_viewer_role text;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    IF v_authority NOT IN ('parent_guardian', 'caregiver', 'family_member', 'power_of_attorney')
       OR NOT delegation_rights_valid(v_rights)
       OR v_evidence_id IS NULL
       OR v_valid_from IS NULL
       OR v_expires_at IS NULL
       OR v_valid_from >= v_expires_at
       OR v_expires_at <= v_now
       OR v_expires_at > v_valid_from + interval '365 days' THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Idempotency replay check scoped to applicant actor + key_digest
    SELECT * INTO v_existing
    FROM patient_delegations
    WHERE requested_by = v_sess.actor_id AND key_digest = v_key_digest;
    IF FOUND THEN
        IF v_existing.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        v_viewer_role := CASE WHEN v_existing.patient_id = v_sess.patient_id THEN 'beneficiary' ELSE 'delegate' END;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'delegation', delegation_format_row(v_existing, v_viewer_role, v_sess.actor_id, v_sess.display_name, v_now)
        );
    END IF;

    -- Determine beneficiary & delegate without allowing self-delegation
    IF v_delegate_input IS NOT NULL AND (v_beneficiary_input IS NULL OR v_beneficiary_input = v_sess.patient_id) THEN
        v_patient_id := v_sess.patient_id;
        v_delegate_id := v_delegate_input;
        v_viewer_role := 'beneficiary';
    ELSIF v_beneficiary_input IS NOT NULL AND (v_delegate_input IS NULL OR v_delegate_input = v_sess.actor_id) THEN
        v_patient_id := v_beneficiary_input;
        v_delegate_id := v_sess.actor_id;
        v_viewer_role := 'delegate';
    ELSE
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Verify beneficiary patient exists & is active/provisional
    SELECT p.user_id INTO v_ben_user_id
    FROM patients p
    WHERE p.id = v_patient_id AND p.status IN ('active', 'provisional');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- No self-delegation
    IF v_ben_user_id IS NOT DISTINCT FROM v_delegate_id THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Verify delegate user is an active patient-audience user
    IF NOT EXISTS (
        SELECT FROM users u
        WHERE u.id = v_delegate_id AND u.status = 'active' AND u.audience = 'patient'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Verify accepted, unpurged, unexpired evidence file owned by the applicant
    SELECT * INTO v_file FROM files f WHERE f.id = v_evidence_id;
    IF NOT FOUND OR v_file.owner_id <> v_sess.actor_id THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_file.purpose NOT IN ('delegation_evidence', 'privacy_attachment')
       OR v_file.scan_state <> 'accepted'
       OR v_file.purged_at IS NOT NULL
       OR (v_file.expires_at IS NOT NULL AND v_file.expires_at <= v_now) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Reject overlapping active authority for the same (patient, delegate) pair
    IF EXISTS (
        SELECT FROM patient_delegations pd
        WHERE pd.patient_id = v_patient_id
          AND pd.delegate_id = v_delegate_id
          AND pd.status = 'active'
          AND pd.revoked_at IS NULL
          AND tstzrange(pd.valid_from, pd.expires_at, '[)') && tstzrange(v_valid_from, v_expires_at, '[)')
    ) THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    BEGIN
        INSERT INTO patient_delegations (
            patient_id, delegate_id, requested_by, authority, rights, evidence_file_id,
            status, valid_from, expires_at, key_digest, request_digest
        ) VALUES (
            v_patient_id, v_delegate_id, v_sess.actor_id, v_authority, v_rights, v_evidence_id,
            'pending_review', v_valid_from, v_expires_at, v_key_digest, v_req_digest
        ) RETURNING * INTO v_row;
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'conflict';
    END;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, v_row.id, 'delegation_request', 'delegation', v_row.id, p_request, 'allow', 'pending_review'
    );

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'delegation', delegation_format_row(v_row, v_viewer_role, v_sess.actor_id, v_sess.display_name, v_now)
    );
END
$$;

CREATE FUNCTION delegation_admin_decide(p_delegation_id uuid, p_input jsonb, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_reviewer record;
    v_now timestamptz := clock_timestamp();
    v_decision text := btrim(coalesce(p_input->>'decision', ''));
    v_reason text := btrim(coalesce(p_input->>'reason_code', ''));
    v_expected_version integer := (p_input->>'expected_version')::integer;
    v_row patient_delegations%ROWTYPE;
    v_ben_user_id uuid;
    v_file files%ROWTYPE;
    v_reviewer_name text;
BEGIN
    SELECT * INTO v_reviewer FROM delegation_resolve_reviewer();

    IF v_decision NOT IN ('approve', 'decline')
       OR length(v_reason) < 1 OR length(v_reason) > 120 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_row
    FROM patient_delegations
    WHERE id = p_delegation_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT p.user_id INTO v_ben_user_id FROM patients p WHERE p.id = v_row.patient_id;
    -- Independent reviewer rule: applicant, beneficiary, and delegate can NEVER approve/decline.
    IF v_reviewer.actor_id = v_row.requested_by
       OR v_reviewer.actor_id = v_row.delegate_id
       OR v_reviewer.actor_id IS NOT DISTINCT FROM v_ben_user_id THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF v_row.version IS DISTINCT FROM v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_row.status <> 'pending_review' THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF v_decision = 'approve' THEN
        IF v_row.expires_at <= v_now THEN
            RAISE EXCEPTION 'expired';
        END IF;
        SELECT * INTO v_file FROM files WHERE id = v_row.evidence_file_id;
        IF NOT FOUND OR v_file.scan_state <> 'accepted' OR v_file.purged_at IS NOT NULL THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        IF EXISTS (
            SELECT FROM patient_delegations other
            WHERE other.id <> v_row.id
              AND other.patient_id = v_row.patient_id
              AND other.delegate_id = v_row.delegate_id
              AND other.status = 'active'
              AND other.revoked_at IS NULL
        ) THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        BEGIN
            UPDATE patient_delegations
            SET status = 'active',
                reviewer_id = v_reviewer.actor_id,
                reviewed_at = v_now,
                reason_code = v_reason,
                updated_at = v_now,
                version = version + 1
            WHERE id = v_row.id
            RETURNING * INTO v_row;
        EXCEPTION WHEN unique_violation THEN
            RAISE EXCEPTION 'conflict';
        END;

        PERFORM delegation_audit_append(
            v_reviewer.actor_id, NULL, NULL, v_row.id, 'delegation_approve', 'delegation', v_row.id, p_request, 'allow', v_reason
        );
    ELSE
        UPDATE patient_delegations
        SET status = 'declined',
            reviewer_id = v_reviewer.actor_id,
            reviewed_at = v_now,
            reason_code = v_reason,
            updated_at = v_now,
            version = version + 1
        WHERE id = v_row.id
        RETURNING * INTO v_row;

        PERFORM delegation_audit_append(
            v_reviewer.actor_id, NULL, NULL, v_row.id, 'delegation_decline', 'delegation', v_row.id, p_request, 'allow', v_reason
        );
    END IF;

    SELECT display_name INTO v_reviewer_name FROM users WHERE id = v_reviewer.actor_id;

    RETURN jsonb_build_object(
        'delegation', delegation_format_row(v_row, 'reviewer', v_reviewer.actor_id, v_reviewer_name, v_now)
    );
END
$$;

CREATE FUNCTION delegation_revoke(p_delegation_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_now timestamptz := clock_timestamp();
    v_row patient_delegations%ROWTYPE;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    SELECT * INTO v_row
    FROM patient_delegations
    WHERE id = p_delegation_id
    FOR UPDATE;
    IF NOT FOUND OR v_row.patient_id <> v_sess.patient_id THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_row.status <> 'revoked' THEN
        UPDATE patient_delegations
        SET status = 'revoked',
            revoked_at = v_now,
            revoked_by = v_sess.actor_id,
            reason_code = coalesce(reason_code, 'withdrawn_by_beneficiary'),
            updated_at = v_now,
            version = version + 1
        WHERE id = v_row.id
        RETURNING * INTO v_row;
    END IF;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, v_row.id, 'delegation_revoke', 'delegation', v_row.id, p_request, 'allow', 'withdrawn_by_beneficiary'
    );

    RETURN jsonb_build_object('revoked', true, 'id', v_row.id);
END
$$;

-- ---- APT + ME: Delegated Booking, Visit Reads & Cancellation ----

CREATE FUNCTION delegation_book_appointment(
    p_clinic uuid, p_branch uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_delegation_id uuid := (p_input->>'delegation_id')::uuid;
    v_beneficiary_id uuid := (p_input->>'beneficiary_patient_id')::uuid;
    v_slot_id uuid := (p_input->>'slot_id')::uuid;
    v_service_id uuid := (p_input->>'service_id')::uuid;
    v_source text := coalesce(nullif(p_input->>'source', ''), 'online');
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_del patient_delegations%ROWTYPE;
    v_ben patients%ROWTYPE;
    v_slot appointment_slots%ROWTYPE;
    v_terms jsonb;
    v_now timestamptz;
    v_replay jsonb;
    v_clinic_patient_id uuid;
    v_appt appointments%ROWTYPE;
    v_receipt jsonb;
    v_permitted jsonb;
    v_payload jsonb;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    IF v_source NOT IN ('online', 'assisted') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- Fast-fail delegation check before acquiring any slot lock
    SELECT * INTO v_del
    FROM patient_delegations
    WHERE id = v_delegation_id
      AND delegate_id = v_sess.actor_id
      AND patient_id = v_beneficiary_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    v_now := clock_timestamp();
    IF v_del.status <> 'active' OR v_del.revoked_at IS NOT NULL
       OR v_del.valid_from > v_now OR v_del.expires_at <= v_now THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF NOT (v_del.rights ? 'book') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- Non-locking lookup of slot to determine doctor lock key
    SELECT * INTO v_slot
    FROM appointment_slots
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, v_slot_id);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Deterministic lock order: delegation row (serializes with revoke!) -> doctor advisory lock (805) -> slot row
    SELECT * INTO v_del
    FROM patient_delegations
    WHERE id = v_delegation_id
    FOR UPDATE;
    v_now := clock_timestamp();
    IF NOT FOUND
       OR v_del.delegate_id <> v_sess.actor_id
       OR v_del.patient_id <> v_beneficiary_id
       OR v_del.status <> 'active'
       OR v_del.revoked_at IS NOT NULL
       OR v_del.valid_from > v_now
       OR v_del.expires_at <= v_now THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF NOT (v_del.rights ? 'book') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_ben
    FROM patients
    WHERE id = v_beneficiary_id AND status IN ('active', 'provisional');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    PERFORM pg_advisory_xact_lock(hashtextextended(v_slot.doctor_id::text, 805));

    -- Check idempotency replay ONLY while delegation is verified active under lock
    v_replay := booking_idempotency_replay(p_clinic, v_sess.actor_id, 'booking_create', v_key_digest, v_req_digest);
    IF v_replay IS NOT NULL THEN
        SELECT * INTO v_appt FROM appointments WHERE id = (v_replay->'receipt'->>'id')::uuid;
        v_permitted := CASE WHEN FOUND THEN delegation_visit_actions(v_appt, v_del.rights) ELSE '[]'::jsonb END;
        PERFORM delegation_audit_append(
            v_sess.actor_id, p_clinic, p_branch, v_del.id, 'delegated_booking_create', 'appointment',
            (v_replay->'receipt'->>'id')::uuid, p_request, 'allow', 'replayed'
        );
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'delegation_id', v_del.id,
            'authority', v_del.authority,
            'acting_user', jsonb_build_object('user_id', v_sess.actor_id, 'display_name', v_sess.display_name),
            'beneficiary_patient_id', v_ben.id,
            'beneficiary_name', v_ben.display_name,
            'permitted_actions', v_permitted,
            'delegation_rights', v_del.rights,
            'receipt', (v_replay->'receipt') || jsonb_build_object('permitted_actions', v_permitted)
        );
    END IF;

    SELECT * INTO v_slot
    FROM appointment_slots
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, v_slot_id)
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Expire stale holds on this doctor using canonical Feature 009 helper
    PERFORM booking_expire_stale_holds(v_slot.doctor_id, p_clinic, true, p_request);

    -- Validate live terms under lock
    v_terms := booking_slot_terms(p_clinic, p_branch, v_slot_id);
    IF v_terms IS NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    IF (v_terms->>'service_id')::uuid <> v_service_id
       OR (v_terms->>'amount_minor')::bigint <> (p_input->>'expected_amount_minor')::bigint
       OR (v_terms->>'policy_version')::int <> (p_input->>'expected_policy_version')::int
       OR (v_terms->>'starts_at')::timestamptz <> (p_input->>'expected_starts_at')::timestamptz
       OR (v_terms->>'ends_at')::timestamptz <> (p_input->>'expected_ends_at')::timestamptz
       OR (v_terms->>'price_version')::int <> (p_input->>'expected_price_version')::int
       OR (NULLIF(p_input->>'doctor_id', '') IS NOT NULL AND (v_terms->>'doctor_id')::uuid <> (p_input->>'doctor_id')::uuid)
       OR (NULLIF(p_input->>'expected_slot_version', '') IS NOT NULL AND (v_terms->>'slot_version')::int <> (p_input->>'expected_slot_version')::int)
       OR (NULLIF(p_input->>'expected_pricing_id', '') IS NOT NULL AND (v_terms->>'pricing_id')::uuid <> (p_input->>'expected_pricing_id')::uuid)
       OR (NULLIF(p_input->>'expected_currency', '') IS NOT NULL AND upper(trim(v_terms->>'currency')) <> upper(trim(p_input->>'expected_currency'))) THEN
        PERFORM delegation_audit_append(
            v_sess.actor_id, p_clinic, p_branch, v_del.id, 'delegated_booking_create', 'appointment', NULL, p_request, 'deny', 'conflict'
        );
        RETURN jsonb_build_object('outcome', 'terms_changed', 'current_terms', v_terms);
    END IF;

    -- Resolve beneficiary's clinic_patients link inside clinic scope
    INSERT INTO clinic_patients (clinic_id, patient_id, local_ref, display_name, status)
    VALUES (
        p_clinic, v_ben.id,
        'PAT-' || upper(substr(replace(v_ben.id::text, '-', ''), 1, 10)),
        v_ben.display_name, 'verified'
    )
    ON CONFLICT (clinic_id, patient_id)
    DO UPDATE SET status = 'verified', updated_at = clock_timestamp()
    RETURNING id INTO v_clinic_patient_id;

    -- Check Feature 008 fixture commitments
    IF EXISTS (
        SELECT FROM schedule_fixture_commitments f
        JOIN doctor_branches fa ON fa.id = f.assignment_id
        WHERE fa.doctor_id = v_slot.doctor_id
          AND f.status IN ('held', 'confirmed', 'checked_in', 'in_service')
          AND tstzrange(f.busy_from, f.busy_until, '[)') && tstzrange(v_slot.busy_from, v_slot.busy_until, '[)')
    ) THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    BEGIN
        INSERT INTO appointments (
            clinic_id, branch_id, slot_id, doctor_id, patient_id, clinic_patient_id,
            service_id, pricing_id, actor_id, public_reference,
            starts_at, ends_at, busy_from, busy_until, tz,
            amount_minor, currency, policy_version, price_version,
            source, status, hold_expires_at
        ) VALUES (
            p_clinic, p_branch, v_slot.id, v_slot.doctor_id, v_ben.id, v_clinic_patient_id,
            v_slot.service_id, (v_terms->>'pricing_id')::uuid, v_sess.actor_id, booking_next_reference(),
            v_slot.starts_at, v_slot.ends_at, v_slot.busy_from, v_slot.busy_until, v_slot.tz,
            (v_terms->>'amount_minor')::bigint, v_terms->>'currency',
            (v_terms->>'policy_version')::int, (v_terms->>'price_version')::int,
            v_source, 'confirmed', NULL
        ) RETURNING * INTO v_appt;
    EXCEPTION WHEN exclusion_violation OR unique_violation THEN
        RAISE EXCEPTION 'conflict';
    END;

    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        p_clinic, p_branch, v_appt.id, 1,
        NULL, 'confirmed', v_sess.actor_id, 'delegated_booking_confirmed', p_request
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, request_id
    ) VALUES (
        p_clinic, p_branch, 'appointment.confirmed', v_appt.id, v_appt.version,
        'appointment.confirmed:' || v_appt.id,
        jsonb_build_object(
            'appointment_id', v_appt.id, 'public_reference', v_appt.public_reference,
            'status', v_appt.status, 'version', v_appt.version, 'delegated', true
        ),
        p_request
    );

    v_receipt := booking_format_receipt(v_appt);
    v_permitted := delegation_visit_actions(v_appt, v_del.rights);

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_sess.actor_id, 'booking_create',
        v_key_digest, v_req_digest,
        v_appt.id, 201, v_receipt, clock_timestamp() + interval '48 hours'
    );

    PERFORM delegation_audit_append(
        v_sess.actor_id, p_clinic, p_branch, v_del.id, 'delegated_booking_create', 'appointment', v_appt.id, p_request, 'allow', 'authorized'
    );

    v_payload := jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'delegation_id', v_del.id,
        'authority', v_del.authority,
        'acting_user', jsonb_build_object('user_id', v_sess.actor_id, 'display_name', v_sess.display_name),
        'beneficiary_patient_id', v_ben.id,
        'beneficiary_name', v_ben.display_name,
        'permitted_actions', v_permitted,
        'delegation_rights', v_del.rights,
        'receipt', v_receipt || jsonb_build_object('permitted_actions', v_permitted)
    );
    RETURN v_payload;
END
$$;

CREATE FUNCTION delegation_list_appointments(p_delegation_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_del patient_delegations%ROWTYPE;
    v_ben patients%ROWTYPE;
    v_now timestamptz;
    v_appt appointments%ROWTYPE;
    v_items jsonb := '[]'::jsonb;
    v_permitted jsonb;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    SELECT * INTO v_del
    FROM patient_delegations
    WHERE id = p_delegation_id
    FOR KEY SHARE;
    v_now := clock_timestamp();
    IF NOT FOUND
       OR v_del.delegate_id <> v_sess.actor_id
       OR v_del.status <> 'active'
       OR v_del.revoked_at IS NOT NULL
       OR v_del.valid_from > v_now
       OR v_del.expires_at <= v_now THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_ben
    FROM patients
    WHERE id = v_del.patient_id AND status IN ('active', 'provisional');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    FOR v_appt IN
        SELECT a.*
        FROM appointments a
        WHERE a.patient_id = v_del.patient_id
          AND ((v_del.rights ? 'view') OR a.actor_id = v_sess.actor_id)
        ORDER BY a.starts_at DESC, a.id DESC
        LIMIT 50
    LOOP
        v_permitted := delegation_visit_actions(v_appt, v_del.rights);
        v_items := v_items || jsonb_build_array(
            booking_format_receipt(v_appt) || jsonb_build_object('permitted_actions', v_permitted)
        );
    END LOOP;

    PERFORM delegation_audit_append(
        v_sess.actor_id, NULL, NULL, v_del.id, 'delegated_visits_list', 'delegation', v_del.id, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object(
        'delegation_id', v_del.id,
        'authority', v_del.authority,
        'acting_user', jsonb_build_object('user_id', v_sess.actor_id, 'display_name', v_sess.display_name),
        'beneficiary_patient_id', v_ben.id,
        'beneficiary_name', v_ben.display_name,
        'delegation_rights', v_del.rights,
        'items', v_items,
        'generated_at', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION delegation_get_appointment(p_delegation_id uuid, p_appointment_id uuid, p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_del patient_delegations%ROWTYPE;
    v_ben patients%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_now timestamptz;
    v_permitted jsonb;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    SELECT * INTO v_del
    FROM patient_delegations
    WHERE id = p_delegation_id
    FOR KEY SHARE;
    v_now := clock_timestamp();
    IF NOT FOUND
       OR v_del.delegate_id <> v_sess.actor_id
       OR v_del.status <> 'active'
       OR v_del.revoked_at IS NOT NULL
       OR v_del.valid_from > v_now
       OR v_del.expires_at <= v_now THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_ben
    FROM patients
    WHERE id = v_del.patient_id AND status IN ('active', 'provisional');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_appt
    FROM appointments
    WHERE id = p_appointment_id AND patient_id = v_del.patient_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF NOT (v_del.rights ? 'view') AND v_appt.actor_id IS DISTINCT FROM v_sess.actor_id THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    v_permitted := delegation_visit_actions(v_appt, v_del.rights);

    PERFORM delegation_audit_append(
        v_sess.actor_id, v_appt.clinic_id, v_appt.branch_id, v_del.id, 'delegated_visit_read', 'appointment', v_appt.id, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object(
        'delegation_id', v_del.id,
        'authority', v_del.authority,
        'acting_user', jsonb_build_object('user_id', v_sess.actor_id, 'display_name', v_sess.display_name),
        'beneficiary_patient_id', v_ben.id,
        'beneficiary_name', v_ben.display_name,
        'delegation_rights', v_del.rights,
        'permitted_actions', v_permitted,
        'receipt', booking_format_receipt(v_appt) || jsonb_build_object('permitted_actions', v_permitted)
    );
END
$$;

CREATE FUNCTION delegation_cancel_appointment(
    p_delegation_id uuid, p_appointment_id uuid, p_input jsonb, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_sess record;
    v_del patient_delegations%ROWTYPE;
    v_ben patients%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_clinic clinics%ROWTYPE;
    v_now timestamptz;
    v_old_status text;
    v_seq integer;
    v_reason text := coalesce(nullif(btrim(p_input->>'reason_code'), ''), 'delegated_cancel');
    v_expected_version integer := (p_input->>'revision')::integer;
    v_receipt jsonb;
    v_permitted jsonb;
BEGIN
    SELECT * INTO v_sess FROM delegation_resolve_patient();

    IF v_reason !~ '^[a-z][a-z0-9_]{1,63}$' THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Lock delegation row first (serializes with revocation)
    SELECT * INTO v_del
    FROM patient_delegations
    WHERE id = p_delegation_id
    FOR UPDATE;
    v_now := clock_timestamp();
    IF NOT FOUND
       OR v_del.delegate_id <> v_sess.actor_id
       OR v_del.status <> 'active'
       OR v_del.revoked_at IS NOT NULL
       OR v_del.valid_from > v_now
       OR v_del.expires_at <= v_now THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF NOT (v_del.rights ? 'cancel') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_ben
    FROM patients
    WHERE id = v_del.patient_id AND status IN ('active', 'provisional');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT * INTO v_appt
    FROM appointments
    WHERE id = p_appointment_id AND patient_id = v_del.patient_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    PERFORM pg_advisory_xact_lock(hashtextextended(v_appt.doctor_id::text, 805));
    SELECT * INTO v_appt
    FROM appointments
    WHERE id = p_appointment_id AND patient_id = v_del.patient_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF v_appt.version IS DISTINCT FROM v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    v_now := clock_timestamp();
    IF v_appt.status NOT IN ('held', 'confirmed') OR v_appt.starts_at <= v_now THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF NULLIF(p_input->>'expected_policy_version', '') IS NOT NULL THEN
        SELECT * INTO v_clinic FROM clinics WHERE id = v_appt.clinic_id;
        IF (p_input->>'expected_policy_version')::int IS DISTINCT FROM v_clinic.policy_version THEN
            PERFORM delegation_audit_append(
                v_sess.actor_id, v_appt.clinic_id, v_appt.branch_id, v_del.id, 'delegated_visit_cancel', 'appointment', NULL, p_request, 'deny', 'conflict'
            );
            RETURN jsonb_build_object(
                'outcome', 'terms_changed',
                'current_terms', jsonb_build_object(
                    'appointment_id', v_appt.id,
                    'version', v_appt.version,
                    'policy_version', v_clinic.policy_version
                )
            );
        END IF;
    END IF;

    v_old_status := v_appt.status;
    -- Preserve historic appointments.actor_id untouched; record cancelling actor in appointment_history.
    UPDATE appointments
    SET status = 'cancelled',
        hold_expires_at = NULL,
        version = version + 1,
        updated_at = v_now
    WHERE id = v_appt.id
    RETURNING * INTO v_appt;

    SELECT coalesce(max(sequence), 0) + 1 INTO v_seq
    FROM appointment_history WHERE appointment_id = v_appt.id;

    INSERT INTO appointment_history (
        clinic_id, branch_id, appointment_id, sequence,
        from_status, to_status, actor_id, reason_code, request_id
    ) VALUES (
        v_appt.clinic_id, v_appt.branch_id, v_appt.id, v_seq,
        v_old_status, 'cancelled', v_sess.actor_id, v_reason, p_request
    );

    INSERT INTO outbox_events (
        clinic_id, branch_id, kind, aggregate_id, aggregate_version,
        event_key, payload, request_id
    ) VALUES (
        v_appt.clinic_id, v_appt.branch_id, 'appointment.cancelled', v_appt.id, v_appt.version,
        'appointment.cancelled:' || v_appt.id,
        jsonb_build_object(
            'appointment_id', v_appt.id, 'public_reference', v_appt.public_reference,
            'status', 'cancelled', 'reason_code', v_reason, 'version', v_appt.version, 'delegated', true
        ),
        p_request
    );

    v_receipt := booking_format_receipt(v_appt);
    v_permitted := delegation_visit_actions(v_appt, v_del.rights);

    PERFORM delegation_audit_append(
        v_sess.actor_id, v_appt.clinic_id, v_appt.branch_id, v_del.id, 'delegated_visit_cancel', 'appointment', v_appt.id, p_request, 'allow', 'authorized'
    );

    RETURN jsonb_build_object(
        'delegation_id', v_del.id,
        'authority', v_del.authority,
        'acting_user', jsonb_build_object('user_id', v_sess.actor_id, 'display_name', v_sess.display_name),
        'beneficiary_patient_id', v_ben.id,
        'beneficiary_name', v_ben.display_name,
        'delegation_rights', v_del.rights,
        'permitted_actions', v_permitted,
        'receipt', v_receipt || jsonb_build_object('permitted_actions', v_permitted)
    );
END
$$;

-- Revoke public execute on all internal helpers
REVOKE ALL ON FUNCTION
    delegation_rights_valid(jsonb),
    delegation_cleanup_on_patient_erasure(),
    delegation_cleanup_on_user_erasure(),
    delegation_audit_append(uuid, uuid, uuid, uuid, text, text, uuid, text, text, text),
    delegation_resolve_patient(),
    delegation_resolve_reviewer(),
    delegation_doctor_published_summary(uuid, timestamptz),
    delegation_effective_status(patient_delegations, timestamptz),
    delegation_format_row(patient_delegations, text, uuid, text, timestamptz),
    delegation_visit_actions(appointments, jsonb)
FROM PUBLIC;
