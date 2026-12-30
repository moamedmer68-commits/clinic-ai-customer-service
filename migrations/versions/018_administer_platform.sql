CREATE TABLE platform_decisions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid REFERENCES clinics(id),
    maker_id uuid NOT NULL REFERENCES users(id),
    checker_id uuid REFERENCES users(id),
    action text NOT NULL CHECK (action IN ('suspend', 'reopen', 'enable_publication', 'disable_publication')),
    reason_code text NOT NULL CHECK (reason_code IN ('verification', 'continuity', 'policy', 'rollback')),
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'applied', 'declined')),
    maker_mfa_at timestamptz NOT NULL,
    checker_mfa_at timestamptz,
    expected_revision integer NOT NULL CHECK (expected_revision > 0),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    before_status text NOT NULL CHECK (before_status IN ('active', 'suspended', 'enabled', 'disabled')),
    after_status text CHECK (after_status IN ('active', 'suspended', 'enabled', 'disabled')),
    after_revision integer,
    rollback_of uuid REFERENCES platform_decisions(id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    decided_at timestamptz,
    request_key text NOT NULL CHECK (request_key ~ '^[A-Za-z0-9_-]{1,128}$'),
    decision_key text CHECK (decision_key ~ '^[A-Za-z0-9_-]{1,128}$'),
    CHECK (checker_id <> maker_id),
    CHECK (action NOT IN ('suspend', 'reopen') OR clinic_id IS NOT NULL),
    CHECK ((state = 'pending') = (checker_id IS NULL AND decided_at IS NULL AND checker_mfa_at IS NULL)),
    CHECK ((state = 'applied') = (after_status IS NOT NULL AND after_revision IS NOT NULL)),
    CHECK (expires_at > created_at),
    UNIQUE (maker_id, request_key)
);
CREATE INDEX platform_decision_clinic ON platform_decisions(clinic_id, created_at DESC);
CREATE INDEX platform_decision_queue ON platform_decisions(created_at DESC, id) WHERE state = 'pending';

CREATE TABLE platform_admin_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid,
    decision_id uuid,
    action text NOT NULL CHECK (action IN ('read', 'propose', 'decide', 'branding', 'export_create', 'export_download', 'export_revoke')),
    result text NOT NULL CHECK (result IN ('allow', 'deny')),
    reason_code text,
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,128}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TRIGGER platform_admin_audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON platform_admin_audit
    FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

CREATE TABLE platform_audit_exports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid NOT NULL REFERENCES users(id),
    session_id uuid NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('decision_review', 'compliance_review')),
    key_digest text NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    downloaded_at timestamptz,
    revoked_at timestamptz,
    CHECK (num_nonnulls(downloaded_at, revoked_at) <= 1),
    UNIQUE(actor_id, key_digest)
);

CREATE FUNCTION platform_admin_is_reviewer(p_user uuid) RETURNS boolean
LANGUAGE sql VOLATILE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM users u
        JOIN user_roles g ON g.user_id = u.id AND g.clinic_id IS NULL AND g.revoked_at IS NULL
        JOIN roles r ON r.id = g.role_id AND r.scope = 'platform' AND r.enabled AND r.code = 'platform_super_admin'
        WHERE u.id = p_user AND u.status = 'active' AND u.audience = 'platform'
          AND (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved')
    )
$$;
REVOKE ALL ON FUNCTION platform_admin_is_reviewer(uuid) FROM PUBLIC;

CREATE FUNCTION platform_admin_denial(p_action text, p_reason text, p_request text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO platform_admin_audit(actor_id, action, result, reason_code, request_id)
        VALUES ((SELECT actor_id FROM account_session_identity()), p_action, 'deny',
            CASE WHEN p_reason IN ('unauthorized', 'forbidden', 'mfa_required', 'not_found', 'conflict',
                'expired', 'stale_revision', 'validation_error', 'self_approval_forbidden') THEN p_reason ELSE 'unavailable' END,
            p_request)
$$;

CREATE FUNCTION platform_admin_project(d platform_decisions) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
    SELECT jsonb_build_object('id', d.id, 'clinic_id', d.clinic_id, 'action', d.action,
        'state', CASE WHEN d.state = 'pending' AND d.expires_at <= statement_timestamp() THEN 'expired' ELSE d.state END,
        'before_status', d.before_status, 'after_status', d.after_status, 'expected_revision', d.expected_revision,
        'after_revision', d.after_revision, 'version', d.version, 'reason_code', d.reason_code,
        'maker_id', d.maker_id, 'checker_id', d.checker_id, 'rollback_of', d.rollback_of,
        'expires_at', d.expires_at, 'decided_at', d.decided_at)
$$;
REVOKE ALL ON FUNCTION platform_admin_project(platform_decisions) FROM PUBLIC;

CREATE FUNCTION platform_admin_propose(p_clinic uuid, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    c clinics%ROWTYPE;
    flag feature_flags%ROWTYPE;
    d platform_decisions%ROWTYPE;
    original platform_decisions%ROWTYPE;
    what text := p_input->>'action';
    reason text := p_input->>'reason_code';
    replay_key text := p_input->>'key';
    rollback uuid := (p_input->>'rollback_of')::uuid;
    expected integer := (p_input->>'revision')::integer;
    current_revision integer;
    current_status text;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'platform' OR NOT platform_admin_is_reviewer(who.actor_id)
        OR NOT directory_has_platform_permission(who.actor_id, 'directory.suspend') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    IF coalesce(replay_key, '') !~ '^[A-Za-z0-9_-]{1,128}$'
        OR coalesce(what, '') NOT IN ('suspend', 'reopen', 'enable_publication', 'disable_publication', 'rollback')
        OR coalesce(reason, '') NOT IN ('verification', 'continuity', 'policy', 'rollback')
        OR (what = 'rollback') <> (rollback IS NOT NULL) OR (reason = 'rollback') <> (rollback IS NOT NULL) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF p_clinic IS NOT NULL THEN
        SELECT * INTO c FROM clinics WHERE id = p_clinic;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        IF directory_is_practice_affiliated(who.actor_id, p_clinic) THEN RAISE EXCEPTION 'forbidden'; END IF;
    END IF;

    IF rollback IS NOT NULL THEN
        SELECT * INTO original FROM platform_decisions
            WHERE id = rollback AND clinic_id IS NOT DISTINCT FROM p_clinic AND state = 'applied';
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        what := CASE original.before_status WHEN 'active' THEN 'reopen' WHEN 'suspended' THEN 'suspend'
            WHEN 'enabled' THEN 'enable_publication' ELSE 'disable_publication' END;
        IF original.after_revision <> expected THEN RAISE EXCEPTION 'stale_revision'; END IF;
    END IF;
    IF what IN ('suspend', 'reopen') THEN
        SELECT * INTO c FROM clinics WHERE id = p_clinic FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        current_revision := c.policy_version;
        current_status := c.status;
    ELSE
        PERFORM pg_advisory_xact_lock(820, 1);
        SELECT * INTO flag FROM feature_flags WHERE clinic_id IS NOT DISTINCT FROM p_clinic AND key = 'clinic.published';
        current_revision := coalesce(flag.version, 1);
        current_status := CASE WHEN coalesce(flag.enabled, true) THEN 'enabled' ELSE 'disabled' END;
    END IF;
    PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    IF NOT platform_admin_is_reviewer(who.actor_id)
        OR NOT directory_has_platform_permission(who.actor_id, 'directory.suspend') THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO d FROM platform_decisions WHERE maker_id = who.actor_id AND request_key = replay_key;
    IF FOUND THEN
        IF d.clinic_id IS DISTINCT FROM p_clinic OR d.action <> what OR d.reason_code <> reason
            OR d.expected_revision IS DISTINCT FROM expected OR d.rollback_of IS DISTINCT FROM rollback THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        RETURN platform_admin_project(d);
    END IF;
    IF current_revision IS DISTINCT FROM expected THEN RAISE EXCEPTION 'stale_revision'; END IF;
    IF (what = 'suspend' AND current_status <> 'active') OR (what = 'reopen' AND current_status <> 'suspended')
        OR (what = 'enable_publication' AND current_status <> 'disabled')
        OR (what = 'disable_publication' AND current_status <> 'enabled') THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    INSERT INTO platform_decisions(clinic_id, maker_id, maker_mfa_at, action, reason_code, expected_revision,
        before_status, rollback_of, expires_at, request_key)
    VALUES (p_clinic, who.actor_id, who.mfa_at, what, reason, expected, current_status, rollback,
        clock_timestamp() + interval '30 minutes', replay_key) RETURNING * INTO d;
    INSERT INTO platform_admin_audit(actor_id, decision_id, action, result, request_id)
        VALUES (who.actor_id, d.id, 'propose', 'allow', p_request);
    RETURN platform_admin_project(d);
END
$$;

CREATE FUNCTION platform_admin_decide(p_id uuid, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    c clinics%ROWTYPE;
    flag feature_flags%ROWTYPE;
    d platform_decisions%ROWTYPE;
    verdict text := p_input->>'decision';
    replay_key text := p_input->>'key';
    expected integer := (p_input->>'revision')::integer;
    applied_status text;
    applied_revision integer;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'platform' OR NOT platform_admin_is_reviewer(who.actor_id)
        OR NOT directory_has_platform_permission(who.actor_id, 'directory.suspend') THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    IF coalesce(verdict, '') NOT IN ('apply', 'decline')
        OR coalesce(replay_key, '') !~ '^[A-Za-z0-9_-]{1,128}$' THEN RAISE EXCEPTION 'validation_error'; END IF;
    SELECT * INTO d FROM platform_decisions WHERE id = p_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF d.maker_id = who.actor_id THEN RAISE EXCEPTION 'self_approval_forbidden'; END IF;
    IF directory_is_practice_affiliated(who.actor_id, d.clinic_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF d.state <> 'pending' THEN
        IF d.checker_id = who.actor_id AND d.decision_key = replay_key
            AND d.version = expected + 1 AND (d.state = 'applied') = (verdict = 'apply') THEN
            RETURN platform_admin_project(d);
        END IF;
        RAISE EXCEPTION 'conflict';
    END IF;
    IF d.version IS DISTINCT FROM expected THEN RAISE EXCEPTION 'stale_revision'; END IF;
    IF d.expires_at <= clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
    IF verdict = 'apply' THEN
        IF NOT platform_admin_is_reviewer(d.maker_id)
            OR NOT directory_has_platform_permission(d.maker_id, 'directory.suspend')
            OR directory_is_practice_affiliated(d.maker_id, d.clinic_id) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        IF d.action IN ('suspend', 'reopen') THEN
            SELECT * INTO c FROM clinics WHERE id = d.clinic_id FOR UPDATE;
            IF c.policy_version <> d.expected_revision OR c.status <> d.before_status THEN
                RAISE EXCEPTION 'stale_revision';
            END IF;
            PERFORM directory_clinic_control(who.actor_id, who.mfa_at, jsonb_build_object('clinic_id', d.clinic_id,
                'action', d.action, 'reason_code', d.reason_code, 'idempotency_key', 'platform-' || d.id::text));
            SELECT * INTO STRICT c FROM clinics WHERE id = d.clinic_id;
            applied_status := c.status;
            applied_revision := c.policy_version;
        ELSE
            PERFORM pg_advisory_xact_lock(820, 1);
            PERFORM workplace_assert_fresh_mfa(who.mfa_at);
            IF NOT platform_admin_is_reviewer(who.actor_id)
                OR NOT directory_has_platform_permission(who.actor_id, 'directory.suspend') THEN RAISE EXCEPTION 'forbidden'; END IF;
            SELECT * INTO flag FROM feature_flags
                WHERE clinic_id IS NOT DISTINCT FROM d.clinic_id AND key = 'clinic.published' FOR UPDATE;
            IF coalesce(flag.version, 1) <> d.expected_revision
                OR (CASE WHEN coalesce(flag.enabled, true) THEN 'enabled' ELSE 'disabled' END) <> d.before_status THEN
                RAISE EXCEPTION 'stale_revision';
            END IF;
            IF d.action = 'enable_publication' AND d.clinic_id IS NOT NULL AND EXISTS (
                SELECT FROM feature_flags global_flag WHERE clinic_id IS NULL AND key = 'clinic.published'
                    AND NOT enabled AND (expires_at IS NULL OR expires_at > clock_timestamp())
            ) THEN RAISE EXCEPTION 'conflict'; END IF;
            INSERT INTO feature_flags(clinic_id, key, enabled, changed_by, version)
                VALUES (d.clinic_id, 'clinic.published', d.action = 'enable_publication', who.actor_id, 2)
                ON CONFLICT (clinic_id, key) DO UPDATE SET enabled = excluded.enabled,
                    changed_by = excluded.changed_by, audience = '{}'::jsonb, expires_at = NULL
                RETURNING * INTO flag;
            IF NOT flag.enabled THEN
                UPDATE directory_continuity_obligations SET status = 'follow_up_required'
                    WHERE (d.clinic_id IS NULL OR clinic_id = d.clinic_id) AND status = 'booked';
            END IF;
            applied_status := CASE WHEN flag.enabled THEN 'enabled' ELSE 'disabled' END;
            applied_revision := flag.version;
        END IF;
    END IF;
    UPDATE platform_decisions SET state = CASE verdict WHEN 'apply' THEN 'applied' ELSE 'declined' END,
        checker_id = who.actor_id, checker_mfa_at = who.mfa_at, decided_at = clock_timestamp(),
        after_status = applied_status, after_revision = applied_revision,
        decision_key = replay_key, version = version + 1 WHERE id = d.id RETURNING * INTO d;
    INSERT INTO platform_admin_audit(actor_id, decision_id, action, result, request_id)
        VALUES (who.actor_id, d.id, 'decide', 'allow', p_request);
    RETURN platform_admin_project(d);
END
$$;

CREATE FUNCTION platform_admin_read(p_view text, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    reply jsonb;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'platform' THEN RAISE EXCEPTION 'forbidden'; END IF;
    IF p_view = 'health' THEN
        reply := support_gov_admin_health(false, p_request);
        reply := reply || jsonb_build_object('items', (
            SELECT coalesce(jsonb_agg(jsonb_build_object('component', component, 'status', info->>'status')),
                '[]'::jsonb) FROM jsonb_each(reply->'components') health(component, info) WHERE info ? 'status'
        ) || (reply->'incidents'));
    ELSE
        IF NOT platform_admin_is_reviewer(who.actor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
        CASE p_view
            WHEN 'overview' THEN
                SELECT jsonb_build_object('active_clinics', (SELECT count(*) FROM clinics WHERE status = 'active'),
                    'pending_decisions', (SELECT count(*) FROM platform_decisions WHERE state = 'pending'
                        AND expires_at > statement_timestamp()),
                    'pending_verifications', (SELECT count(*) FROM verifications WHERE status = 'pending'),
                    'billing_exceptions', (SELECT count(*) FROM checkout_sessions WHERE state = 'review'))
                INTO reply;
            WHEN 'decisions' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(platform_admin_project(q) ORDER BY q.created_at DESC),
                    '[]'::jsonb)) INTO reply FROM (
                    SELECT d.* FROM platform_decisions d ORDER BY d.created_at DESC, d.id DESC LIMIT 100
                ) q;
            WHEN 'clinics' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q) ORDER BY q.name_en, q.id), '[]'::jsonb))
                INTO reply FROM (
                    SELECT id, name_en, name_ar, status, policy_version FROM clinics ORDER BY name_en, id LIMIT 100
                ) q;
            WHEN 'doctors' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO reply FROM (
                    SELECT id, status FROM verifications WHERE doctor_id IS NOT NULL ORDER BY created_at DESC LIMIT 100
                ) q;
            WHEN 'users' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO reply FROM (
                    SELECT id, status, audience FROM users WHERE audience IN ('platform', 'staff')
                    ORDER BY created_at DESC LIMIT 100
                ) q;
            WHEN 'catalog' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO reply FROM (
                    SELECT code, name_ar, name_en, active FROM areas ORDER BY code LIMIT 100
                ) q;
            WHEN 'payments' THEN
                reply := billing_admin_exceptions(p_request);
                reply := jsonb_build_object('items', reply->'exceptions');
            WHEN 'subscriptions' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO reply FROM (
                    SELECT s.plan_code, s.plan_revision, s.period_end, s.clinic_id,
                        subscription_state(s, statement_timestamp()) AS state,
                        p.limits->'branches' AS branch_limit, p.limits->'doctors' AS doctor_limit,
                        p.limits->'staff_seats' AS seat_limit, p.limits->'ai_conversations' AS assistant_limit
                    FROM subscriptions s JOIN subscription_plans() p ON (p.code, p.revision) = (s.plan_code, s.plan_revision)
                    WHERE s.closed_at IS NULL ORDER BY s.clinic_id LIMIT 100
                ) q;
            WHEN 'analytics' THEN
                SELECT jsonb_build_object('window_days', 30, 'suppressed', count(*) < 5,
                    'visits', CASE WHEN count(*) >= 5 THEN count(*) END) INTO reply
                FROM appointments WHERE created_at > statement_timestamp() - interval '30 days';
            WHEN 'ai' THEN
                SELECT jsonb_build_object('window_days', 30, 'suppressed', count(*) < 5,
                    'assistant_calls', CASE WHEN count(*) >= 5 THEN count(*) END,
                    'average_latency_ms', CASE WHEN count(*) >= 5 THEN round(avg(latency_ms)) END) INTO reply
                FROM ai_usage WHERE created_at > statement_timestamp() - interval '30 days';
            WHEN 'settings' THEN
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO reply FROM (
                    SELECT id, key, clinic_id, enabled, version, expires_at FROM feature_flags
                        ORDER BY key, clinic_id, id LIMIT 100
                ) q;
            WHEN 'audit' THEN
                PERFORM workplace_assert_fresh_mfa(who.mfa_at);
                SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO reply FROM (
                    SELECT id, action, result, created_at, decision_id FROM platform_admin_audit
                        ORDER BY created_at DESC, id DESC LIMIT 100
                ) q;
            WHEN 'privacy' THEN
                SELECT jsonb_build_object('active_holds', (SELECT count(*) FROM legal_holds WHERE released_at IS NULL),
                    'retention_rules', (SELECT count(*) FROM retention_rules)) INTO reply;
            ELSE
                RAISE EXCEPTION 'not_found';
        END CASE;
    END IF;

    INSERT INTO platform_admin_audit(actor_id, action, result, request_id)
        VALUES (who.actor_id, 'read', 'allow', p_request);
    RETURN reply;
END
$$;

CREATE FUNCTION platform_admin_branding(p_clinic uuid, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    c clinics%ROWTYPE;
    theme text := p_input->>'theme';
    change_request jsonb;
    answer jsonb;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'staff' OR NOT workplace_is_owner(who.actor_id, p_clinic) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    IF coalesce(theme, '') NOT IN ('default', 'navy', 'forest') THEN RAISE EXCEPTION 'validation_error'; END IF;

    SELECT * INTO c FROM clinics WHERE id = p_clinic FOR UPDATE;
    IF NOT FOUND OR NOT workplace_is_owner(who.actor_id, p_clinic) THEN RAISE EXCEPTION 'not_found'; END IF;
    change_request := jsonb_build_object('theme', theme, 'revision', p_input->>'revision',
        'idempotency_key', p_input->>'key');
    answer := directory_receipt_get(who.actor_id, c.id, 'platform_branding', change_request);
    IF answer IS NOT NULL THEN RETURN answer; END IF;
    IF c.version IS DISTINCT FROM (p_input->>'revision')::integer THEN RAISE EXCEPTION 'stale_revision'; END IF;

    UPDATE clinics SET public_profile = public_profile || jsonb_build_object('theme', theme)
        WHERE id = p_clinic RETURNING * INTO c;
    answer := jsonb_build_object('clinic_id', c.id, 'theme', theme, 'version', c.version);
    PERFORM directory_receipt_save(who.actor_id, c.id, 'platform_branding', change_request, answer);
    INSERT INTO platform_admin_audit(actor_id, action, result, request_id)
        VALUES (who.actor_id, 'branding', 'allow', p_request);
    RETURN answer;
END
$$;

CREATE FUNCTION platform_admin_export(p_action text, p_id uuid, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    job platform_audit_exports%ROWTYPE;
    p_now timestamptz;
    answer jsonb;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'platform' OR NOT platform_admin_is_reviewer(who.actor_id) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(who.mfa_at);
    IF p_action = 'export_create' THEN
        IF coalesce(p_input->>'purpose', '') NOT IN ('decision_review', 'compliance_review')
            OR coalesce(p_input->>'key', '') !~ '^[A-Za-z0-9_-]{1,128}$' THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        p_now := clock_timestamp();
        INSERT INTO platform_audit_exports(actor_id, session_id, purpose, key_digest, created_at, expires_at)
            VALUES (who.actor_id, who.session_id, p_input->>'purpose', workplace_digest(p_input->>'key'),
                    p_now, p_now + interval '5 minutes')
            ON CONFLICT (actor_id, key_digest) DO NOTHING RETURNING * INTO job;
        IF NOT FOUND THEN
            SELECT * INTO STRICT job FROM platform_audit_exports
                WHERE actor_id = who.actor_id AND key_digest = workplace_digest(p_input->>'key');
            IF job.session_id <> who.session_id OR job.purpose <> p_input->>'purpose' THEN
                RAISE EXCEPTION 'conflict';
            END IF;
        END IF;
        IF job.expires_at <= clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
        answer := jsonb_build_object('id', job.id, 'purpose', job.purpose, 'expires_at', job.expires_at,
            'status', CASE WHEN job.downloaded_at IS NOT NULL THEN 'downloaded'
                           WHEN job.revoked_at IS NOT NULL THEN 'revoked' ELSE 'ready' END);
    ELSIF p_action IN ('export_download', 'export_revoke') THEN
        SELECT * INTO job FROM platform_audit_exports
            WHERE id = p_id AND actor_id = who.actor_id AND session_id = who.session_id FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        SELECT * INTO who FROM account_session_identity();
        IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
        IF NOT platform_admin_is_reviewer(who.actor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
        PERFORM workplace_assert_fresh_mfa(who.mfa_at);
        p_now := clock_timestamp();
        IF job.expires_at <= p_now OR job.downloaded_at IS NOT NULL OR job.revoked_at IS NOT NULL THEN
            RAISE EXCEPTION 'expired';
        END IF;
        IF p_action = 'export_revoke' THEN
            UPDATE platform_audit_exports SET revoked_at = p_now WHERE id = job.id;
            answer := jsonb_build_object('id', job.id, 'status', 'revoked');
        ELSE
            SELECT jsonb_build_object('purpose', job.purpose, 'as_of', job.created_at,
                      'items', coalesce(jsonb_agg(to_jsonb(events) ORDER BY created_at DESC, id DESC), '[]'::jsonb))
                INTO answer FROM (
                    SELECT id, actor_id, decision_id, action, result, created_at FROM platform_admin_audit
                    WHERE created_at < job.created_at AND (job.purpose = 'compliance_review' OR decision_id IS NOT NULL)
                    ORDER BY created_at DESC, id DESC LIMIT 100
                ) events;
            UPDATE platform_audit_exports SET downloaded_at = p_now WHERE id = job.id;
        END IF;
    ELSE
        RAISE EXCEPTION 'validation_error';
    END IF;
    INSERT INTO platform_admin_audit(actor_id, action, result, reason_code, request_id)
        VALUES (who.actor_id, p_action, 'allow', job.purpose, p_request);
    RETURN answer;
END
$$;
