CREATE TABLE subscriptions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL REFERENCES clinics(id),
    plan_code text NOT NULL CHECK (plan_code IN ('free', 'basic', 'professional', 'premium')),
    plan_revision integer NOT NULL CHECK (plan_revision > 0),
    period_start timestamptz NOT NULL,
    period_end timestamptz NOT NULL CHECK (period_end > period_start),
    trial boolean NOT NULL DEFAULT false,
    renewal_opt_in boolean NOT NULL DEFAULT false,
    renewal_actor_id uuid REFERENCES users(id),
    cancel_at_end boolean NOT NULL DEFAULT false,
    next_plan_code text CHECK (next_plan_code IN ('free', 'basic', 'professional', 'premium')),
    grace_until timestamptz,
    closed_at timestamptz,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    CHECK (NOT trial OR NOT renewal_opt_in),
    CHECK (renewal_opt_in = (renewal_actor_id IS NOT NULL))
);
CREATE UNIQUE INDEX subscriptions_current_clinic ON subscriptions(clinic_id) WHERE closed_at IS NULL;
CREATE UNIQUE INDEX subscriptions_trial_per_clinic ON subscriptions(clinic_id) WHERE trial;

CREATE TABLE subscription_quotes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL REFERENCES clinics(id),
    actor_id uuid NOT NULL REFERENCES users(id),
    plan_code text NOT NULL,
    plan_revision integer NOT NULL,
    expected_version integer NOT NULL,
    kind text NOT NULL CHECK (kind IN ('trial', 'upgrade', 'downgrade', 'renewal')),
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    effective_at timestamptz NOT NULL,
    period_end timestamptz NOT NULL CHECK (period_end > effective_at),
    expires_at timestamptz NOT NULL,
    renewal_opt_in boolean NOT NULL,
    accepted_at timestamptz,
    CHECK (kind <> 'trial' OR (amount_minor = 0 AND NOT renewal_opt_in))
);

CREATE TABLE subscription_invoices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    quote_id uuid NOT NULL UNIQUE REFERENCES subscription_quotes(id),
    automatic_renewal_for uuid UNIQUE REFERENCES subscriptions(id),
    clinic_id uuid NOT NULL REFERENCES clinics(id),
    provider_reference uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    currency text NOT NULL DEFAULT 'EGP' CHECK (currency = 'EGP'),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'expired', 'failed', 'paid', 'review')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX subscription_invoice_pending ON subscription_invoices(clinic_id) WHERE status = 'open';

CREATE TABLE subscription_events (
    event_key text PRIMARY KEY,
    digest text NOT NULL,
    invoice_id uuid NOT NULL REFERENCES subscription_invoices(id),
    observed_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE subscription_usage (
    clinic_id uuid NOT NULL REFERENCES clinics(id),
    metric text NOT NULL CHECK (metric IN ('branches', 'doctors', 'staff_seats', 'ai_conversations')),
    event_id uuid NOT NULL,
    quota_period_end timestamptz NOT NULL,
    state text NOT NULL CHECK (state IN ('reserved', 'consumed', 'released')),
    PRIMARY KEY (clinic_id, metric, event_id)
);
CREATE INDEX subscription_usage_window ON subscription_usage(clinic_id, metric, quota_period_end, state);

CREATE TABLE subscription_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid,
    clinic_id uuid,
    action text NOT NULL CHECK (action IN ('status', 'usage', 'preview', 'change', 'checkout', 'cancel', 'export',
        'simulate', 'callback', 'renewal')),
    result text NOT NULL CHECK (result IN ('allow', 'deny')),
    reason_code text,
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,128}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TRIGGER subscription_audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON subscription_audit
    FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

CREATE TABLE subscription_command_receipts (
    clinic_id uuid NOT NULL REFERENCES clinics(id),
    actor_id uuid NOT NULL REFERENCES users(id),
    key_digest text NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    request_digest text NOT NULL CHECK (request_digest ~ '^[0-9a-f]{64}$'),
    response jsonb NOT NULL,
    PRIMARY KEY (clinic_id, actor_id, key_digest)
);

-- Revision 1 uses synthetic test prices and monthly allocations.
CREATE FUNCTION subscription_plans() RETURNS TABLE(code text, revision integer, amount_minor bigint, limits jsonb)
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog, pg_temp AS $$
    SELECT code, 1, amount, jsonb_build_object(
        'branches', branches, 'doctors', doctors, 'staff_seats', staff, 'ai_conversations', ai
    )
    FROM (VALUES ('free', 0::bigint, 1, 1, 2, 0),
                 ('basic', 20000, 2, 5, 10, 0),
                 ('professional', 45000, 5, 15, 30, 50),
                 ('premium', 80000, 10, 40, 75, 250))
        AS plans(code, amount, branches, doctors, staff, ai)
$$;
REVOKE ALL ON FUNCTION subscription_plans() FROM PUBLIC;

CREATE FUNCTION subscription_catalog() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object('currency', 'EGP', 'cycle', 'monthly', 'sandbox', true,
        'plans', jsonb_agg(to_jsonb(p) ORDER BY p.amount_minor))
    FROM subscription_plans() p
$$;

CREATE FUNCTION subscription_record_denial(p_action text, p_reason text, p_request text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO subscription_audit (actor_id, action, result, reason_code, request_id)
    VALUES ((SELECT actor_id FROM account_session_identity()), p_action, 'deny',
        CASE WHEN p_reason IN ('unauthorized','not_found','forbidden','mfa_required','stale_revision',
            'expired','conflict','idempotency_mismatch','unavailable','validation_error','invalid_event')
            THEN p_reason ELSE 'unavailable' END, p_request)
$$;

CREATE FUNCTION subscription_workplaces() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE who record;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND OR who.audience <> 'staff' THEN RAISE EXCEPTION 'unauthorized'; END IF;
    RETURN (
        SELECT coalesce(jsonb_agg(jsonb_build_object('id', id, 'name_ar', name_ar, 'name_en', name_en)
                 ORDER BY name_en, id), '[]'::jsonb)
        FROM (SELECT c.id, c.name_ar, c.name_en FROM clinics c
            JOIN clinic_memberships m ON m.clinic_id = c.id AND m.user_id = who.actor_id AND m.status = 'active'
            WHERE workplace_is_owner(who.actor_id, c.id) ORDER BY c.name_en, c.id LIMIT 100) owned
    );
END
$$;

CREATE FUNCTION subscription_state(s subscriptions, at_time timestamptz) RETURNS text
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog, pg_temp AS $$
    SELECT CASE WHEN s.id IS NULL THEN 'free'
        WHEN s.period_end > at_time AND s.trial THEN 'trial'
        WHEN s.period_end > at_time THEN 'active'
        WHEN s.cancel_at_end THEN 'cancelled'
        WHEN s.next_plan_code = 'free' THEN 'free'
        WHEN s.grace_until > at_time THEN 'grace'
        ELSE 'restricted' END
$$;
REVOKE ALL ON FUNCTION subscription_state(subscriptions, timestamptz) FROM PUBLIC;

CREATE FUNCTION subscription_staff_seats(p_clinic uuid, p_now timestamptz) RETURNS TABLE(user_id uuid)
LANGUAGE sql STABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT user_id FROM clinic_memberships WHERE clinic_id = p_clinic AND status IN ('active', 'invited')
    UNION
    SELECT recipient_id FROM invitations WHERE clinic_id = p_clinic AND expires_at > p_now
        AND num_nonnulls(accepted_at, rejected_at, revoked_at, expired_at) = 0
$$;
REVOKE ALL ON FUNCTION subscription_staff_seats(uuid, timestamptz) FROM PUBLIC;

CREATE FUNCTION subscription_usage_view(p_clinic uuid, s subscriptions, p_now timestamptz) RETURNS jsonb
LANGUAGE sql STABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    WITH totals(metric, used) AS (
        SELECT 'branches', count(*) FROM branches WHERE clinic_id = p_clinic AND status = 'active'
        UNION ALL SELECT 'doctors', count(DISTINCT d.doctor_id) FROM doctor_branches d JOIN branches b
            ON (b.clinic_id, b.id) = (d.clinic_id, d.branch_id)
            WHERE d.clinic_id = p_clinic AND b.status = 'active' AND d.status = 'active'
        UNION ALL SELECT 'staff_seats', count(*) FROM subscription_staff_seats(p_clinic, p_now)
        UNION ALL SELECT 'ai_conversations', count(*) FROM subscription_usage
            WHERE clinic_id = p_clinic AND metric = 'ai_conversations' AND state = 'consumed'
              AND quota_period_end = s.period_end
    ), usage AS (
        SELECT metric, used,
            coalesce((SELECT count(*) FROM subscription_usage r
                WHERE r.clinic_id = p_clinic AND r.metric = totals.metric AND r.state = 'reserved'
                  AND r.quota_period_end = s.period_end), 0) AS reserved,
            (p.limits->>metric)::bigint AS ceiling
        FROM totals CROSS JOIN subscription_plans() p
        WHERE (p.code, p.revision) = CASE WHEN subscription_state(s, p_now) = 'free' THEN ROW('free'::text, 1)
            ELSE ROW(s.plan_code, s.plan_revision) END
    )
    SELECT jsonb_build_object('state', subscription_state(s, p_now),
        'metrics', jsonb_object_agg(metric, jsonb_build_object(
            'used', used, 'reserved', reserved, 'limit', ceiling,
            'remaining', CASE WHEN subscription_state(s, p_now) IN ('cancelled', 'restricted') THEN 0
                              ELSE greatest(ceiling - used - reserved, 0) END,
            'warning_percent', CASE WHEN used + reserved >= ceiling THEN 100
                WHEN (used + reserved) * 100 >= ceiling * 90 THEN 90
                WHEN (used + reserved) * 100 >= ceiling * 70 THEN 70 ELSE 0 END
        ))) FROM usage
$$;
REVOKE ALL ON FUNCTION subscription_usage_view(uuid, subscriptions, timestamptz) FROM PUBLIC;

CREATE FUNCTION subscription_owner_command(p_clinic uuid, p_action text, p_input jsonb, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    s subscriptions%ROWTYPE;
    q subscription_quotes%ROWTYPE;
    i subscription_invoices%ROWTYPE;
    saved subscription_command_receipts%ROWTYPE;
    who record;
    target record;
    current_price bigint;
    p_now timestamptz := clock_timestamp();
    starts timestamptz;
    ends timestamptz;
    price bigint;
    kind text;
    opts boolean := coalesce((p_input->>'renewal_opt_in')::boolean, false);
    answer jsonb;
    is_mutation boolean := p_action IN ('change', 'checkout', 'cancel');
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF who.audience <> 'staff' OR NOT workplace_is_owner(who.actor_id, p_clinic) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    IF is_mutation OR p_action = 'preview' THEN
        PERFORM FROM clinics WHERE id = p_clinic FOR UPDATE;
        IF NOT workplace_is_owner(who.actor_id, p_clinic) THEN RAISE EXCEPTION 'not_found'; END IF;
        SELECT * INTO who FROM account_session_identity();
        IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
        p_now := clock_timestamp();
    END IF;
    SELECT * INTO s FROM subscriptions WHERE clinic_id = p_clinic AND closed_at IS NULL;

    IF is_mutation THEN
        PERFORM workplace_assert_fresh_mfa(who.mfa_at);
        IF coalesce(p_input->>'key_digest', '') !~ '^[0-9a-f]{64}$'
            OR coalesce(p_input->>'request_digest', '') !~ '^[0-9a-f]{64}$' THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        SELECT * INTO saved FROM subscription_command_receipts
        WHERE (clinic_id, actor_id, key_digest) = (p_clinic, who.actor_id, p_input->>'key_digest');
        IF FOUND THEN
            IF saved.request_digest <> p_input->>'request_digest' THEN RAISE EXCEPTION 'idempotency_mismatch'; END IF;
            RETURN saved.response;
        END IF;
        IF (p_input->>'revision')::integer IS DISTINCT FROM coalesce(s.version, 1) THEN
            RAISE EXCEPTION 'stale_revision';
        END IF;
        UPDATE subscription_invoices pending SET status = 'expired' FROM subscription_quotes quoted
            WHERE pending.quote_id = quoted.id AND pending.clinic_id = p_clinic
                AND pending.status = 'open' AND quoted.expires_at <= p_now;
        IF EXISTS (SELECT FROM subscription_invoices WHERE clinic_id = p_clinic AND status = 'open') THEN
            RAISE EXCEPTION 'conflict';
        END IF;
    END IF;

    CASE p_action
        WHEN 'status' THEN
            answer := jsonb_build_object('plan_code', CASE WHEN subscription_state(s, p_now) = 'free' THEN 'free'
                    ELSE s.plan_code END,
                'plan_revision', coalesce(s.plan_revision, 1), 'version', coalesce(s.version, 1),
                'state', subscription_state(s, p_now), 'period_start', s.period_start, 'period_end', s.period_end,
                'grace_until', s.grace_until, 'renewal_opt_in', coalesce(s.renewal_opt_in, false),
                'cancel_at_end', coalesce(s.cancel_at_end, false), 'next_plan_code', s.next_plan_code);
        WHEN 'usage' THEN
            answer := subscription_usage_view(p_clinic, s, p_now);
        WHEN 'export' THEN
            SELECT jsonb_build_object('currency', 'EGP', 'invoices', coalesce(jsonb_agg(
                jsonb_build_object('id', id, 'amount_minor', amount_minor, 'status', status, 'created_at', created_at)
                ORDER BY created_at DESC), '[]'::jsonb)) INTO answer
            FROM (SELECT invoice.id, invoice.amount_minor, invoice.created_at,
                      CASE WHEN invoice.status = 'open' AND quoted.expires_at <= p_now THEN 'expired'
                           ELSE invoice.status END AS status
                  FROM subscription_invoices invoice JOIN subscription_quotes quoted ON quoted.id = invoice.quote_id
                  WHERE invoice.clinic_id = p_clinic ORDER BY invoice.created_at DESC, invoice.id DESC LIMIT 100) rows;
        WHEN 'simulate' THEN
            PERFORM workplace_assert_fresh_mfa(who.mfa_at);
            SELECT * INTO i FROM subscription_invoices WHERE clinic_id = p_clinic AND id = (p_input->>'invoice_id')::uuid;
            IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
            answer := jsonb_build_object('provider_reference', i.provider_reference,
                'amount_minor', i.amount_minor, 'currency', i.currency);
        WHEN 'preview' THEN
            SELECT * INTO target FROM subscription_plans() WHERE code = p_input->>'plan_code';
            IF NOT FOUND THEN RAISE EXCEPTION 'validation_error'; END IF;
            SELECT amount_minor INTO current_price FROM subscription_plans()
                WHERE code = coalesce(s.plan_code, 'free') AND revision = coalesce(s.plan_revision, 1);
            starts := p_now;
            ends := p_now + interval '30 days';
            price := target.amount_minor;
            IF coalesce((p_input->>'trial')::boolean, false) THEN
                IF opts OR target.code = 'free' OR s.id IS NOT NULL
                    OR EXISTS (SELECT FROM subscriptions WHERE clinic_id = p_clinic AND trial) THEN
                    RAISE EXCEPTION 'conflict';
                END IF;
                kind := 'trial';
                price := 0;
                ends := p_now + interval '14 days';
            ELSIF s.period_end > p_now AND target.amount_minor <= current_price AND NOT s.trial THEN
                IF target.code = s.plan_code THEN RAISE EXCEPTION 'conflict'; END IF;
                kind := 'downgrade';
                starts := s.period_end;
                ends := starts + interval '30 days';
                price := 0;
            ELSIF s.period_end > p_now AND NOT s.trial THEN
                kind := 'upgrade';
                ends := s.period_end;
                price := greatest(1, ceil((target.amount_minor - current_price)
                    * extract(epoch FROM ends - p_now) / extract(epoch FROM ends - s.period_start)));
            ELSIF s.id IS NOT NULL AND (target.code = s.plan_code OR target.code = s.next_plan_code) THEN
                kind := 'renewal';
            ELSE
                kind := 'upgrade';
            END IF;
            INSERT INTO subscription_quotes(clinic_id, actor_id, plan_code, plan_revision, expected_version,
                kind, amount_minor, effective_at, period_end, expires_at, renewal_opt_in)
            VALUES (p_clinic, who.actor_id, target.code, target.revision, coalesce(s.version, 1),
                kind, price, starts, ends, least(ends, p_now + interval '15 minutes'), opts)
            RETURNING * INTO q;
            answer := jsonb_build_object('id', q.id, 'kind', kind, 'plan_code', target.code,
                'plan_revision', target.revision, 'version', q.expected_version, 'effective_at', starts,
                'period_end', ends, 'expires_at', q.expires_at, 'currency', 'EGP', 'amount_minor', price,
                'next_charge_minor', CASE WHEN opts THEN target.amount_minor ELSE NULL END,
                'next_charge_at', CASE WHEN opts THEN CASE WHEN kind = 'downgrade' THEN starts ELSE ends END ELSE NULL END,
                'tax_assumption', 'sandbox_only', 'renewal_opt_in', opts, 'limits', target.limits);
        WHEN 'change', 'checkout' THEN
            SELECT * INTO q FROM subscription_quotes
                WHERE id = (p_input->>'quote_id')::uuid AND clinic_id = p_clinic AND actor_id = who.actor_id;
            IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
            IF q.expires_at <= p_now THEN RAISE EXCEPTION 'expired'; END IF;
            IF q.accepted_at IS NOT NULL THEN RAISE EXCEPTION 'conflict'; END IF;
            IF q.expected_version <> coalesce(s.version, 1) THEN RAISE EXCEPTION 'stale_revision'; END IF;
            IF p_action = 'checkout' AND q.amount_minor > 0 THEN
                INSERT INTO subscription_invoices(quote_id, clinic_id, amount_minor)
                    VALUES (q.id, p_clinic, q.amount_minor) RETURNING * INTO i;
                answer := jsonb_build_object('invoice_id', i.id, 'status', i.status, 'currency', i.currency,
                    'amount_minor', i.amount_minor);
            ELSIF p_action = 'change' AND q.amount_minor = 0 THEN
                IF q.kind = 'downgrade' THEN
                    UPDATE subscriptions SET next_plan_code = q.plan_code, renewal_opt_in = q.renewal_opt_in,
                        renewal_actor_id = CASE WHEN q.renewal_opt_in THEN who.actor_id END,
                        cancel_at_end = false, version = version + 1 WHERE id = s.id;
                ELSE
                    UPDATE subscriptions SET closed_at = p_now WHERE id = s.id;
                    INSERT INTO subscriptions(clinic_id, plan_code, plan_revision, period_start, period_end,
                        trial, renewal_opt_in, renewal_actor_id, version)
                    VALUES (p_clinic, q.plan_code, q.plan_revision, q.effective_at, q.period_end,
                        q.kind = 'trial', q.renewal_opt_in, CASE WHEN q.renewal_opt_in THEN who.actor_id END,
                        coalesce(s.version, 1) + 1);
                END IF;
                answer := jsonb_build_object('version', coalesce(s.version, 1) + 1,
                    'status', CASE WHEN q.kind = 'downgrade' THEN 'scheduled' WHEN q.kind = 'trial' THEN 'trial'
                                   ELSE 'active' END, 'effective_at', q.effective_at);
            ELSE
                RAISE EXCEPTION 'conflict';
            END IF;
            UPDATE subscription_quotes SET accepted_at = p_now WHERE id = q.id;
        WHEN 'cancel' THEN
            IF s.id IS NULL THEN RAISE EXCEPTION 'not_found'; END IF;
            UPDATE subscriptions SET cancel_at_end = true, renewal_opt_in = false, renewal_actor_id = NULL,
                next_plan_code = NULL, version = version + 1 WHERE id = s.id;
            answer := jsonb_build_object('version', s.version + 1, 'status', 'scheduled', 'effective_at', s.period_end);
        ELSE
            RAISE EXCEPTION 'validation_error';
    END CASE;

    IF is_mutation THEN
        INSERT INTO subscription_command_receipts VALUES (p_clinic, who.actor_id, p_input->>'key_digest',
            p_input->>'request_digest', answer);
    END IF;
    INSERT INTO subscription_audit(actor_id, clinic_id, action, result, request_id)
        VALUES (who.actor_id, p_clinic, p_action, 'allow', p_request);
    RETURN answer;
END
$$;
CREATE FUNCTION subscription_post_event(p_input jsonb, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    i subscription_invoices%ROWTYPE;
    q subscription_quotes%ROWTYPE;
    s subscriptions%ROWTYPE;
    prior subscription_events%ROWTYPE;
    outcome text := p_input->>'outcome';
    p_now timestamptz;
    next_status text;
BEGIN
    IF coalesce(p_input->>'environment', '') <> 'sandbox'
        OR coalesce(p_input->>'event_key', '') !~ '^[A-Za-z0-9_-]{1,128}$'
        OR coalesce(p_input->>'digest', '') !~ '^[0-9a-f]{64}$'
        OR coalesce(outcome, '') NOT IN ('failed', 'captured') THEN
        RAISE EXCEPTION 'invalid_event';
    END IF;
    SELECT * INTO i FROM subscription_invoices WHERE provider_reference = (p_input->>'reference')::uuid;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;

    PERFORM FROM clinics WHERE id = i.clinic_id FOR UPDATE;
    p_now := clock_timestamp();
    SELECT * INTO STRICT i FROM subscription_invoices WHERE id = i.id;
    IF p_input->>'currency' IS DISTINCT FROM i.currency
        OR (p_input->>'amount_minor')::bigint IS DISTINCT FROM i.amount_minor THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    INSERT INTO subscription_events(event_key, digest, invoice_id)
        VALUES (p_input->>'event_key', p_input->>'digest', i.id) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        SELECT * INTO STRICT prior FROM subscription_events WHERE event_key = p_input->>'event_key';
        IF prior.digest <> p_input->>'digest' OR prior.invoice_id <> i.id THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object('invoice_id', i.id, 'status', i.status, 'replayed', true);
    END IF;

    SELECT * INTO STRICT q FROM subscription_quotes WHERE id = i.quote_id;
    SELECT * INTO s FROM subscriptions WHERE clinic_id = i.clinic_id AND closed_at IS NULL;
    next_status := i.status;
    IF i.status IN ('open', 'failed', 'expired') THEN
        IF outcome = 'failed' AND i.status <> 'expired' THEN
            next_status := 'failed';
            IF q.kind = 'renewal' AND s.version = q.expected_version AND s.renewal_opt_in AND NOT s.cancel_at_end THEN
                UPDATE subscriptions SET grace_until = coalesce(grace_until, period_end + interval '7 days')
                    WHERE id = s.id;
            END IF;
        ELSIF outcome = 'captured' AND (q.expected_version <> coalesce(s.version, 1) OR q.expires_at <= p_now
            OR NOT workplace_is_owner(q.actor_id, i.clinic_id) OR EXISTS (
            SELECT FROM subscription_invoices candidate WHERE candidate.clinic_id = i.clinic_id
                AND candidate.id <> i.id AND candidate.created_at >= i.created_at
                AND candidate.status IN ('open', 'paid', 'review')
        )) THEN
            next_status := 'review';
        ELSIF outcome = 'captured' THEN
            UPDATE subscriptions SET closed_at = p_now WHERE id = s.id;
            INSERT INTO subscriptions(clinic_id, plan_code, plan_revision, period_start, period_end,
                renewal_opt_in, renewal_actor_id, version)
            VALUES (i.clinic_id, q.plan_code, q.plan_revision, p_now, q.period_end,
                q.renewal_opt_in, CASE WHEN q.renewal_opt_in THEN q.actor_id END, q.expected_version + 1);
            next_status := 'paid';
        END IF;
    END IF;

    UPDATE subscription_invoices SET status = next_status WHERE id = i.id;
    INSERT INTO subscription_audit(clinic_id, action, result, request_id)
        VALUES (i.clinic_id, 'callback', 'allow', p_request);
    RETURN jsonb_build_object('invoice_id', i.id, 'status', next_status, 'replayed', false);
END
$$;

-- Check capacity at the authoritative growth write. Reusing an existing assignment
-- and withdrawing or expiring an invitation do not consume another unit.
CREATE FUNCTION subscription_enforce_growth() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    s subscriptions%ROWTYPE;
    p_now timestamptz;
    metric text;
    metrics jsonb;
BEGIN
    IF current_setting('caredesk.subscription_metering', true) IS DISTINCT FROM 'on' THEN
        RETURN NEW;
    END IF;

    PERFORM FROM clinics WHERE id = NEW.clinic_id FOR UPDATE;
    p_now := clock_timestamp();
    CASE TG_TABLE_NAME
        WHEN 'branches' THEN
            IF NEW.status <> 'active' OR (TG_OP = 'UPDATE' AND OLD.status = 'active') THEN RETURN NEW; END IF;
            metric := 'branches';
        WHEN 'doctor_branches' THEN
            IF NEW.status <> 'active' OR EXISTS (
                SELECT FROM doctor_branches d JOIN branches b ON (b.clinic_id, b.id) = (d.clinic_id, d.branch_id)
                WHERE (d.clinic_id, d.doctor_id) = (NEW.clinic_id, NEW.doctor_id)
                  AND d.status = 'active' AND b.status = 'active'
            ) THEN RETURN NEW; END IF;
            metric := 'doctors';
        WHEN 'invitations' THEN
            IF NEW.expires_at <= p_now OR num_nonnulls(NEW.accepted_at, NEW.rejected_at, NEW.revoked_at, NEW.expired_at) > 0
                OR EXISTS (SELECT FROM subscription_staff_seats(NEW.clinic_id, p_now)
                           WHERE user_id = NEW.recipient_id) THEN RETURN NEW; END IF;
            metric := 'staff_seats';
        WHEN 'conversations' THEN
            metric := 'ai_conversations';
        ELSE
            RAISE EXCEPTION 'invalid subscription growth source';
    END CASE;
    SELECT * INTO s FROM subscriptions WHERE clinic_id = NEW.clinic_id AND closed_at IS NULL;
    metrics := subscription_usage_view(NEW.clinic_id, s, p_now)->'metrics';
    IF coalesce((metrics->metric->>'remaining')::integer, 0) <= 0 THEN RAISE EXCEPTION 'subscription_limit'; END IF;

    IF metric = 'ai_conversations' THEN
        INSERT INTO subscription_usage(clinic_id, metric, event_id, quota_period_end, state)
            VALUES (NEW.clinic_id, metric, gen_random_uuid(), s.period_end, 'consumed');
    END IF;
    RETURN NEW;
END
$$;
REVOKE ALL ON FUNCTION subscription_enforce_growth() FROM PUBLIC;

CREATE TRIGGER subscription_branch_growth BEFORE INSERT OR UPDATE OF status ON branches
    FOR EACH ROW EXECUTE FUNCTION subscription_enforce_growth();
CREATE TRIGGER subscription_doctor_growth BEFORE INSERT OR UPDATE OF status ON doctor_branches
    FOR EACH ROW EXECUTE FUNCTION subscription_enforce_growth();
CREATE TRIGGER subscription_invitation_growth BEFORE INSERT OR UPDATE OF expires_at ON invitations
    FOR EACH ROW EXECUTE FUNCTION subscription_enforce_growth();
CREATE TRIGGER subscription_conversation_growth BEFORE INSERT ON conversations
    FOR EACH ROW EXECUTE FUNCTION subscription_enforce_growth();

CREATE FUNCTION subscription_due_renewals(p_limit integer, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    candidate record;
    s subscriptions%ROWTYPE;
    i subscription_invoices%ROWTYPE;
    q subscription_quotes%ROWTYPE;
    tier record;
    p_now timestamptz := clock_timestamp();
    queue jsonb := '[]'::jsonb;
BEGIN
    IF p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'validation_error'; END IF;
    FOR candidate IN
        SELECT c.id FROM clinics c JOIN subscriptions term ON term.clinic_id = c.id
        WHERE c.status = 'active' AND term.closed_at IS NULL AND term.renewal_opt_in AND NOT term.cancel_at_end
            AND term.period_end <= p_now AND p_now < term.period_end + interval '7 days'
            AND workplace_is_owner(term.renewal_actor_id, c.id)
            AND NOT EXISTS (
                SELECT FROM subscription_invoices invoice JOIN subscription_quotes quoted ON quoted.id = invoice.quote_id
                WHERE invoice.clinic_id = c.id AND quoted.expected_version = term.version
                    AND (invoice.status = 'open' OR quoted.kind = 'renewal')
                    AND (invoice.automatic_renewal_for IS DISTINCT FROM term.id OR invoice.status <> 'open')
            )
        ORDER BY term.period_end, c.id LIMIT p_limit FOR UPDATE OF c SKIP LOCKED
    LOOP
        SELECT * INTO s FROM subscriptions WHERE clinic_id = candidate.id AND closed_at IS NULL;
        IF NOT FOUND OR NOT s.renewal_opt_in OR s.cancel_at_end OR s.period_end > p_now
            OR p_now >= s.period_end + interval '7 days' OR NOT workplace_is_owner(s.renewal_actor_id, s.clinic_id) THEN
            CONTINUE;
        END IF;
        SELECT * INTO i FROM subscription_invoices WHERE automatic_renewal_for = s.id;
        IF NOT FOUND THEN
            IF EXISTS (
                SELECT FROM subscription_invoices invoice JOIN subscription_quotes quoted ON quoted.id = invoice.quote_id
                WHERE invoice.clinic_id = s.clinic_id AND quoted.expected_version = s.version
                    AND (invoice.status = 'open' OR quoted.kind = 'renewal')
            ) THEN CONTINUE; END IF;
            SELECT * INTO STRICT tier FROM subscription_plans()
                WHERE code = coalesce(s.next_plan_code, s.plan_code) AND revision = s.plan_revision;
            IF tier.amount_minor = 0 THEN
                UPDATE subscriptions SET closed_at = p_now WHERE id = s.id;
                INSERT INTO subscriptions(clinic_id, plan_code, plan_revision, period_start, period_end, version)
                    VALUES (s.clinic_id, tier.code, tier.revision, s.period_end, s.period_end + interval '30 days', s.version + 1);
            ELSE
                INSERT INTO subscription_quotes(clinic_id, actor_id, plan_code, plan_revision, expected_version,
                    kind, amount_minor, effective_at, period_end, expires_at, renewal_opt_in, accepted_at)
                VALUES (s.clinic_id, s.renewal_actor_id, tier.code, tier.revision, s.version, 'renewal', tier.amount_minor,
                    s.period_end, s.period_end + interval '30 days', s.period_end + interval '7 days', true, p_now)
                RETURNING * INTO q;
                INSERT INTO subscription_invoices(quote_id, automatic_renewal_for, clinic_id, amount_minor)
                    VALUES (q.id, s.id, s.clinic_id, q.amount_minor) RETURNING * INTO i;
            END IF;
            INSERT INTO subscription_audit(clinic_id, action, result, request_id)
                VALUES (s.clinic_id, 'renewal', 'allow', p_request);
        END IF;
        IF i.status = 'open' THEN
            queue := queue || jsonb_build_array(jsonb_build_object('provider_reference', i.provider_reference,
                'amount_minor', i.amount_minor, 'currency', i.currency));
        END IF;
    END LOOP;
    RETURN queue;
END
$$;
