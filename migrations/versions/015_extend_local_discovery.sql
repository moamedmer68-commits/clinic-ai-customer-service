-- Feature 017 (CAT-02): Extend local discovery with approved branch coordinates,
-- non-overlapping branch insurance periods, conditional 021 published reviews,
-- and coordinate-free append-only decision audit.

-- 1. Verify approved coordinate columns and paired null/range constraint on branches.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = 'branches' AND column_name = 'lat'
    ) THEN
        ALTER TABLE branches ADD COLUMN lat numeric(9, 6);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = 'branches' AND column_name = 'lon'
    ) THEN
        ALTER TABLE branches ADD COLUMN lon numeric(9, 6);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'branches'::regclass AND conname = 'ck_branches_coords'
    ) THEN
        ALTER TABLE branches ADD CONSTRAINT ck_branches_coords CHECK (
            (lat IS NULL) = (lon IS NULL)
            AND (lat IS NULL OR (lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180))
        );
    END IF;
END
$$;

-- 2. Approved payer directory (G / M).
CREATE TABLE insurance_providers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text UNIQUE NOT NULL CHECK (code ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    name_ar text NOT NULL CHECK (btrim(name_ar) <> ''),
    name_en text NOT NULL CHECK (btrim(name_en) <> ''),
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0)
);
CREATE INDEX ix_insurance_providers_active_code ON insurance_providers (active, code);

-- 3. Branch-level accepted payer periods (B / M).
CREATE TABLE branch_insurance (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    provider_id uuid NOT NULL REFERENCES insurance_providers (id),
    valid_from date NOT NULL,
    valid_until date,
    terms text NOT NULL CHECK (length(btrim(terms)) BETWEEN 1 AND 500),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    CHECK (valid_until IS NULL OR valid_until >= valid_from),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    CONSTRAINT uq_branch_insurance_start UNIQUE (branch_id, provider_id, valid_from)
);
CREATE INDEX ix_branch_insurance_branch_provider
    ON branch_insurance (branch_id, provider_id, valid_from, valid_until);

CREATE FUNCTION local_discovery_check_branch_insurance_overlap() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(
        hashtextextended(NEW.branch_id::text || ':' || NEW.provider_id::text, 817)
    );
    IF EXISTS (
        SELECT 1
        FROM branch_insurance bi
        WHERE bi.branch_id = NEW.branch_id
          AND bi.provider_id = NEW.provider_id
          AND bi.id <> NEW.id
          AND daterange(bi.valid_from, bi.valid_until, '[]')
              && daterange(NEW.valid_from, NEW.valid_until, '[]')
    ) THEN
        RAISE EXCEPTION 'conflict' USING ERRCODE = '23P01';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER local_discovery_branch_insurance_no_overlap
    BEFORE INSERT OR UPDATE ON branch_insurance
    FOR EACH ROW EXECUTE FUNCTION local_discovery_check_branch_insurance_overlap();

-- 4. Conditional 021 verified patient feedback projection (B / B).
CREATE TABLE reviews (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    appointment_id uuid NOT NULL UNIQUE,
    stars integer NOT NULL CHECK (stars BETWEEN 1 AND 5),
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 2000),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'published', 'hidden', 'withdrawn')),
    published_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    CHECK (status <> 'published' OR published_at IS NOT NULL),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments (clinic_id, branch_id, id)
);
CREATE INDEX ix_reviews_status_published ON reviews (status, published_at);
CREATE INDEX ix_reviews_branch_status ON reviews (branch_id, status);

-- 5. Immutable append-only decision log (NEVER stores lat or lon).
CREATE TABLE local_discovery_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor_id uuid REFERENCES users (id),
    clinic_id uuid REFERENCES clinics (id),
    branch_id uuid,
    action text NOT NULL CHECK (action IN (
        'nearby_search',
        'manual_area_search',
        'local_doctors_search',
        'insurers_list',
        'doctor_reviews_read',
        'branch_insurance_create',
        'branch_insurance_end',
        'branch_coordinates_update'
    )),
    result text NOT NULL CHECK (result IN ('allow', 'deny')),
    reason_code text NOT NULL CHECK (reason_code ~ '^[a-z][a-z0-9_]{1,63}$'),
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);
CREATE INDEX ix_local_discovery_audit_request ON local_discovery_audit (request_id);

CREATE TRIGGER local_discovery_audit_immutable
    BEFORE UPDATE OR DELETE ON local_discovery_audit
    FOR EACH ROW EXECUTE FUNCTION protect_audit();
CREATE TRIGGER local_discovery_audit_no_truncate
    BEFORE TRUNCATE ON local_discovery_audit
    FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

-- =============================================================================
-- 6. Internal helpers
-- =============================================================================

CREATE FUNCTION local_discovery_audit_append(
    p_actor uuid,
    p_clinic uuid,
    p_branch uuid,
    p_action text,
    p_result text,
    p_reason text,
    p_request text
) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO local_discovery_audit (
        actor_id, clinic_id, branch_id, action, result, reason_code, request_id
    ) VALUES (
        p_actor, p_clinic, p_branch, p_action, p_result, p_reason, p_request
    )
$$;

CREATE FUNCTION local_discovery_resolve_manager(p_clinic uuid, p_branch uuid)
RETURNS TABLE(actor_id uuid)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
BEGIN
    SELECT i.actor_id, i.audience
    INTO v_actor, v_audience
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id
        AND s.expires_at > clock_timestamp()
        AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience <> 'staff' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM branches b
        JOIN clinics c ON c.id = b.clinic_id AND c.status = 'active'
        WHERE (b.clinic_id, b.id) = (p_clinic, p_branch) AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Staff unaffiliated with this clinic receive an indistinguishable 404.
    IF NOT EXISTS (
        SELECT 1
        FROM clinic_memberships m
        WHERE m.clinic_id = p_clinic AND m.user_id = v_actor AND m.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Members without directory.manage on this branch receive 403.
    IF NOT workplace_has_permission(v_actor, p_clinic, p_branch, 'directory.manage') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    RETURN QUERY SELECT v_actor;
END
$$;

-- =============================================================================
-- 7. Runtime operations (granted exclusively to restricted runtime role)
-- =============================================================================

CREATE FUNCTION local_discovery_record_denial(
    p_action text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_safe_action text;
    v_safe_reason text;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    v_safe_action := CASE
        WHEN p_action IN (
            'nearby_search', 'manual_area_search', 'local_doctors_search',
            'insurers_list', 'doctor_reviews_read', 'branch_insurance_create',
            'branch_insurance_end', 'branch_coordinates_update'
        ) THEN p_action
        ELSE 'local_doctors_search'
    END;
    v_safe_reason := CASE
        WHEN p_reason IN (
            'unauthorized', 'forbidden', 'not_found', 'conflict', 'stale_revision',
            'validation_error', 'consent_required', 'ratings_unavailable', 'unavailable'
        ) THEN p_reason
        ELSE 'unavailable'
    END;
    PERFORM local_discovery_audit_append(
        v_actor, NULL, NULL, v_safe_action, 'deny', v_safe_reason, p_request
    );
END
$$;

CREATE FUNCTION local_discovery_list_insurers(p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_items jsonb;
BEGIN
    SELECT coalesce(
        jsonb_agg(
            jsonb_build_object(
                'code', ip.code,
                'name_ar', ip.name_ar,
                'name_en', ip.name_en
            )
            ORDER BY ip.code
        ),
        '[]'::jsonb
    )
    INTO v_items
    FROM insurance_providers ip
    WHERE ip.active;

    PERFORM local_discovery_audit_append(
        NULL, NULL, NULL, 'insurers_list', 'allow', 'public_read', p_request
    );
    RETURN jsonb_build_object('items', v_items);
END
$$;

CREATE FUNCTION local_discovery_published_snapshot(
    p_visit_date date,
    p_request text,
    p_action text DEFAULT 'local_doctors_search'
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_effective_date date := coalesce(p_visit_date, (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date);
    v_previews jsonb;
    v_insurers jsonb;
    v_ratings jsonb;
    v_ratings_available boolean;
    v_safe_action text;
BEGIN
    v_safe_action := CASE
        WHEN p_action IN ('nearby_search', 'manual_area_search', 'local_doctors_search') THEN p_action
        ELSE 'local_doctors_search'
    END;

    SELECT coalesce(jsonb_agg(p), '[]'::jsonb)
    INTO v_previews
    FROM catalog_current_previews() AS p;

    -- Active approved payer agreements per branch effective on v_effective_date (branch local date).
    SELECT coalesce(
        jsonb_object_agg(branch_id::text, agreements),
        '{}'::jsonb
    )
    INTO v_insurers
    FROM (
        SELECT
            bi.branch_id,
            jsonb_agg(
                jsonb_build_object(
                    'code', ip.code,
                    'name_ar', ip.name_ar,
                    'name_en', ip.name_en,
                    'effective_from', bi.valid_from,
                    'effective_until', bi.valid_until,
                    'terms', bi.terms
                )
                ORDER BY ip.code, bi.valid_from
            ) AS agreements
        FROM branch_insurance bi
        JOIN insurance_providers ip ON ip.id = bi.provider_id AND ip.active
        JOIN branches b ON (b.clinic_id, b.id) = (bi.clinic_id, bi.branch_id)
        WHERE bi.valid_from <= coalesce(p_visit_date, (clock_timestamp() AT TIME ZONE coalesce(b.tz, 'Africa/Cairo'))::date)
          AND (
              bi.valid_until IS NULL
              OR bi.valid_until >= coalesce(p_visit_date, (clock_timestamp() AT TIME ZONE coalesce(b.tz, 'Africa/Cairo'))::date)
          )
        GROUP BY bi.branch_id
    ) grouped_insurers;

    -- Published verified reviews aggregate ONLY for completed visits of currently published doctors/branches.
    WITH published_branches AS (
        SELECT
            (b->>'id')::uuid AS branch_id,
            (d->>'doctor_id')::uuid AS doctor_id
        FROM jsonb_array_elements(v_previews) AS c,
             jsonb_array_elements(c->'branches') AS b,
             jsonb_array_elements(b->'doctors') AS d
    ),
    doctor_ratings AS (
        SELECT
            a.doctor_id,
            count(*)::integer AS published_count,
            round(avg(r.stars)::numeric, 2)::float8 AS average_stars
        FROM reviews r
        JOIN appointments a ON (a.clinic_id, a.branch_id, a.id) = (r.clinic_id, r.branch_id, r.appointment_id)
        WHERE r.status = 'published'
          AND a.status = 'completed'
          AND EXISTS (
              SELECT 1 FROM published_branches pb
              WHERE pb.branch_id = r.branch_id AND pb.doctor_id = a.doctor_id
          )
        GROUP BY a.doctor_id
    )
    SELECT
        coalesce(
            jsonb_object_agg(
                doctor_id::text,
                jsonb_build_object(
                    'published_count', published_count,
                    'average_stars', average_stars
                )
            ),
            '{}'::jsonb
        ),
        EXISTS (SELECT 1 FROM doctor_ratings)
    INTO v_ratings, v_ratings_available
    FROM doctor_ratings;

    PERFORM local_discovery_audit_append(
        NULL, NULL, NULL, v_safe_action, 'allow', 'public_read', p_request
    );

    RETURN jsonb_build_object(
        'visit_date', v_effective_date,
        'ratings_available', coalesce(v_ratings_available, false),
        'previews', v_previews,
        'branch_insurers', v_insurers,
        'doctor_ratings', v_ratings
    );
END
$$;

CREATE FUNCTION local_discovery_doctor_reviews(
    p_doctor_id uuid, p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_is_published boolean;
    v_items jsonb;
    v_count integer;
    v_avg float8;
BEGIN
    SELECT EXISTS (
        SELECT 1
        FROM catalog_current_previews() AS c,
             jsonb_array_elements(c->'branches') AS b,
             jsonb_array_elements(b->'doctors') AS d
        WHERE (d->>'doctor_id')::uuid = p_doctor_id
    ) INTO v_is_published;

    IF NOT v_is_published THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    WITH published_branch_ids AS (
        SELECT (b->>'id')::uuid AS branch_id
        FROM catalog_current_previews() AS c,
             jsonb_array_elements(c->'branches') AS b,
             jsonb_array_elements(b->'doctors') AS d
        WHERE (d->>'doctor_id')::uuid = p_doctor_id
    ),
    eligible AS (
        SELECT r.id, r.branch_id, r.stars, r.body, r.published_at
        FROM reviews r
        JOIN appointments a ON (a.clinic_id, a.branch_id, a.id) = (r.clinic_id, r.branch_id, r.appointment_id)
        WHERE a.doctor_id = p_doctor_id
          AND a.status = 'completed'
          AND r.status = 'published'
          AND r.branch_id IN (SELECT branch_id FROM published_branch_ids)
        ORDER BY r.published_at DESC, r.id DESC
    )
    SELECT
        count(*)::integer,
        round(avg(stars)::numeric, 2)::float8,
        coalesce(
            jsonb_agg(
                jsonb_build_object(
                    'id', id,
                    'branch_id', branch_id,
                    'stars', stars,
                    'body', body,
                    'published_at', published_at
                )
                ORDER BY published_at DESC, id DESC
            ),
            '[]'::jsonb
        )
    INTO v_count, v_avg, v_items
    FROM eligible;

    PERFORM local_discovery_audit_append(
        NULL, NULL, NULL, 'doctor_reviews_read', 'allow', 'public_read', p_request
    );

    RETURN jsonb_build_object(
        'doctor_id', p_doctor_id,
        'ratings_available', v_count > 0,
        'published_count', v_count,
        'average_stars', v_avg,
        'items', v_items
    );
END
$$;

CREATE FUNCTION local_discovery_upsert_branch_insurance(
    p_clinic uuid,
    p_branch uuid,
    p_input jsonb,
    p_expected_version integer,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_existing branch_insurance%ROWTYPE;
    v_provider insurance_providers%ROWTYPE;
    v_agreement_id uuid := NULLIF(p_input->>'branch_insurance_id', '')::uuid;
    v_valid_from date;
    v_valid_until date;
    v_terms text;
    v_row branch_insurance%ROWTYPE;
BEGIN
    SELECT rm.actor_id INTO STRICT v_actor FROM local_discovery_resolve_manager(p_clinic, p_branch) rm;

    IF v_agreement_id IS NOT NULL THEN
        IF p_expected_version IS NULL THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        SELECT * INTO v_existing
        FROM branch_insurance
        WHERE id = v_agreement_id AND clinic_id = p_clinic AND branch_id = p_branch
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'not_found';
        END IF;
        IF v_existing.version <> p_expected_version THEN
            RAISE EXCEPTION 'stale_revision';
        END IF;
        v_valid_until := (p_input->>'valid_until')::date;
        IF v_valid_until IS NULL OR v_valid_until < v_existing.valid_from THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        SELECT * INTO STRICT v_provider FROM insurance_providers WHERE id = v_existing.provider_id;
        UPDATE branch_insurance
        SET valid_until = v_valid_until,
            terms = coalesce(NULLIF(btrim(p_input->>'terms'), ''), terms),
            version = version + 1,
            updated_at = clock_timestamp()
        WHERE id = v_existing.id
        RETURNING * INTO v_row;

        PERFORM local_discovery_audit_append(
            v_actor, p_clinic, p_branch, 'branch_insurance_end', 'allow', 'authorized', p_request
        );
        RETURN jsonb_build_object(
            'id', v_row.id,
            'clinic_id', v_row.clinic_id,
            'branch_id', v_row.branch_id,
            'provider_code', v_provider.code,
            'name_ar', v_provider.name_ar,
            'name_en', v_provider.name_en,
            'valid_from', v_row.valid_from,
            'valid_until', v_row.valid_until,
            'terms', v_row.terms,
            'version', v_row.version,
            'created', false
        );
    END IF;

    SELECT * INTO v_provider
    FROM insurance_providers
    WHERE code = p_input->>'provider_code' AND active;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    v_valid_from := (p_input->>'valid_from')::date;
    v_valid_until := NULLIF(p_input->>'valid_until', '')::date;
    v_terms := btrim(coalesce(p_input->>'terms', ''));
    IF v_valid_from IS NULL OR length(v_terms) NOT BETWEEN 1 AND 500
       OR (v_valid_until IS NOT NULL AND v_valid_until < v_valid_from) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    INSERT INTO branch_insurance (
        clinic_id, branch_id, provider_id, valid_from, valid_until, terms
    ) VALUES (
        p_clinic, p_branch, v_provider.id, v_valid_from, v_valid_until, v_terms
    )
    RETURNING * INTO v_row;

    PERFORM local_discovery_audit_append(
        v_actor, p_clinic, p_branch, 'branch_insurance_create', 'allow', 'authorized', p_request
    );
    RETURN jsonb_build_object(
        'id', v_row.id,
        'clinic_id', v_row.clinic_id,
        'branch_id', v_row.branch_id,
        'provider_code', v_provider.code,
        'name_ar', v_provider.name_ar,
        'name_en', v_provider.name_en,
        'valid_from', v_row.valid_from,
        'valid_until', v_row.valid_until,
        'terms', v_row.terms,
        'version', v_row.version,
        'created', true
    );
END
$$;

CREATE FUNCTION local_discovery_update_branch_coordinates(
    p_clinic uuid,
    p_branch uuid,
    p_lat numeric,
    p_lon numeric,
    p_expected_version integer,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_branch branches%ROWTYPE;
    v_updated branches%ROWTYPE;
BEGIN
    SELECT rm.actor_id INTO STRICT v_actor FROM local_discovery_resolve_manager(p_clinic, p_branch) rm;

    IF p_expected_version IS NULL THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF (p_lat IS NULL) <> (p_lon IS NULL) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF p_lat IS NOT NULL AND (p_lat < -90 OR p_lat > 90 OR p_lon < -180 OR p_lon > 180) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_branch
    FROM branches
    WHERE clinic_id = p_clinic AND id = p_branch
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_branch.version <> p_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    UPDATE branches
    SET lat = p_lat,
        lon = p_lon,
        approved_revision = CASE
            WHEN approved_revision = version THEN version + 1
            ELSE approved_revision
        END
    WHERE clinic_id = p_clinic AND id = p_branch
    RETURNING * INTO v_updated;

    IF v_updated.approved_revision = v_updated.version THEN
        UPDATE verifications
        SET branch_revision = v_updated.version
        WHERE clinic_id = p_clinic
          AND branch_id = p_branch
          AND branch_revision = p_expected_version
          AND status = 'approved';
    END IF;

    PERFORM local_discovery_audit_append(
        v_actor, p_clinic, p_branch, 'branch_coordinates_update', 'allow', 'authorized', p_request
    );
    RETURN jsonb_build_object(
        'clinic_id', v_updated.clinic_id,
        'branch_id', v_updated.id,
        'version', v_updated.version,
        'approved_revision', v_updated.approved_revision,
        'lat', v_updated.lat,
        'lon', v_updated.lon
    );
END
$$;
