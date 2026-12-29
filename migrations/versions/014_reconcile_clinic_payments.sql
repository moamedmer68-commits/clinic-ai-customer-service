CREATE TABLE checkout_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    appointment_id uuid NOT NULL UNIQUE,
    invoice_id uuid NOT NULL,
    actor_id uuid NOT NULL REFERENCES users(id),
    provider text NOT NULL DEFAULT 'sandbox' CHECK (provider = 'sandbox'),
    reference uuid NOT NULL DEFAULT gen_random_uuid(),
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    total_minor bigint NOT NULL CHECK (total_minor >= amount_minor),
    currency char(3) NOT NULL CHECK (currency = 'EGP'),
    booking_terms jsonb NOT NULL CHECK (jsonb_typeof(booking_terms) = 'object'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    key_digest text NOT NULL,
    request_digest text NOT NULL,
    state text NOT NULL DEFAULT 'open' CHECK (state IN ('open','failed','captured','review','confirmed')),
    capture_at timestamptz,
    review_reason text CHECK (review_reason IN ('hold_expired','booking_changed','invoice_changed','amount_mismatch')),
    payment_id uuid UNIQUE REFERENCES payments(id),
    CHECK (payment_id IS NULL OR state = 'confirmed'),
    CHECK (state NOT IN ('captured','review','confirmed') OR capture_at IS NOT NULL),
    FOREIGN KEY (clinic_id, branch_id, invoice_id) REFERENCES invoices(clinic_id, branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments(clinic_id, branch_id, id),
    UNIQUE (provider, reference),
    UNIQUE (clinic_id, branch_id, id),
    UNIQUE (clinic_id, actor_id, key_digest)
);
CREATE INDEX ix_billing_checkout_branch_capture ON checkout_sessions(branch_id, capture_at);
CREATE INDEX ix_billing_checkout_actor ON checkout_sessions(actor_id, created_at DESC, id DESC);
ALTER TABLE payments ADD CONSTRAINT fk_payments_sandbox_checkout
    FOREIGN KEY (clinic_id, branch_id, checkout_id)
    REFERENCES checkout_sessions(clinic_id, branch_id, id);

CREATE FUNCTION billing_require_original_refund_method() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF NEW.refund_of_payment_id IS NOT NULL AND EXISTS (
        SELECT FROM payments original WHERE original.id = NEW.refund_of_payment_id
        AND original.provider = 'sandbox'
        AND (NEW.method <> original.method OR NEW.provider <> original.provider
            OR NEW.checkout_id IS DISTINCT FROM original.checkout_id)
    ) THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER billing_require_original_refund_method BEFORE INSERT ON payments
FOR EACH ROW EXECUTE FUNCTION billing_require_original_refund_method();

CREATE TABLE billing_inbox_events (
    source text NOT NULL CHECK (source = 'sandbox'),
    event_key text NOT NULL CHECK (length(event_key) BETWEEN 1 AND 128),
    checkout_id uuid NOT NULL REFERENCES checkout_sessions(id),
    digest text NOT NULL CHECK (length(digest) = 64),
    outcome text NOT NULL CHECK (outcome IN ('captured','failed')),
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    currency char(3) NOT NULL CHECK (currency = 'EGP'),
    accepted boolean NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    processed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    schema_revision integer NOT NULL DEFAULT 1 CHECK (schema_revision = 1),
    PRIMARY KEY (source, event_key)
);
CREATE INDEX ix_billing_inbox_checkout ON billing_inbox_events(checkout_id, outcome);

CREATE TABLE billing_refunds (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    checkout_id uuid NOT NULL,
    provider text NOT NULL DEFAULT 'sandbox' CHECK (provider = 'sandbox'),
    reference uuid NOT NULL DEFAULT gen_random_uuid(),
    requested_by uuid NOT NULL REFERENCES users(id),
    approved_by uuid REFERENCES users(id),
    approved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    settled_at timestamptz,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    currency char(3) NOT NULL CHECK (currency = 'EGP'),
    reason_code text NOT NULL CHECK (reason_code IN ('duplicate_charge','expired_hold','cancellation','approved_adjustment')),
    state text NOT NULL DEFAULT 'requested' CHECK (state IN ('requested','processing','settled')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    adjustment_no text UNIQUE,
    key_digest text NOT NULL,
    request_digest text NOT NULL,
    FOREIGN KEY (clinic_id, branch_id, checkout_id) REFERENCES checkout_sessions(clinic_id, branch_id, id),
    CHECK (approved_by IS NULL OR requested_by <> approved_by),
    CHECK ((state <> 'requested') = (approved_by IS NOT NULL AND approved_at IS NOT NULL)),
    CHECK ((state = 'settled') = (settled_at IS NOT NULL AND adjustment_no IS NOT NULL)),
    UNIQUE (provider, reference),
    UNIQUE (clinic_id, requested_by, key_digest)
);
CREATE INDEX ix_billing_refunds_checkout ON billing_refunds(checkout_id, state);

CREATE TABLE billing_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor_id uuid REFERENCES users(id),
    clinic_id uuid,
    branch_id uuid,
    request_id text NOT NULL,
    action text NOT NULL CHECK (action IN ('quote_read','checkout','payment_read','callback','confirm',
        'refund_request','refund_approve','refund_settle','settlement_read','exception_read')),
    resource_id uuid,
    result text NOT NULL CHECK (result IN ('allow','deny')),
    reason_code text,
    CHECK (result <> 'deny' OR resource_id IS NULL),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches(clinic_id, id)
);
CREATE INDEX ix_billing_audit_request ON billing_audit(request_id);

CREATE FUNCTION billing_audit_append(p_actor uuid, p_clinic uuid, p_branch uuid, p_action text,
    p_request text, p_resource uuid, p_result text, p_reason text)
RETURNS void LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO billing_audit(actor_id, clinic_id, branch_id, action, request_id, resource_id, result, reason_code)
    VALUES (p_actor, p_clinic, p_branch, p_action, p_request, p_resource, p_result, p_reason)
$$;

CREATE FUNCTION billing_record_denial(p_action text, p_reason text, p_request text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_actor uuid;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    PERFORM billing_audit_append(v_actor, NULL, NULL, p_action, p_request, NULL, 'deny', p_reason);
END
$$;

CREATE FUNCTION billing_projection(c checkout_sessions) RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object(
        'id', c.id, 'hold_id', c.appointment_id, 'created_at', c.created_at,
        'provider_reference', c.reference, 'amount_minor', c.amount_minor,
        'remaining_minor', c.total_minor - c.amount_minor, 'currency', trim(c.currency),
        'state', CASE
            WHEN c.state IN ('open','captured') AND c.expires_at <= clock_timestamp()
                AND c.state <> 'captured' THEN 'expired'
            WHEN c.state IN ('open','captured') THEN 'pending'
            ELSE c.state END,
        'capture_verified', c.capture_at IS NOT NULL,
        'expires_at', c.expires_at,
        'receipt_no', (SELECT p.receipt_no FROM payments p WHERE p.id = c.payment_id),
        'visit_reference', (SELECT a.public_reference FROM appointments a
                            WHERE a.id = c.appointment_id AND c.state = 'confirmed'),
        'refunded_minor', (SELECT coalesce(sum(amount_minor), 0) FROM billing_refunds r
                           WHERE r.checkout_id = c.id AND r.state = 'settled'),
        'pending_refund_minor', (SELECT coalesce(sum(amount_minor), 0) FROM billing_refunds r
                                 WHERE r.checkout_id = c.id AND r.state <> 'settled'),
        'refundable_minor', CASE
            WHEN c.state IN ('confirmed','review') AND c.review_reason IS DISTINCT FROM 'amount_mismatch'
                AND c.capture_at IS NOT NULL
            THEN greatest(0, c.amount_minor - coalesce((SELECT sum(amount_minor) FROM billing_refunds r
                WHERE r.checkout_id = c.id), 0))
            ELSE 0 END
    )
$$;

CREATE FUNCTION billing_payment_quote(p_hold uuid, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    a appointments%ROWTYPE;
    c checkout_sessions%ROWTYPE;
    v_deposit bigint;
BEGIN
    SELECT * INTO v_actor FROM booking_resolve_session();
    IF v_actor.audience <> 'patient' THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO a FROM appointments WHERE id = p_hold AND patient_id = v_actor.own_patient_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO c FROM checkout_sessions WHERE appointment_id = p_hold AND actor_id = v_actor.actor_id;
    IF c.id IS NULL AND (a.status <> 'held' OR a.hold_expires_at <= clock_timestamp()) THEN
        RAISE EXCEPTION 'expired';
    END IF;
    IF a.currency <> 'EGP' OR a.amount_minor IS NULL OR a.amount_minor <= 0 THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    v_deposit := a.amount_minor / 2 + a.amount_minor % 2;
    PERFORM billing_audit_append(v_actor.actor_id, a.clinic_id, a.branch_id, 'quote_read',
        p_request, a.id, 'allow', NULL);
    RETURN jsonb_build_object('hold_id', a.id, 'clinic_id', a.clinic_id, 'branch_id', a.branch_id,
        'version', a.version, 'amount_minor', v_deposit, 'remaining_minor', a.amount_minor - v_deposit,
        'currency', trim(a.currency), 'expires_at', a.hold_expires_at, 'policy_version', a.policy_version,
        'checkout', CASE WHEN c.id IS NOT NULL THEN billing_projection(c) END);
END
$$;

CREATE FUNCTION billing_checkout(p_clinic uuid, p_branch uuid, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    a appointments%ROWTYPE;
    c checkout_sessions%ROWTYPE;
    i invoices%ROWTYPE;
    terms jsonb;
    v_deposit bigint;
    v_hold uuid := (p_input->>'hold_id')::uuid;
    v_requested_invoice uuid := (p_input->>'invoice_id')::uuid;
BEGIN
    SELECT * INTO v_actor FROM booking_resolve_session();
    IF v_actor.audience <> 'patient' THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO a FROM appointments WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, v_hold)
      AND patient_id = v_actor.own_patient_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    -- Same lock order as the booking authority.
    PERFORM pg_advisory_xact_lock(hashtextextended(a.doctor_id::text, 805));
    PERFORM FROM appointment_slots WHERE id = a.slot_id FOR UPDATE;
    SELECT * INTO STRICT a FROM appointments WHERE id = v_hold FOR UPDATE;
    PERFORM pg_advisory_xact_lock(hashtextextended(v_actor.actor_id::text || p_clinic::text ||
        (p_input->>'key_digest'), 816));
    SELECT * INTO c FROM checkout_sessions WHERE clinic_id = p_clinic AND actor_id = v_actor.actor_id
        AND key_digest = p_input->>'key_digest';
    IF FOUND AND c.request_digest <> p_input->>'request_digest' THEN
        RAISE EXCEPTION 'idempotency_mismatch';
    END IF;
    IF c.id IS NULL THEN SELECT * INTO c FROM checkout_sessions WHERE appointment_id = v_hold; END IF;
    IF c.id IS NOT NULL THEN
        IF c.actor_id <> v_actor.actor_id THEN RAISE EXCEPTION 'not_found'; END IF;
        IF c.amount_minor <> (p_input->>'expected_amount_minor')::bigint OR
           (v_requested_invoice IS NOT NULL AND c.invoice_id <> v_requested_invoice) THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        PERFORM billing_audit_append(v_actor.actor_id, p_clinic, p_branch, 'checkout', p_request, c.id, 'allow', NULL);
        RETURN billing_projection(c) || '{"replayed": true}'::jsonb;
    END IF;
    IF a.status <> 'held' OR a.hold_expires_at <= clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
    IF a.version <> (p_input->>'revision')::int THEN RAISE EXCEPTION 'stale_revision'; END IF;
    IF a.currency <> 'EGP' OR a.amount_minor IS NULL OR a.amount_minor <= 0 THEN RAISE EXCEPTION 'conflict'; END IF;
    v_deposit := a.amount_minor / 2 + a.amount_minor % 2;
    IF v_deposit <> (p_input->>'expected_amount_minor')::bigint OR p_input->>'agreed_to_terms' <> 'true' THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    terms := booking_slot_terms(p_clinic, p_branch, a.slot_id);
    IF terms IS NULL OR (terms->>'amount_minor')::bigint <> a.amount_minor
        OR (terms->>'price_version')::int <> a.price_version
        OR (terms->>'pricing_id')::uuid <> a.pricing_id
        OR (terms->>'policy_version')::int <> a.policy_version THEN RAISE EXCEPTION 'conflict'; END IF;
    IF EXISTS (SELECT FROM checkout_sessions prior JOIN billing_inbox_events e ON e.checkout_id = prior.id
        WHERE prior.branch_id = p_branch AND e.outcome = 'captured' AND NOT e.accepted) THEN
        RAISE EXCEPTION 'unavailable';
    END IF;
    SELECT * INTO i FROM invoices WHERE (clinic_id, branch_id, appointment_id) = (p_clinic, p_branch, v_hold)
      AND status <> 'void' FOR UPDATE;
    IF v_requested_invoice IS NOT NULL AND i.id IS DISTINCT FROM v_requested_invoice THEN RAISE EXCEPTION 'not_found'; END IF;
    IF i.id IS NULL THEN
        INSERT INTO invoices(clinic_id, branch_id, appointment_id, number, amount_minor, currency, due_at)
        VALUES (p_clinic, p_branch, a.id, shift_next_code('INV'), a.amount_minor, a.currency, a.starts_at)
        RETURNING * INTO i;
    ELSIF i.amount_minor <> a.amount_minor OR i.currency <> a.currency OR i.status <> 'issued' THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    INSERT INTO checkout_sessions(clinic_id, branch_id, appointment_id, invoice_id, actor_id, amount_minor,
        total_minor, currency, booking_terms, expires_at, key_digest, request_digest)
    VALUES (p_clinic, p_branch, a.id, i.id, v_actor.actor_id, v_deposit, a.amount_minor, a.currency,
        jsonb_build_object('doctor_id', a.doctor_id, 'service_id', a.service_id, 'expected_starts_at', a.starts_at,
            'expected_slot_version', terms->'slot_version', 'expected_pricing_id', a.pricing_id,
            'expected_price_version', a.price_version, 'expected_amount_minor', a.amount_minor,
            'expected_currency', trim(a.currency), 'expected_policy_version', a.policy_version,
            'agreed_to_terms', true, 'revision', a.version),
         a.hold_expires_at, p_input->>'key_digest', p_input->>'request_digest') RETURNING * INTO c;
    PERFORM billing_audit_append(v_actor.actor_id, p_clinic, p_branch, 'checkout', p_request, c.id, 'allow', NULL);
    RETURN billing_projection(c) || '{"replayed": false}'::jsonb;
END
$$;

CREATE FUNCTION billing_my_payments(p_id uuid, p_limit int, p_before timestamptz, p_cursor uuid, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    c checkout_sessions%ROWTYPE;
    v_items jsonb;
BEGIN
    SELECT * INTO v_actor FROM booking_resolve_session();
    IF v_actor.audience <> 'patient' THEN RAISE EXCEPTION 'not_found'; END IF;
    IF p_id IS NOT NULL THEN
        SELECT * INTO c FROM checkout_sessions WHERE id = p_id AND actor_id = v_actor.actor_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        PERFORM billing_audit_append(v_actor.actor_id, c.clinic_id, c.branch_id, 'payment_read',
            p_request, c.id, 'allow', NULL);
        RETURN billing_projection(c);
    END IF;
    IF p_cursor IS NOT NULL AND NOT EXISTS (SELECT FROM checkout_sessions WHERE id = p_cursor
        AND created_at = p_before AND actor_id = v_actor.actor_id) THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT coalesce(jsonb_agg(billing_projection(page) ORDER BY page.created_at DESC, page.id DESC), '[]'::jsonb)
    INTO v_items FROM (
        SELECT * FROM checkout_sessions WHERE actor_id = v_actor.actor_id
          AND (p_before IS NULL OR (created_at, id) < (p_before, p_cursor))
        ORDER BY created_at DESC, id DESC LIMIT least(p_limit, 101)
    ) page;
    PERFORM billing_audit_append(v_actor.actor_id, NULL, NULL, 'payment_read', p_request, NULL, 'allow', NULL);
    RETURN jsonb_build_object('items', v_items);
END
$$;

CREATE FUNCTION billing_post_event(p_event jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    c checkout_sessions%ROWTYPE;
    e billing_inbox_events%ROWTYPE;
    a appointments%ROWTYPE;
    v_mismatch boolean;
    v_outcome text := p_event->>'outcome';
    v_amount bigint := (p_event->>'amount_minor')::bigint;
BEGIN
    SELECT * INTO c FROM checkout_sessions WHERE provider = 'sandbox'
        AND reference = (p_event->>'reference')::uuid FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    -- Serialize event IDs independently of checkout. A mismatched reuse never changes either charge.
    PERFORM pg_advisory_xact_lock(hashtextextended(p_event->>'event_key', 817));
    SELECT * INTO e FROM billing_inbox_events WHERE source = 'sandbox' AND event_key = p_event->>'event_key';
    IF FOUND THEN
        IF e.digest <> p_event->>'digest' THEN RAISE EXCEPTION 'idempotency_mismatch'; END IF;
        PERFORM billing_audit_append(NULL, c.clinic_id, c.branch_id, 'callback', p_request, c.id, 'allow', NULL);
        RETURN jsonb_build_object('accepted', e.accepted);
    END IF;
    v_mismatch := v_amount <> c.amount_minor OR p_event->>'currency' <> trim(c.currency);
    INSERT INTO billing_inbox_events(source, event_key, checkout_id, digest, outcome, amount_minor, currency, accepted)
        VALUES ('sandbox', p_event->>'event_key', c.id, p_event->>'digest', v_outcome, v_amount,
                p_event->>'currency', NOT v_mismatch);
    IF v_mismatch AND v_outcome = 'captured' AND c.state <> 'confirmed' THEN
        UPDATE checkout_sessions SET state = 'review', review_reason = 'amount_mismatch',
            capture_at = coalesce(capture_at, clock_timestamp()) WHERE id = c.id;
    ELSIF NOT v_mismatch AND v_outcome = 'captured' AND c.state IN ('open','failed') THEN
        SELECT * INTO STRICT a FROM appointments WHERE id = c.appointment_id;
        IF a.status <> 'held' OR a.hold_expires_at <= clock_timestamp() OR c.expires_at <= clock_timestamp() THEN
            UPDATE checkout_sessions SET state = 'review', review_reason = 'hold_expired',
                capture_at = clock_timestamp() WHERE id = c.id;
        ELSE
            UPDATE checkout_sessions SET state = 'captured', capture_at = clock_timestamp() WHERE id = c.id;
        END IF;
    ELSIF NOT v_mismatch AND v_outcome = 'failed' AND c.state = 'open' THEN
        UPDATE checkout_sessions SET state = 'failed' WHERE id = c.id;
        INSERT INTO payments(clinic_id, branch_id, invoice_id, checkout_id, method,
            provider, reference, amount_minor, currency, status)
        VALUES(c.clinic_id, c.branch_id, c.invoice_id, c.id, 'card', 'sandbox',
            'failed-' || c.id::text, c.amount_minor, c.currency, 'failed');
    END IF;
    PERFORM billing_audit_append(NULL, c.clinic_id, c.branch_id, 'callback', p_request, c.id, 'allow',
        CASE WHEN v_mismatch THEN 'amount_mismatch' END);
    RETURN jsonb_build_object('accepted', NOT v_mismatch);
END
$$;

CREATE FUNCTION billing_confirm(p_id uuid, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor record;
    c checkout_sessions%ROWTYPE;
    a appointments%ROWTYPE;
    i invoices%ROWTYPE;
    p payments%ROWTYPE;
    v_result jsonb;
    v_reason text;
    v_balance bigint;
BEGIN
    SELECT * INTO v_actor FROM booking_resolve_session();
    IF v_actor.audience <> 'patient' THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO c FROM checkout_sessions WHERE id = p_id AND actor_id = v_actor.actor_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO STRICT a FROM appointments WHERE id = c.appointment_id AND patient_id = v_actor.own_patient_id;
    PERFORM pg_advisory_xact_lock(hashtextextended(a.doctor_id::text, 805));
    PERFORM FROM appointment_slots WHERE id = a.slot_id FOR UPDATE;
    SELECT * INTO STRICT a FROM appointments WHERE id = c.appointment_id FOR UPDATE;
    SELECT * INTO STRICT c FROM checkout_sessions WHERE id = p_id FOR UPDATE;
    IF c.state = 'captured' THEN
        SELECT * INTO STRICT i FROM invoices WHERE id = c.invoice_id FOR UPDATE;
        SELECT i.amount_minor - coalesce(sum(CASE status WHEN 'captured' THEN amount_minor
                                            WHEN 'refunded' THEN -amount_minor ELSE 0 END), 0)
        INTO v_balance FROM payments WHERE invoice_id = i.id;
        IF i.status <> 'issued' OR v_balance < c.amount_minor THEN
            v_reason := 'invoice_changed';
        ELSIF a.status <> 'held' OR a.hold_expires_at <= clock_timestamp() OR c.expires_at <= clock_timestamp() THEN
            v_reason := 'hold_expired';
        ELSIF a.version <> (c.booking_terms->>'revision')::int THEN
            v_reason := 'booking_changed';
        ELSE
            v_result := booking_confirm_hold(c.clinic_id, c.branch_id, c.appointment_id,
                c.booking_terms || jsonb_build_object(
                    'key_digest', replace(c.id::text, '-', '') || replace(c.id::text, '-', ''),
                    'request_digest', c.request_digest), p_request);
            IF v_result->'receipt'->>'status' IS DISTINCT FROM 'confirmed' THEN v_reason := 'booking_changed'; END IF;
        END IF;
        IF v_reason IS NULL THEN
            INSERT INTO payments(clinic_id, branch_id, invoice_id, checkout_id, method, provider, reference,
                amount_minor, currency, status, captured_at, receipt_no)
            VALUES(c.clinic_id, c.branch_id, c.invoice_id, c.id, 'card', c.provider, c.reference::text,
                c.amount_minor, c.currency, 'captured', c.capture_at, shift_next_code('RCP'))
            RETURNING * INTO p;
            UPDATE checkout_sessions SET state = 'confirmed', payment_id = p.id WHERE id = c.id RETURNING * INTO c;
            IF v_balance = c.amount_minor THEN
                UPDATE invoices SET status = 'paid', version = version + 1, updated_at = clock_timestamp() WHERE id = i.id;
            END IF;
        ELSE
            UPDATE checkout_sessions SET state = 'review', review_reason = v_reason WHERE id = c.id RETURNING * INTO c;
        END IF;
    END IF;
    PERFORM billing_audit_append(v_actor.actor_id, c.clinic_id, c.branch_id, 'confirm', p_request, c.id, 'allow', v_reason);
    RETURN billing_projection(c);
END
$$;
CREATE FUNCTION billing_refund_projection(r billing_refunds) RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object('id', r.id, 'checkout_id', r.checkout_id, 'state', r.state,
        'version', r.version, 'amount_minor', r.amount_minor, 'currency', trim(r.currency),
        'original_receipt_no', (SELECT p.receipt_no FROM checkout_sessions c
            LEFT JOIN payments p ON c.payment_id = p.id WHERE c.id = r.checkout_id),
        'adjustment_no', r.adjustment_no)
$$;

CREATE FUNCTION billing_request_refund(p_clinic uuid, p_branch uuid, p_input jsonb, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    s record;
    c checkout_sessions%ROWTYPE;
    r billing_refunds%ROWTYPE;
    v_reserved bigint;
    v_amount bigint := (p_input->>'amount_minor')::bigint;
BEGIN
    SELECT * INTO s FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT s.can_finance_collect THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO c FROM checkout_sessions
        WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, (p_input->>'checkout_id')::uuid) FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(s.actor_id::text || p_clinic::text ||
        (p_input->>'key_digest'), 818));
    SELECT * INTO r FROM billing_refunds WHERE clinic_id = p_clinic AND requested_by = s.actor_id
        AND key_digest = p_input->>'key_digest';
    IF FOUND THEN
        IF r.request_digest <> p_input->>'request_digest' THEN RAISE EXCEPTION 'idempotency_mismatch'; END IF;
        PERFORM billing_audit_append(s.actor_id, p_clinic, p_branch, 'refund_request', p_request, r.id, 'allow', NULL);
        RETURN billing_refund_projection(r) || '{"replayed": true}'::jsonb;
    END IF;
    IF c.state NOT IN ('confirmed','review') OR c.review_reason = 'amount_mismatch'
        OR NOT EXISTS (SELECT FROM billing_inbox_events WHERE checkout_id = c.id
                       AND accepted AND outcome = 'captured') THEN RAISE EXCEPTION 'conflict'; END IF;
    SELECT coalesce(sum(amount_minor), 0) INTO v_reserved FROM billing_refunds WHERE checkout_id = c.id;
    IF v_amount > c.amount_minor - v_reserved THEN RAISE EXCEPTION 'over_refund'; END IF;
    INSERT INTO billing_refunds(clinic_id, branch_id, checkout_id, requested_by, amount_minor, currency,
        reason_code, key_digest, request_digest)
    VALUES (p_clinic, p_branch, c.id, s.actor_id, v_amount, c.currency, p_input->>'reason_code',
        p_input->>'key_digest', p_input->>'request_digest')
    RETURNING * INTO r;
    PERFORM billing_audit_append(s.actor_id, p_clinic, p_branch, 'refund_request', p_request, r.id, 'allow', r.reason_code);
    RETURN billing_refund_projection(r) || '{"replayed": false}'::jsonb;
END
$$;

CREATE FUNCTION billing_approve_refund(p_clinic uuid, p_branch uuid, p_refund uuid, p_version integer, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    s record;
    r billing_refunds%ROWTYPE;
BEGIN
    SELECT * INTO s FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT s.can_close THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO r FROM billing_refunds WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_refund) FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF r.requested_by = s.actor_id THEN RAISE EXCEPTION 'self_approval_forbidden'; END IF;
    PERFORM workplace_assert_fresh_mfa(s.mfa_at);
    IF r.state = 'requested' THEN
        IF r.version <> p_version THEN RAISE EXCEPTION 'stale_revision'; END IF;
        UPDATE billing_refunds SET state = 'processing', version = version + 1, approved_by = s.actor_id,
            approved_at = clock_timestamp() WHERE id = r.id RETURNING * INTO r;
    ELSIF r.approved_by <> s.actor_id THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM billing_audit_append(s.actor_id, p_clinic, p_branch, 'refund_approve', p_request, r.id, 'allow', r.reason_code);
    RETURN billing_refund_projection(r) || jsonb_build_object('sandbox_reference', r.reference);
END
$$;

CREATE FUNCTION billing_settle_refund(p_clinic uuid, p_branch uuid, p_refund uuid, p_reference text, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    s record;
    c checkout_sessions%ROWTYPE;
    r billing_refunds%ROWTYPE;
    orig payments%ROWTYPE;
    v_adjustment text;
BEGIN
    SELECT * INTO s FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT s.can_close THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO r FROM billing_refunds WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_refund);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT * INTO STRICT c FROM checkout_sessions WHERE id = r.checkout_id FOR UPDATE;
    SELECT * INTO STRICT r FROM billing_refunds WHERE id = p_refund FOR UPDATE;
    IF r.approved_by IS DISTINCT FROM s.actor_id OR r.reference::text <> p_reference THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM workplace_assert_fresh_mfa(s.mfa_at);
    IF r.state = 'processing' THEN
        v_adjustment := shift_next_code('RCP');
        IF c.payment_id IS NOT NULL THEN
            PERFORM FROM invoices WHERE id = c.invoice_id FOR UPDATE;
            SELECT * INTO STRICT orig FROM payments WHERE id = c.payment_id FOR UPDATE;
            INSERT INTO payments(clinic_id, branch_id, invoice_id, checkout_id, collected_by, method,
                provider, reference, amount_minor, currency, status, captured_at, receipt_no,
                refund_of_payment_id, refund_reason)
            VALUES(c.clinic_id, c.branch_id, c.invoice_id, c.id, s.actor_id, orig.method,
                c.provider, r.reference::text, r.amount_minor, r.currency, 'refunded',
                clock_timestamp(), v_adjustment, orig.id, r.reason_code);
            UPDATE invoices SET status = 'issued', version = version + 1, updated_at = clock_timestamp()
                WHERE id = c.invoice_id AND status = 'paid';
        END IF;
        UPDATE billing_refunds SET state = 'settled', settled_at = clock_timestamp(),
            version = version + 1, adjustment_no = v_adjustment WHERE id = r.id RETURNING * INTO r;
    END IF;
    PERFORM billing_audit_append(s.actor_id, p_clinic, p_branch, 'refund_settle', p_request, r.id, 'allow', r.reason_code);
    RETURN billing_refund_projection(r);
END
$$;

CREATE FUNCTION billing_settlement(p_clinic uuid, p_branch uuid, p_day date, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    s record;
    v_day date := coalesce(p_day, (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date);
    v_captured bigint;
    v_refunds bigint;
    v_cash bigint;
    v_expenses bigint;
    v_credited bigint;
    v_provider bigint;
    v_exceptions jsonb;
    v_payments jsonb;
    v_open_refunds jsonb;
BEGIN
    SELECT * INTO s FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT s.can_finance_collect THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT coalesce(sum(amount_minor), 0) INTO v_captured FROM checkout_sessions
        WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
        AND (capture_at AT TIME ZONE 'Africa/Cairo')::date = v_day
        AND review_reason IS DISTINCT FROM 'amount_mismatch';
    SELECT coalesce(sum(amount_minor), 0) INTO v_provider
    FROM (
        SELECT DISTINCT ON (c.id) e.amount_minor FROM checkout_sessions c JOIN billing_inbox_events e
        ON c.id = e.checkout_id AND e.outcome = 'captured'
        WHERE (c.clinic_id, c.branch_id) = (p_clinic, p_branch)
            AND (e.received_at AT TIME ZONE 'Africa/Cairo')::date = v_day
        ORDER BY c.id, e.received_at, e.event_key
    ) provider;
    SELECT coalesce(sum(p.amount_minor), 0) INTO v_credited FROM payments p
        WHERE (clinic_id, branch_id) = (p_clinic, p_branch) AND p.provider = 'sandbox'
            AND p.status = 'captured' AND (p.captured_at AT TIME ZONE 'Africa/Cairo')::date = v_day;
    SELECT coalesce(sum(amount_minor), 0) INTO v_refunds FROM billing_refunds
        WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
        AND state = 'settled' AND (settled_at AT TIME ZONE 'Africa/Cairo')::date = v_day;
    SELECT coalesce(sum(CASE WHEN status = 'captured' THEN amount_minor ELSE -amount_minor END), 0)
        INTO v_cash FROM payments WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
        AND method = 'cash' AND status IN ('captured', 'refunded') AND currency = 'EGP'
        AND (captured_at AT TIME ZONE 'Africa/Cairo')::date = v_day;
    SELECT coalesce(sum(amount_minor), 0) INTO v_expenses FROM cash_expenses
        WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
        AND local_day = v_day AND currency = 'EGP' AND status = 'posted';
    SELECT coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'state', c.state, 'reason', c.review_reason,
        'amount_minor', c.amount_minor, 'currency', trim(c.currency), 'at', c.capture_at,
        'refunded_minor', (SELECT coalesce(sum(amount_minor), 0) FROM billing_refunds r
                           WHERE r.checkout_id = c.id AND r.state = 'settled'),
        'pending_refund_minor', (SELECT coalesce(sum(amount_minor), 0) FROM billing_refunds r
                                 WHERE r.checkout_id = c.id AND r.state <> 'settled'),
        'refundable_minor', CASE
            WHEN c.review_reason IS DISTINCT FROM 'amount_mismatch' AND c.capture_at IS NOT NULL
            THEN greatest(0, c.amount_minor - coalesce((SELECT sum(amount_minor) FROM billing_refunds r
                WHERE r.checkout_id = c.id), 0))
            ELSE 0 END)
        ORDER BY c.capture_at DESC), '[]'::jsonb) INTO v_exceptions
    FROM (SELECT * FROM checkout_sessions WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
          AND (state = 'review' OR (state = 'captured' AND expires_at <= clock_timestamp()))
          AND NOT EXISTS (SELECT FROM billing_refunds r WHERE r.checkout_id = checkout_sessions.id
              AND r.state = 'settled' GROUP BY r.checkout_id HAVING sum(r.amount_minor) >= checkout_sessions.amount_minor)
          ORDER BY capture_at DESC LIMIT 100) c;
    SELECT coalesce(jsonb_agg(billing_projection(c) - 'provider_reference' - 'hold_id' -
        'visit_reference' ORDER BY c.created_at DESC), '[]'::jsonb) INTO v_payments
    FROM (SELECT * FROM checkout_sessions WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
          AND (created_at AT TIME ZONE 'Africa/Cairo')::date = v_day ORDER BY created_at DESC LIMIT 100) c;
    SELECT coalesce(jsonb_agg(billing_refund_projection(r) ORDER BY r.created_at DESC), '[]'::jsonb) INTO v_open_refunds
    FROM (SELECT * FROM billing_refunds WHERE (clinic_id, branch_id) = (p_clinic, p_branch)
          AND state <> 'settled' ORDER BY created_at DESC LIMIT 100) r;
    PERFORM billing_audit_append(s.actor_id, p_clinic, p_branch, 'settlement_read', p_request, NULL, 'allow', NULL);
    RETURN jsonb_build_object('local_day', v_day, 'currency', 'EGP', 'captured_minor', v_captured,
        'credited_minor', v_credited, 'provider_minor', v_provider, 'refunded_minor', v_refunds,
        'cash_minor', v_cash, 'cash_expenses_minor', v_expenses, 'unexplained_minor', v_provider - v_captured,
        'exceptions', v_exceptions, 'payments', v_payments, 'refunds', v_open_refunds, 'can_approve', s.can_close);
END
$$;

CREATE FUNCTION billing_admin_exceptions(p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE v_actor record;
BEGIN
    SELECT * INTO v_actor FROM support_gov_resolve_actor();
    IF NOT (v_actor.audience = 'platform' AND v_actor.is_platform_admin) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    PERFORM billing_audit_append(v_actor.actor_id, NULL, NULL, 'exception_read', p_request, NULL, 'allow', NULL);
    RETURN (SELECT jsonb_build_object('masked', true, 'exceptions', coalesce(
        jsonb_agg(jsonb_build_object('reason', reasons.reason, 'count', reasons.count)
        ORDER BY reasons.reason), '[]'::jsonb))
        FROM (
          SELECT coalesce(review_reason, 'return_overdue') AS reason, count(*) AS count FROM checkout_sessions
          WHERE state = 'review' OR (state = 'captured' AND expires_at <= clock_timestamp())
          GROUP BY 1
        ) reasons);
END
$$;
