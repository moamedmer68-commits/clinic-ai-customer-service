CREATE TABLE outcome_review_cases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id uuid NOT NULL REFERENCES reviews(id),
    kind text NOT NULL CHECK (kind IN ('publication', 'complaint', 'appeal')),
    previous_case_id uuid REFERENCES outcome_review_cases(id),
    reporter_id uuid NOT NULL REFERENCES users(id),
    reviewer_id uuid REFERENCES users(id),
    private_comment text CHECK (length(private_comment) BETWEEN 1 AND 2000),
    reason text NOT NULL CHECK (reason IN ('submission', 'privacy', 'eligibility', 'content', 'appeal')),
    decision_reason text CHECK (decision_reason IN ('eligible', 'privacy', 'eligibility', 'content', 'dismissed')),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'dismissed')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    decided_at timestamptz,
    version integer NOT NULL DEFAULT 1,
    CHECK (reviewer_id <> reporter_id),
    CHECK ((status = 'pending') = (reviewer_id IS NULL AND decided_at IS NULL AND decision_reason IS NULL)),
    CHECK ((kind = 'appeal') = (previous_case_id IS NOT NULL)),
    CHECK (kind = 'publication' OR private_comment IS NULL),
    UNIQUE (review_id, kind, reporter_id)
);
CREATE INDEX outcome_review_queue ON outcome_review_cases(created_at, id) WHERE status = 'pending';

CREATE TABLE outcome_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid,
    action text NOT NULL CHECK (action IN ('submit', 'complaint', 'appeal', 'decide', 'queue', 'staff_reviews', 'report', 'denied')),
    case_id uuid,
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    reason text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TRIGGER outcome_audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON outcome_audit
    FOR EACH STATEMENT EXECUTE FUNCTION protect_audit();

CREATE FUNCTION outcome_review_erasure() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    IF NEW.status = 'erased' AND OLD.status <> 'erased' THEN
        UPDATE outcome_review_cases c SET private_comment = NULL
            FROM reviews r JOIN appointments a ON a.id = r.appointment_id
            WHERE c.review_id = r.id AND a.patient_id = NEW.id AND c.private_comment IS NOT NULL;
        UPDATE reviews r SET status = 'withdrawn', version = version + 1
            FROM appointments a WHERE a.id = r.appointment_id AND a.patient_id = NEW.id
                AND r.status <> 'withdrawn' AND EXISTS (SELECT FROM outcome_review_cases c WHERE c.review_id = r.id);
    END IF;
    RETURN NEW;
END
$$;
REVOKE ALL ON FUNCTION outcome_review_erasure() FROM PUBLIC;
CREATE TRIGGER outcome_review_erase AFTER UPDATE OF status ON patients
    FOR EACH ROW EXECUTE FUNCTION outcome_review_erasure();

CREATE FUNCTION outcome_denial(p_reason text, p_request text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO outcome_audit(actor_id, action, request_id, reason)
    VALUES ((SELECT actor_id FROM account_session_identity()), 'denied', p_request,
        CASE WHEN p_reason IN ('unauthorized','forbidden','not_found','mfa_required','stale_revision',
            'conflict','validation_error') THEN p_reason ELSE 'unavailable' END)
$$;

CREATE FUNCTION outcome_review_command(p_action text, p_input jsonb, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    member record;
    visit appointments%ROWTYPE;
    rating reviews%ROWTYPE;
    review_case outcome_review_cases%ROWTYPE;
    prior_case outcome_review_cases%ROWTYPE;
    comment text := nullif(btrim(p_input->>'comment'), '');
    case_reason text := p_input->>'reason';
    accept_decision boolean := (p_input->>'accept')::boolean;
    result jsonb;
BEGIN
    SELECT * INTO who FROM account_session_identity();
    IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
    IF p_action = 'submit' THEN
        SELECT * INTO member FROM patient_portal_resolve_patient();
        SELECT * INTO visit FROM appointments WHERE id = (p_input->>'appointment_id')::uuid
            AND clinic_id = (p_input->>'clinic_id')::uuid AND branch_id = (p_input->>'branch_id')::uuid
            AND patient_id = member.patient_id FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        IF visit.status <> 'completed' THEN RAISE EXCEPTION 'conflict'; END IF;
        INSERT INTO reviews(clinic_id, branch_id, appointment_id, stars, body)
            VALUES (visit.clinic_id, visit.branch_id, visit.id, (p_input->>'stars')::integer, 'Verified rating')
            RETURNING * INTO rating;
        INSERT INTO outcome_review_cases(review_id, kind, reporter_id, private_comment, reason)
            VALUES (rating.id, 'publication', who.actor_id, comment, 'submission') RETURNING * INTO review_case;
    ELSIF p_action IN ('complaint', 'appeal') THEN
        SELECT * INTO rating FROM reviews WHERE id = (p_input->>'review_id')::uuid;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
        SELECT * INTO STRICT visit FROM appointments WHERE id = rating.appointment_id;
        IF who.audience = 'patient' THEN
            SELECT * INTO member FROM patient_portal_resolve_patient();
            IF member.patient_id <> visit.patient_id THEN RAISE EXCEPTION 'not_found'; END IF;
        ELSIF who.audience = 'staff' THEN
            SELECT * INTO member FROM shift_resolve_staff(visit.clinic_id, visit.branch_id);
            IF member.doctor_id IS DISTINCT FROM visit.doctor_id THEN RAISE EXCEPTION 'not_found'; END IF;
        ELSE
            RAISE EXCEPTION 'forbidden';
        END IF;

        IF p_action = 'appeal' THEN
            SELECT * INTO prior_case FROM outcome_review_cases WHERE id = (p_input->>'previous_case_id')::uuid
                AND review_id = rating.id AND status <> 'pending' AND kind <> 'appeal';
            IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
            case_reason := 'appeal';
        ELSIF rating.status <> 'published' OR case_reason NOT IN ('privacy', 'eligibility', 'content') THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        INSERT INTO outcome_review_cases(review_id, kind, previous_case_id, reporter_id, reason)
            VALUES (rating.id, p_action, prior_case.id, who.actor_id, case_reason) RETURNING * INTO review_case;
    ELSIF p_action = 'staff_reviews' THEN
        SELECT * INTO member FROM shift_resolve_staff((p_input->>'clinic_id')::uuid, (p_input->>'branch_id')::uuid);
        IF member.doctor_id IS NULL AND NOT (member.roles && ARRAY['clinic_owner','clinic_manager']) THEN
            RAISE EXCEPTION 'forbidden';
        END IF;
        SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)) INTO result FROM (
            SELECT r.id, r.stars, r.status, a.doctor_id = member.doctor_id AS can_report,
                (SELECT jsonb_build_object('id', c.id, 'status', c.status, 'kind', c.kind, 'decision_reason', c.decision_reason)
                    FROM outcome_review_cases c WHERE c.review_id = r.id AND c.reporter_id = who.actor_id
                        AND c.kind IN ('complaint', 'appeal') ORDER BY c.created_at DESC, c.id DESC LIMIT 1) AS own_case
            FROM reviews r JOIN appointments a ON a.id = r.appointment_id
            WHERE r.clinic_id = (p_input->>'clinic_id')::uuid AND r.branch_id = (p_input->>'branch_id')::uuid
                AND (r.status = 'published' OR EXISTS (SELECT FROM outcome_review_cases c
                    WHERE c.review_id = r.id AND c.reporter_id = who.actor_id AND c.kind IN ('complaint', 'appeal')))
                AND ((member.roles && ARRAY['clinic_owner','clinic_manager']) OR a.doctor_id = member.doctor_id)
            ORDER BY r.id LIMIT 100
        ) q;
    ELSIF p_action IN ('queue', 'decide') THEN
        IF who.audience <> 'platform' OR NOT platform_admin_is_reviewer(who.actor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
        PERFORM workplace_assert_fresh_mfa(who.mfa_at);
        IF p_action = 'queue' THEN
            SELECT jsonb_build_object('items', coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb))
                INTO result FROM (
                    SELECT c.id, c.review_id, c.kind, c.reason, c.version, r.stars,
                        CASE WHEN c.kind = 'publication' THEN c.private_comment END AS private_comment
                    FROM outcome_review_cases c JOIN reviews r ON r.id = c.review_id
                    WHERE c.status = 'pending' ORDER BY c.created_at, c.id LIMIT 100
                ) q;
        ELSE
            SELECT * INTO review_case FROM outcome_review_cases WHERE id = (p_input->>'case_id')::uuid FOR UPDATE;
            IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
            IF review_case.reporter_id = who.actor_id OR EXISTS (
                SELECT FROM outcome_review_cases earlier WHERE earlier.id = review_case.previous_case_id
                    AND earlier.reviewer_id = who.actor_id
            ) THEN RAISE EXCEPTION 'forbidden'; END IF;
            IF review_case.version IS DISTINCT FROM (p_input->>'revision')::integer THEN RAISE EXCEPTION 'stale_revision'; END IF;
            IF review_case.status <> 'pending' THEN RAISE EXCEPTION 'conflict'; END IF;
            SELECT * INTO STRICT rating FROM reviews WHERE id = review_case.review_id FOR UPDATE;
            IF directory_is_practice_affiliated(who.actor_id, rating.clinic_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
            IF accept_decision IS NULL OR coalesce(case_reason,'') NOT IN ('eligible', 'privacy', 'eligibility', 'content', 'dismissed') THEN
                RAISE EXCEPTION 'validation_error';
            END IF;
            IF accept_decision AND (review_case.kind = 'publication'
                OR (review_case.kind = 'appeal' AND case_reason = 'eligible')) THEN
                IF case_reason <> 'eligible' OR rating.status = 'withdrawn' OR NOT EXISTS (
                    SELECT FROM appointments a JOIN patients p ON p.id = a.patient_id
                        WHERE a.id = rating.appointment_id AND a.status = 'completed' AND p.status = 'active'
                ) THEN RAISE EXCEPTION 'conflict'; END IF;
                UPDATE reviews SET status = 'published', published_at = clock_timestamp(), version = version + 1
                    WHERE id = rating.id;
            ELSIF review_case.kind = 'publication' OR (review_case.kind = 'complaint' AND accept_decision) THEN
                UPDATE reviews SET status = 'hidden', version = version + 1
                    WHERE id = rating.id AND status <> 'withdrawn';
            END IF;
            UPDATE outcome_review_cases SET reviewer_id = who.actor_id,
                status = CASE WHEN accept_decision THEN 'accepted' ELSE 'dismissed' END,
                decision_reason = case_reason, decided_at = clock_timestamp(), version = version + 1
                WHERE id = review_case.id RETURNING * INTO review_case;
        END IF;
    ELSE
        RAISE EXCEPTION 'validation_error';
    END IF;

    INSERT INTO outcome_audit(actor_id, action, case_id, request_id)
        VALUES (who.actor_id, p_action, review_case.id, p_request);
    RETURN coalesce(result, jsonb_build_object('id', review_case.id, 'review_id', review_case.review_id,
        'version', review_case.version, 'status', review_case.status));
END
$$;

CREATE FUNCTION outcome_report(p_clinic uuid, p_branch uuid, p_measure text, p_month date, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    who record;
    staff record;
    actor uuid;
    begin_at timestamptz;
    end_at timestamptz;
    month_start date := date_trunc('month', clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date;
    permitted_doctor uuid;
    participants integer;
    complete_count integer;
    absent_count integer;
    details jsonb;
BEGIN
    IF p_month IS NULL THEN p_month := (month_start - interval '1 month')::date; END IF;
    IF p_month <> date_trunc('month', p_month)::date OR p_month >= month_start
        OR p_month < (month_start - interval '12 months')::date THEN RAISE EXCEPTION 'validation_error'; END IF;
    begin_at := p_month::timestamp AT TIME ZONE 'Africa/Cairo';
    end_at := (p_month + interval '1 month') AT TIME ZONE 'Africa/Cairo';

    IF p_measure IN ('attendance', 'performance', 'revenue', 'staff') THEN
        SELECT * INTO staff FROM shift_resolve_staff(p_clinic, p_branch);
        actor := staff.actor_id;
        IF p_measure IN ('revenue', 'staff') THEN
            IF NOT (staff.roles && ARRAY['clinic_owner', 'clinic_manager'])
                AND NOT (p_measure = 'revenue' AND 'accountant' = ANY(staff.roles)) THEN
                RAISE EXCEPTION 'forbidden';
            END IF;
        ELSIF NOT (staff.roles && ARRAY['clinic_owner', 'clinic_manager']) THEN
            IF staff.doctor_id IS NULL OR NOT staff.can_doctor THEN RAISE EXCEPTION 'forbidden'; END IF;
            permitted_doctor := staff.doctor_id;
        END IF;
    ELSIF p_measure = 'usage' THEN
        SELECT * INTO who FROM account_session_identity();
        IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
        IF who.audience <> 'staff' OR NOT workplace_is_owner(who.actor_id, p_clinic) THEN RAISE EXCEPTION 'not_found'; END IF;
        actor := who.actor_id;
    ELSIF p_measure IN ('growth', 'cost', 'settlement') AND p_clinic IS NULL AND p_branch IS NULL THEN
        SELECT * INTO who FROM account_session_identity();
        IF NOT FOUND THEN RAISE EXCEPTION 'unauthorized'; END IF;
        IF who.audience <> 'platform' OR NOT platform_admin_is_reviewer(who.actor_id) THEN RAISE EXCEPTION 'forbidden'; END IF;
        actor := who.actor_id;
    ELSE
        RAISE EXCEPTION 'not_found';
    END IF;

    IF p_measure IN ('attendance', 'performance') THEN
        SELECT count(DISTINCT patient_id), count(*) FILTER (WHERE status = 'completed'),
            count(*) FILTER (WHERE status = 'no_show')
        INTO participants, complete_count, absent_count FROM appointments
        WHERE clinic_id = p_clinic AND branch_id = p_branch AND starts_at >= begin_at AND starts_at < end_at
            AND (permitted_doctor IS NULL OR doctor_id = permitted_doctor) AND status IN ('completed', 'no_show');
        IF participants >= 5 AND complete_count >= 5 AND absent_count >= 5 THEN
            details := jsonb_build_object('completed', complete_count, 'no_show', absent_count,
                'attendance_ratio', round(complete_count::numeric / (complete_count + absent_count), 4));
        END IF;
    ELSIF p_measure IN ('revenue', 'settlement') THEN
        SELECT jsonb_agg(jsonb_build_object('currency', currency, 'settled_minor', net)) INTO details
        FROM (
            SELECT trim(p.currency) AS currency,
                sum(CASE WHEN p.status = 'captured' THEN p.amount_minor ELSE -p.amount_minor END) AS net
            FROM payments p JOIN invoices i ON i.id = p.invoice_id JOIN appointments a ON a.id = i.appointment_id
            WHERE p.captured_at >= begin_at AND p.captured_at < end_at AND p.status IN ('captured', 'refunded')
                AND (p_measure = 'settlement' OR (p.clinic_id = p_clinic AND p.branch_id = p_branch))
            GROUP BY p.currency HAVING count(DISTINCT a.patient_id) >= 5
        ) amounts;
    ELSIF p_measure IN ('cost', 'usage') THEN
        SELECT jsonb_agg(jsonb_build_object('currency', currency, 'calls', calls, 'cost_micros', cost)) INTO details
        FROM (
            SELECT trim(currency) AS currency, count(*) AS calls, sum(cost_micros) AS cost FROM ai_usage
            WHERE created_at >= begin_at AND created_at < end_at AND result = 'ok'
                AND (p_measure = 'cost' OR clinic_id = p_clinic)
            GROUP BY currency HAVING count(DISTINCT request_id) >= 5
        ) usage;
    ELSIF p_measure = 'staff' THEN
        SELECT count(DISTINCT actor_id) INTO participants FROM audit_logs
        WHERE clinic_id = p_clinic AND branch_id = p_branch AND created_at >= begin_at AND created_at < end_at
            AND result = 'allow';
        IF participants >= 5 THEN details := jsonb_build_object('active_staff', participants); END IF;
    ELSIF p_measure = 'growth' THEN
        SELECT count(*) INTO participants FROM clinics WHERE status = 'active'
            AND created_at >= begin_at AND created_at < end_at;
        IF participants >= 5 THEN details := jsonb_build_object('active_new_clinics', participants); END IF;
    END IF;
    INSERT INTO outcome_audit(actor_id, action, request_id)
        VALUES (actor, 'report', p_request);
    RETURN jsonb_build_object('measure', p_measure, 'month', p_month, 'time_zone', 'Africa/Cairo',
        'computed_at', clock_timestamp(), 'suppressed', details IS NULL, 'metrics', details);
END
$$;

CREATE FUNCTION outcome_public_rating_allowed(p_doctor uuid, p_count integer) RETURNS boolean
LANGUAGE sql STABLE SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT CASE WHEN current_setting('caredesk.outcomes', true) = 'on' THEN p_count >= 5 AND (
        SELECT count(DISTINCT a.patient_id) >= 5 FROM reviews r JOIN appointments a ON a.id = r.appointment_id
            JOIN patients pt ON pt.id = a.patient_id AND pt.status = 'active'
        WHERE a.doctor_id = p_doctor AND a.status = 'completed' AND r.status = 'published' AND EXISTS (
            SELECT FROM catalog_current_previews() AS c, jsonb_array_elements(c->'branches') AS b,
                jsonb_array_elements(b->'doctors') AS d
                WHERE (b->>'id')::uuid = r.branch_id AND (d->>'doctor_id')::uuid = p_doctor
        )
    )
        ELSE NOT EXISTS (
            SELECT FROM outcome_review_cases q JOIN reviews r ON r.id = q.review_id
                JOIN appointments a ON a.id = r.appointment_id
            WHERE a.doctor_id = p_doctor AND r.status = 'published'
        ) END
$$;
REVOKE ALL ON FUNCTION outcome_public_rating_allowed(uuid, integer) FROM PUBLIC;

CREATE FUNCTION local_discovery_doctor_reviews(p_doctor_id uuid, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE result jsonb;
BEGIN
    result := local_discovery_doctor_reviews_original(p_doctor_id, p_request);
    IF NOT outcome_public_rating_allowed(p_doctor_id, (result->>'published_count')::integer) THEN
        RETURN result || '{"ratings_available":false,"published_count":0,"average_stars":null,"items":[]}'::jsonb;
    ELSIF current_setting('caredesk.outcomes', true) = 'on' THEN
        RETURN result || '{"items":[]}'::jsonb;
    END IF;
    RETURN result;
END
$$;

CREATE FUNCTION local_discovery_published_snapshot(p_visit_date date, p_request text, p_action text DEFAULT 'local_doctors_search')
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    result jsonb;
    projected jsonb;
BEGIN
    result := local_discovery_published_snapshot_original(p_visit_date, p_request, p_action);
    SELECT coalesce(jsonb_object_agg(item.key, item.value), '{}'::jsonb) INTO projected
        FROM jsonb_each(result->'doctor_ratings') AS item
        WHERE outcome_public_rating_allowed(item.key::uuid, (item.value->>'published_count')::integer);
    RETURN result || jsonb_build_object('doctor_ratings', projected, 'ratings_available', projected <> '{}'::jsonb);
END
$$;
