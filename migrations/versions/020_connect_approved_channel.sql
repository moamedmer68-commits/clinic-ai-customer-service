CREATE TABLE approved_channel_links (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL REFERENCES clinics(id),
    branch_id uuid NOT NULL,
    owner_id uuid NOT NULL REFERENCES users(id),
    reviewer_id uuid REFERENCES users(id),
    purpose text NOT NULL DEFAULT 'busy_interval_preview' CHECK (purpose = 'busy_interval_preview'),
    consent_revision integer NOT NULL CHECK (consent_revision = 1),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'declined', 'disconnected')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    request_key text NOT NULL CHECK (request_key ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    decided_at timestamptz,
    disconnected_at timestamptz,
    CHECK (expires_at > created_at),
    CHECK (reviewer_id <> owner_id),
    CHECK ((reviewer_id IS NULL) = (decided_at IS NULL)),
    CHECK (status NOT IN ('active', 'declined') OR reviewer_id IS NOT NULL),
    CHECK ((status = 'disconnected') = (disconnected_at IS NOT NULL)),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches(clinic_id, id),
    UNIQUE (clinic_id, owner_id, request_key)
);
CREATE UNIQUE INDEX approved_channel_one_live_link ON approved_channel_links(clinic_id)
    WHERE status IN ('pending', 'active');

CREATE TABLE approved_channel_receipts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    event_key uuid UNIQUE NOT NULL,
    link_id uuid NOT NULL REFERENCES approved_channel_links(id),
    digest text NOT NULL CHECK (digest ~ '^[a-f0-9]{64}$'),
    starts_at timestamptz,
    ends_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    discarded_at timestamptz,
    CHECK ((discarded_at IS NULL) = (starts_at IS NOT NULL AND ends_at IS NOT NULL)),
    CHECK (ends_at > starts_at)
);
CREATE INDEX approved_channel_receipt_link ON approved_channel_receipts(link_id, created_at);

CREATE TABLE approved_channel_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid,
    link_id uuid,
    action text NOT NULL CHECK (action IN ('read', 'request', 'decide', 'disconnect', 'receive', 'deny')),
    result text NOT NULL CHECK (result IN ('allow', 'deny', 'conflict')),
    reason_code text,
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TRIGGER approved_channel_audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON approved_channel_audit
    FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

CREATE FUNCTION approved_channel_deny(p_reason text, p_request text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO approved_channel_audit(actor_id, action, result, reason_code, request_id)
    VALUES ((SELECT actor_id FROM account_session_identity()), 'deny', 'deny',
        CASE WHEN p_reason IN ('unauthorized', 'forbidden', 'not_found', 'conflict', 'expired',
            'stale_revision', 'validation_error', 'mfa_required') THEN p_reason ELSE 'unavailable' END, p_request)
$$;

CREATE FUNCTION approved_channel_projection(l approved_channel_links) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object('id', l.id, 'branch_id', l.branch_id, 'provider', 'sandbox_calendar',
        'purpose', l.purpose, 'revision', l.version, 'consent_revision', l.consent_revision,
        'status', CASE WHEN l.status IN ('pending', 'active') AND l.expires_at <= statement_timestamp()
                       THEN 'expired' ELSE l.status END,
        'expires_at', l.expires_at, 'disconnected_at', l.disconnected_at, 'cost_minor', 0,
        'fields', jsonb_build_array('starts_at', 'ends_at', 'busy'), 'manual_booking_available', true,
        'last_received_at', (SELECT max(r.created_at) FROM approved_channel_receipts r WHERE r.link_id = l.id),
        'preview', CASE WHEN l.status = 'active' AND l.expires_at > statement_timestamp() THEN (
            SELECT coalesce(jsonb_agg(jsonb_build_object('starts_at', recent.starts_at, 'ends_at', recent.ends_at,
                'busy', true) ORDER BY recent.starts_at), '[]'::jsonb)
            FROM (SELECT starts_at, ends_at FROM approved_channel_receipts r WHERE r.link_id = l.id
                AND r.discarded_at IS NULL ORDER BY r.created_at DESC, r.id DESC LIMIT 10) recent
        ) ELSE '[]'::jsonb END)
$$;
REVOKE ALL ON FUNCTION approved_channel_projection(approved_channel_links) FROM PUBLIC;

CREATE FUNCTION approved_channel_workplaces() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE who record;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'staff' THEN RAISE EXCEPTION 'forbidden'; END IF;
    RETURN (SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb))
        FROM (SELECT b.clinic_id, b.id AS branch_id, c.name_ar, c.name_en, b.name_ar AS branch_ar, b.name_en AS branch_en
            FROM clinic_memberships m JOIN clinics c ON c.id = m.clinic_id JOIN branches b ON b.clinic_id = c.id
            WHERE m.user_id = who.actor_id AND m.status = 'active' AND b.status = 'active'
                AND workplace_is_owner(who.actor_id, c.id) ORDER BY b.id LIMIT 100) q);
END
$$;

CREATE FUNCTION approved_channel_command(p_action text, p_clinic uuid, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    l approved_channel_links%ROWTYPE;
    at_time timestamptz := clock_timestamp();
    answer jsonb;
    proposed_branch uuid := (p_input->>'branch_id')::uuid;
    link_id uuid := (p_input->>'link_id')::uuid;
    expected integer := (p_input->>'revision')::integer;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF p_action IN ('decide', 'queue') THEN
        IF who.audience <> 'platform' OR NOT platform_admin_is_reviewer(who.actor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
        PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    ELSIF who.audience <> 'staff' OR NOT workplace_is_owner(who.actor_id, p_clinic) THEN
        RAISE EXCEPTION 'not_found';
    ELSIF p_action IN ('request', 'disconnect') THEN
        PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    END IF;
    CASE p_action
        WHEN 'read' THEN
            SELECT jsonb_build_object('items', coalesce(jsonb_agg(approved_channel_projection(q)
                ORDER BY q.created_at DESC), '[]'::jsonb)) INTO answer FROM (
                SELECT x.* FROM approved_channel_links x WHERE x.clinic_id = p_clinic
                    ORDER BY x.created_at DESC, x.id DESC LIMIT 25
            ) q;
        WHEN 'queue' THEN
            SELECT jsonb_build_object('items', coalesce(jsonb_agg(approved_channel_projection(q)
                || jsonb_build_object('clinic_id', q.clinic_id) ORDER BY q.created_at), '[]'::jsonb))
                INTO answer FROM (
                SELECT x.* FROM approved_channel_links x WHERE x.status = 'pending' AND x.expires_at > at_time
                    ORDER BY x.created_at, x.id LIMIT 100
            ) q;
        WHEN 'request' THEN
            IF (p_input->>'consent_revision')::integer IS DISTINCT FROM 1
                OR (p_input->>'approved_fields_only')::boolean IS DISTINCT FROM true
                OR coalesce(p_input->>'key', '') !~ '^[A-Za-z0-9_-]{1,128}$' THEN RAISE EXCEPTION 'validation_error'; END IF;
            PERFORM FROM clinics WHERE id = p_clinic FOR UPDATE;
            IF NOT workplace_is_owner(who.actor_id, p_clinic) THEN RAISE EXCEPTION 'not_found'; END IF;
            IF NOT EXISTS (SELECT FROM branches WHERE id = proposed_branch AND clinic_id = p_clinic AND status = 'active') THEN
                RAISE EXCEPTION 'not_found';
            END IF;
            SELECT * INTO l FROM approved_channel_links WHERE clinic_id = p_clinic AND owner_id = who.actor_id
                AND request_key = workplace_digest(p_input->>'key');
            IF FOUND THEN
                IF l.branch_id <> proposed_branch THEN RAISE EXCEPTION 'conflict'; END IF;
                RETURN approved_channel_projection(l);
            END IF;
            INSERT INTO approved_channel_links(clinic_id, branch_id, owner_id, consent_revision, request_key, expires_at)
                VALUES (p_clinic, proposed_branch, who.actor_id, 1, workplace_digest(p_input->>'key'), at_time + interval '7 days')
                RETURNING * INTO l;
        WHEN 'decide' THEN
            SELECT * INTO l FROM approved_channel_links WHERE id = link_id FOR UPDATE;
            IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
            IF l.owner_id = who.actor_id OR directory_is_practice_affiliated(who.actor_id, l.clinic_id) THEN
                RAISE EXCEPTION 'forbidden';
            END IF;
            IF l.version IS DISTINCT FROM expected THEN RAISE EXCEPTION 'stale_revision'; END IF;
            IF l.status <> 'pending' THEN RAISE EXCEPTION 'conflict'; END IF;
            IF l.expires_at <= clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
            IF NOT workplace_is_owner(l.owner_id, l.clinic_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
            PERFORM workplace_assert_fresh_mfa(who.mfa_at);
            IF p_input->>'decision' = 'approve' THEN
                IF p_input->'checks' IS DISTINCT FROM
                    '{"demand":true,"privacy":true,"cost":true,"fallback":true,"safety":true}'::jsonb THEN
                    RAISE EXCEPTION 'validation_error';
                END IF;
                UPDATE approved_channel_links SET status = 'active', version = version + 1,
                    reviewer_id = who.actor_id, decided_at = clock_timestamp() WHERE id = l.id RETURNING * INTO l;
            ELSIF p_input->>'decision' = 'decline' THEN
                UPDATE approved_channel_links SET status = 'declined', version = version + 1,
                    reviewer_id = who.actor_id, decided_at = clock_timestamp() WHERE id = l.id RETURNING * INTO l;
            ELSE
                RAISE EXCEPTION 'validation_error';
            END IF;
        WHEN 'disconnect' THEN
            SELECT * INTO l FROM approved_channel_links WHERE id = link_id AND clinic_id = p_clinic FOR UPDATE;
            IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
            IF l.status = 'disconnected' THEN RETURN approved_channel_projection(l); END IF;
            IF l.version IS DISTINCT FROM expected THEN RAISE EXCEPTION 'stale_revision'; END IF;
            IF l.status NOT IN ('active', 'pending') THEN RAISE EXCEPTION 'conflict'; END IF;
            IF NOT workplace_is_owner(who.actor_id, p_clinic) THEN RAISE EXCEPTION 'not_found'; END IF;
            UPDATE approved_channel_links SET status = 'disconnected', disconnected_at = clock_timestamp(), version = version + 1
                WHERE id = l.id RETURNING * INTO l;
            UPDATE approved_channel_receipts SET starts_at = NULL, ends_at = NULL, discarded_at = l.disconnected_at
                WHERE approved_channel_receipts.link_id = l.id AND discarded_at IS NULL;
        ELSE
            RAISE EXCEPTION 'validation_error';
    END CASE;
    INSERT INTO approved_channel_audit(actor_id, link_id, action, result, request_id)
        VALUES (who.actor_id, l.id, CASE WHEN p_action = 'queue' THEN 'read' ELSE p_action END, 'allow', p_request);
    RETURN coalesce(answer, approved_channel_projection(l));
END
$$;

CREATE FUNCTION approved_channel_receive(p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    l approved_channel_links%ROWTYPE;
    receipt approved_channel_receipts%ROWTYPE;
    starts timestamptz := (p_input->>'starts_at')::timestamptz;
    finishes timestamptz := (p_input->>'ends_at')::timestamptz;
    replayed boolean;
BEGIN
    IF p_input->>'source' IS DISTINCT FROM 'sandbox_calendar'
        OR (p_input->>'schema_revision')::integer IS DISTINCT FROM 1
        OR (p_input->>'busy')::boolean IS DISTINCT FROM true
        OR coalesce(p_input->>'digest', '') !~ '^[a-f0-9]{64}$'
        OR starts IS NULL OR finishes IS NULL OR starts >= finishes OR finishes > starts + interval '24 hours' THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO l FROM approved_channel_links WHERE id = (p_input->>'link_id')::uuid FOR UPDATE;
    IF NOT FOUND OR l.status <> 'active' OR l.expires_at <= clock_timestamp() OR NOT workplace_is_owner(l.owner_id, l.clinic_id)
        OR NOT EXISTS (SELECT FROM branches WHERE id = l.branch_id AND clinic_id = l.clinic_id AND status = 'active') THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF (p_input->>'link_revision')::integer IS DISTINCT FROM l.version THEN RAISE EXCEPTION 'stale_revision'; END IF;
    INSERT INTO approved_channel_receipts(event_key, link_id, digest, starts_at, ends_at)
        VALUES ((p_input->>'event_key')::uuid, l.id, p_input->>'digest', starts, finishes)
        ON CONFLICT (event_key) DO NOTHING RETURNING * INTO receipt;
    replayed := NOT FOUND;
    IF replayed THEN
        SELECT * INTO STRICT receipt FROM approved_channel_receipts WHERE event_key = (p_input->>'event_key')::uuid;
        IF receipt.link_id <> l.id OR receipt.digest <> p_input->>'digest' THEN
            INSERT INTO approved_channel_audit(action, result, reason_code, link_id, request_id)
                VALUES ('receive', 'conflict', 'altered_replay', l.id, p_request);
            RETURN jsonb_build_object('status', 'review_required');
        END IF;
    END IF;
    INSERT INTO approved_channel_audit(action, result, reason_code, link_id, request_id)
        VALUES ('receive', 'allow', CASE WHEN replayed THEN 'replay' ELSE 'simulated' END, l.id, p_request);
    RETURN jsonb_build_object('receipt_id', receipt.id, 'status', 'reviewable_busy_interval', 'replayed', replayed);
END
$$;
