-- Feature 015: keep the canonical booking, queue, consent, and delivery owners.
CREATE TABLE waiting_lists (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    patient_id uuid NOT NULL REFERENCES patients(id),
    service_id uuid NOT NULL,
    doctor_branch_id uuid NOT NULL,
    earliest timestamptz NOT NULL,
    latest timestamptz NOT NULL,
    priority integer NOT NULL DEFAULT 0 CHECK (priority >= 0),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'offered', 'accepted', 'expired', 'declined', 'left')),
    offered_slot_id uuid,
    offered_doctor_id uuid,
    offered_at timestamptz,
    offer_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    CHECK (earliest < latest),
    CHECK (num_nonnulls(offered_slot_id, offered_doctor_id, offered_at, offer_until) IN (0, 4)),
    CHECK (status NOT IN ('offered', 'accepted') OR offer_until IS NOT NULL),
    CHECK (offer_until IS NULL OR (offer_until > offered_at AND offer_until <= offered_at + interval '5 minutes')),
    FOREIGN KEY (clinic_id, branch_id, doctor_branch_id, service_id)
        REFERENCES services(clinic_id, branch_id, doctor_branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, offered_slot_id, offered_doctor_id, service_id)
        REFERENCES appointment_slots(clinic_id, branch_id, id, doctor_id, service_id)
);
CREATE UNIQUE INDEX queue_updates_one_live_entry ON waiting_lists(patient_id, service_id)
    WHERE status IN ('queued', 'offered', 'accepted');
CREATE UNIQUE INDEX queue_updates_one_live_offer ON waiting_lists(offered_slot_id)
    WHERE status IN ('offered', 'accepted');
CREATE INDEX queue_updates_match_order ON waiting_lists(service_id, status, priority, created_at, id);

CREATE TABLE queue_update_receipts (
    actor_id uuid NOT NULL REFERENCES users(id),
    operation text NOT NULL CHECK (operation IN ('join')),
    key_digest text NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    request_digest text NOT NULL CHECK (request_digest ~ '^[0-9a-f]{64}$'),
    waiting_id uuid NOT NULL REFERENCES waiting_lists(id),
    PRIMARY KEY (actor_id, operation, key_digest)
);

CREATE TABLE queue_update_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor_id uuid REFERENCES users(id),
    clinic_id uuid,
    branch_id uuid,
    action text NOT NULL CHECK (action ~ '^[a-z_]{3,40}$'),
    result text NOT NULL CHECK (result IN ('allow', 'deny')),
    reason_code text NOT NULL,
    request_id text NOT NULL CHECK (request_id ~ '^[A-Za-z0-9._:-]{1,64}$'),
    CHECK (result = 'deny' OR (actor_id IS NOT NULL AND reason_code = 'authorized')),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches(clinic_id, id)
);
CREATE TRIGGER queue_update_audit_immutable BEFORE UPDATE OR DELETE ON queue_update_audit
    FOR EACH ROW EXECUTE FUNCTION protect_audit();

CREATE FUNCTION queue_updates_audit_denial(p_action text, p_reason text, p_request text)
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
    INSERT INTO queue_update_audit(actor_id, action, result, reason_code, request_id)
    VALUES ((SELECT actor_id FROM account_session_identity()), p_action, 'deny',
        CASE WHEN p_reason IN ('unauthorized', 'forbidden', 'not_found', 'conflict', 'expired',
            'stale_revision', 'validation_error', 'unavailable') THEN p_reason ELSE 'unavailable' END, p_request)
$$;

CREATE FUNCTION queue_updates_waiting_json(p_wait waiting_lists) RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object(
        'id', p_wait.id, 'version', p_wait.version, 'service_id', p_wait.service_id,
        'earliest', p_wait.earliest, 'latest', p_wait.latest, 'offer_until', p_wait.offer_until,
        'status', CASE WHEN p_wait.status IN ('offered', 'accepted') AND p_wait.offer_until <= clock_timestamp()
            OR p_wait.status = 'queued' AND p_wait.latest <= clock_timestamp() THEN 'expired' ELSE p_wait.status END)
$$;

CREATE FUNCTION queue_updates_waiting(p_clinic uuid, p_branch uuid, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_items jsonb;
BEGIN
    SELECT actor_id, patient_id INTO v_actor, v_patient FROM patient_portal_resolve_patient();
    IF NOT EXISTS (SELECT FROM branches WHERE (clinic_id, id) = (p_clinic, p_branch) AND status = 'active')
    THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT coalesce(jsonb_agg(queue_updates_waiting_json(w) ORDER BY w.created_at DESC), '[]'::jsonb)
    INTO v_items FROM (
        SELECT x.* FROM waiting_lists x
        WHERE (x.clinic_id, x.branch_id, x.patient_id) = (p_clinic, p_branch, v_patient)
        ORDER BY x.created_at DESC LIMIT 50
    ) w;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_actor, p_clinic, p_branch, 'waiting', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('items', v_items);
END
$$;

CREATE FUNCTION queue_updates_join(
    p_clinic uuid, p_branch uuid, p_service uuid, p_earliest timestamptz, p_latest timestamptz,
    p_key text, p_digest text, p_request text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_offering uuid;
    v_wait waiting_lists;
    v_receipt queue_update_receipts;
BEGIN
    SELECT actor_id, patient_id INTO v_actor, v_patient FROM patient_portal_resolve_patient();
    SELECT s.doctor_branch_id INTO v_offering FROM services s
    JOIN branches b ON (b.clinic_id, b.id) = (s.clinic_id, s.branch_id) AND b.status = 'active'
    JOIN clinics c ON c.id = s.clinic_id AND c.status = 'active'
    WHERE (s.clinic_id, s.branch_id, s.id) = (p_clinic, p_branch, p_service) AND s.active
      AND EXISTS (SELECT FROM jsonb_array_elements(directory_public_preview(p_clinic, 'en-EG', clock_timestamp())->'branches') pb
                    CROSS JOIN LATERAL jsonb_array_elements(pb->'doctors') pd
                    CROSS JOIN LATERAL jsonb_array_elements(pd->'services') ps
                  WHERE (pb->>'id')::uuid = p_branch AND (ps->>'service_id')::uuid = p_service);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    -- Serialize retries and concurrent enrollment for the same patient.
    PERFORM pg_advisory_xact_lock(hashtextextended('queue_updates:' || v_actor::text, 0));
    SELECT * INTO v_receipt FROM queue_update_receipts
    WHERE (actor_id, operation, key_digest) = (v_actor, 'join', p_key);
    IF FOUND THEN
        IF v_receipt.request_digest <> p_digest THEN RAISE EXCEPTION 'conflict'; END IF;
        SELECT * INTO STRICT v_wait FROM waiting_lists WHERE id = v_receipt.waiting_id;
        RETURN queue_updates_waiting_json(v_wait);
    END IF;
    IF p_earliest >= p_latest OR p_latest <= clock_timestamp()
       OR p_latest > clock_timestamp() + interval '60 days' THEN RAISE EXCEPTION 'validation_error'; END IF;
    UPDATE waiting_lists SET status = 'expired', version = version + 1
    WHERE (patient_id, service_id) = (v_patient, p_service)
      AND (status = 'queued' AND latest <= clock_timestamp()
        OR status IN ('offered', 'accepted') AND offer_until <= clock_timestamp());
    IF EXISTS (SELECT FROM waiting_lists WHERE (patient_id, service_id) = (v_patient, p_service)
         AND status IN ('queued', 'offered', 'accepted')) THEN RAISE EXCEPTION 'conflict'; END IF;
    INSERT INTO waiting_lists(clinic_id, branch_id, patient_id, service_id, doctor_branch_id, earliest, latest)
    VALUES (p_clinic, p_branch, v_patient, p_service, v_offering, p_earliest, p_latest) RETURNING * INTO v_wait;
    INSERT INTO queue_update_receipts VALUES(v_actor, 'join', p_key, p_digest, v_wait.id);
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_actor, p_clinic, p_branch, 'join', 'allow', 'authorized', p_request);
    RETURN queue_updates_waiting_json(v_wait);
END
$$;

CREATE FUNCTION queue_updates_capacity_open(p_slot appointment_slots) RETURNS boolean
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT booking_slot_terms(p_slot.clinic_id, p_slot.branch_id, p_slot.id) IS NOT NULL
    AND NOT EXISTS (
        SELECT FROM appointments a WHERE a.doctor_id = p_slot.doctor_id
          AND tstzrange(a.busy_from, a.busy_until, '[)') && tstzrange(p_slot.busy_from, p_slot.busy_until, '[)')
          AND (a.status IN ('confirmed', 'checked_in', 'in_service')
            OR a.status = 'held' AND a.hold_expires_at > clock_timestamp())
    )
$$;

CREATE FUNCTION queue_updates_match(p_clinic uuid, p_branch uuid, p_slot uuid, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_slot appointment_slots;
    v_wait waiting_lists;
    v_now timestamptz;
    v_outcome text := 'none';
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_desk THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO v_slot FROM appointment_slots
    WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_slot)
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    v_now := clock_timestamp();
    IF NOT EXISTS (SELECT FROM appointments WHERE slot_id = p_slot AND status IN ('cancelled', 'expired', 'rescheduled'))
       OR NOT queue_updates_capacity_open(v_slot) THEN RAISE EXCEPTION 'conflict'; END IF;
    UPDATE waiting_lists SET status = 'expired', version = version + 1
    WHERE offered_slot_id = p_slot AND status IN ('offered', 'accepted') AND offer_until <= v_now;
    IF EXISTS (SELECT FROM waiting_lists WHERE offered_slot_id = p_slot AND status IN ('offered', 'accepted')) THEN
        v_outcome := 'already_offered';
    ELSE
        -- Service serialization is derived from the scope above. It prevents a simultaneous offer
        -- on a second released slot from skipping the first eligible position unnecessarily.
        PERFORM pg_advisory_xact_lock(hashtextextended('queue_service:' || v_slot.service_id::text, 0));
        SELECT w.* INTO v_wait FROM waiting_lists w
        JOIN patients p ON p.id = w.patient_id AND p.status = 'active'
        JOIN users u ON u.id = p.user_id AND u.status = 'active'
        WHERE w.service_id = v_slot.service_id AND w.status = 'queued'
          AND v_slot.starts_at >= w.earliest AND v_slot.starts_at > v_now AND v_slot.starts_at < w.latest
          AND NOT EXISTS (SELECT FROM appointments a WHERE a.patient_id = w.patient_id
            AND a.slot_id = p_slot AND a.status IN ('held','confirmed','checked_in','in_service'))
        ORDER BY w.priority DESC, w.created_at, w.id LIMIT 1 FOR UPDATE OF w;
        IF FOUND THEN
            UPDATE waiting_lists SET status = 'offered', offered_slot_id = p_slot,
                offered_doctor_id = v_slot.doctor_id, offered_at = v_now,
                offer_until = least(v_now + interval '5 minutes', v_slot.starts_at),
                version = version + 1 WHERE id = v_wait.id;
            INSERT INTO notifications(clinic_id, branch_id, user_id, channel, template, dedupe_key, status, queue_purpose)
            SELECT p_clinic, p_branch, p.user_id, 'in_app', 'waitlist_offer',
                'queue_offer:' || v_wait.id, 'delivered', 'clinic_updates'
            FROM patients p WHERE p.id = v_wait.patient_id
            ON CONFLICT ON CONSTRAINT uq_notifications_clinic_dedupe DO NOTHING;
            v_outcome := 'offered';
        END IF;
    END IF;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_staff.actor_id, p_clinic, p_branch, 'match', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('outcome', v_outcome);
END
$$;

CREATE FUNCTION queue_updates_decide(
    p_clinic uuid, p_branch uuid, p_id uuid, p_decision text, p_version integer, p_request text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_wait waiting_lists;
    v_slot appointment_slots;
    v_next text;
    v_terms jsonb;
BEGIN
    SELECT actor_id, patient_id INTO v_actor, v_patient FROM patient_portal_resolve_patient();
    SELECT * INTO v_wait FROM waiting_lists
    WHERE (clinic_id, branch_id, id, patient_id) = (p_clinic, p_branch, p_id, v_patient);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_wait.offered_slot_id IS NOT NULL THEN
        SELECT * INTO STRICT v_slot FROM appointment_slots WHERE id = v_wait.offered_slot_id FOR UPDATE;
    END IF;
    SELECT * INTO STRICT v_wait FROM waiting_lists WHERE id = p_id FOR UPDATE;
    IF p_decision = 'accept' THEN
        IF v_wait.status NOT IN ('offered', 'accepted') THEN RAISE EXCEPTION 'conflict'; END IF;
        IF v_wait.offer_until <= clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
        IF v_slot.id IS DISTINCT FROM v_wait.offered_slot_id OR NOT queue_updates_capacity_open(v_slot)
        THEN RAISE EXCEPTION 'conflict'; END IF;
        v_next := 'accepted';
        v_terms := booking_slot_terms(p_clinic, p_branch, v_slot.id);
        IF v_terms IS NULL THEN RAISE EXCEPTION 'conflict'; END IF;
    ELSIF p_decision = 'decline' THEN
        IF v_wait.status NOT IN ('offered', 'declined') THEN RAISE EXCEPTION 'conflict'; END IF;
        IF v_wait.status <> 'declined' AND v_wait.offer_until <= clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
        v_next := 'declined';
    ELSIF p_decision = 'leave' THEN
        IF v_wait.status NOT IN ('queued', 'offered', 'accepted', 'left') THEN RAISE EXCEPTION 'conflict'; END IF;
        v_next := 'left';
    ELSE
        RAISE EXCEPTION 'validation_error';
    END IF;
    IF v_wait.status <> v_next THEN
        IF p_version <> v_wait.version THEN RAISE EXCEPTION 'stale_revision'; END IF;
        UPDATE waiting_lists SET status = v_next, version = version + 1 WHERE id = p_id RETURNING * INTO v_wait;
    END IF;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_actor, p_clinic, p_branch, 'decide', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('entry', queue_updates_waiting_json(v_wait), 'review', v_terms);
END
$$;

CREATE FUNCTION queue_updates_turn(p_id text, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_patient uuid;
    v_appt appointments;
    v_turn queue_entries;
    v_ahead bigint;
BEGIN
    SELECT actor_id, patient_id INTO v_actor, v_patient FROM patient_portal_resolve_patient();
    SELECT a.* INTO v_appt FROM appointments a
    WHERE a.patient_id = v_patient AND (a.id::text = p_id OR a.public_reference = p_id);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    SELECT q.* INTO v_turn FROM queue_entries q WHERE q.appointment_id = v_appt.id;
    IF FOUND AND v_turn.status = 'waiting' THEN
        SELECT count(*) INTO v_ahead FROM queue_entries q
        WHERE (q.clinic_id, q.branch_id, q.doctor_id, q.local_day) =
              (v_turn.clinic_id, v_turn.branch_id, v_turn.doctor_id, v_turn.local_day)
          AND q.id <> v_turn.id
          AND (q.status IN ('called', 'serving') OR q.status = 'waiting' AND q.number < v_turn.number);
    END IF;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_actor, v_appt.clinic_id, v_appt.branch_id, 'turn', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('number', v_turn.number, 'people_ahead', v_ahead, 'status', v_turn.status,
        'range', NULL, 'as_of', statement_timestamp());
END
$$;

CREATE FUNCTION queue_updates_branch(p_clinic uuid, p_branch uuid, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_items jsonb;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT (v_staff.can_desk OR v_staff.can_doctor) THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT coalesce(jsonb_agg(jsonb_build_object('id', q.id, 'number', q.number,
                   'status', q.status, 'version', q.version, 'delay_minutes', q.delay_minutes)
                   ORDER BY q.number, q.id), '[]'::jsonb) INTO v_items
    FROM (
        SELECT x.* FROM queue_entries x WHERE (x.clinic_id, x.branch_id) = (p_clinic, p_branch)
          AND x.local_day = (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date
          AND (v_staff.can_desk OR x.doctor_id = v_staff.doctor_id)
        ORDER BY x.number, x.id LIMIT 100
    ) q;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_staff.actor_id, p_clinic, p_branch, 'branch', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('items', v_items, 'as_of', statement_timestamp());
END
$$;

-- Notification operations share Feature 013's durable delivery records.
ALTER TABLE notifications DROP CONSTRAINT notifications_channel_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_channel_check
    CHECK (channel IN ('in_app', 'sms', 'email', 'whatsapp', 'web_push'));
ALTER TABLE notifications ADD COLUMN queue_purpose text CHECK (queue_purpose IN ('reminders', 'clinic_updates', 'credentials'));
ALTER TABLE notifications ADD COLUMN queue_revision integer CHECK (queue_revision > 0);
ALTER TABLE notifications ADD CONSTRAINT queue_updates_notification_boundary
    CHECK (queue_purpose IS NULL OR (user_id IS NOT NULL AND clinic_patient_id IS NULL
      AND clinic_id IS NOT NULL AND branch_id IS NOT NULL AND channel IN ('in_app','sms','email','web_push')));
CREATE INDEX queue_updates_due_notification ON notifications(clinic_id, branch_id, deliver_at) WHERE queue_purpose IS NOT NULL;

CREATE TABLE notification_preferences (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id),
    clinic_id uuid REFERENCES clinics(id),
    purpose text NOT NULL CHECK (purpose IN ('reminders', 'clinic_updates')),
    channel text NOT NULL CHECK (channel IN ('sms','email','web_push')),
    enabled boolean NOT NULL DEFAULT false,
    locale text NOT NULL CHECK (locale IN ('ar-EG','en-EG')),
    quiet_hours jsonb,
    endpoint_ref text,
    verified_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    CHECK (num_nonnulls(endpoint_ref, verified_at) IN (0, 2)),
    CHECK (NOT enabled OR verified_at IS NOT NULL),
    CHECK (endpoint_ref IS NULL OR endpoint_ref ~ '^synthetic-[a-zA-Z0-9_-]{4,64}$'),
    CHECK (quiet_hours IS NULL OR quiet_hours ?& ARRAY['start','end']),
    UNIQUE NULLS NOT DISTINCT (clinic_id, user_id, purpose, channel)
);

CREATE FUNCTION queue_updates_preference_json(p_pref notification_preferences) RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object('purpose', p_pref.purpose, 'channel', p_pref.channel, 'enabled', p_pref.enabled,
        'locale', p_pref.locale, 'quiet_hours', p_pref.quiet_hours, 'version', p_pref.version,
        'verified', p_pref.verified_at IS NOT NULL)
$$;

CREATE FUNCTION queue_updates_preferences(p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_items jsonb;
BEGIN
    SELECT actor_id INTO v_actor FROM patient_portal_resolve_patient();
    SELECT coalesce(jsonb_agg(queue_updates_preference_json(f) ORDER BY f.purpose, f.channel), '[]'::jsonb)
    INTO v_items FROM notification_preferences f WHERE f.user_id = v_actor AND f.clinic_id IS NULL;
    INSERT INTO queue_update_audit(actor_id, action, result, reason_code, request_id)
    VALUES (v_actor, 'preferences', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('items', v_items);
END
$$;

CREATE FUNCTION queue_updates_set_preference(
    p_purpose text, p_channel text, p_enabled boolean, p_locale text, p_start time, p_end time,
    p_version integer, p_request text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_pref notification_preferences;
    v_quiet jsonb;
BEGIN
    SELECT actor_id INTO v_actor FROM patient_portal_resolve_patient();
    IF p_purpose NOT IN ('reminders','clinic_updates') OR p_channel NOT IN ('sms','email','web_push')
      OR p_locale NOT IN ('ar-EG','en-EG') OR num_nonnulls(p_start, p_end) = 1 OR p_start = p_end
    THEN RAISE EXCEPTION 'validation_error'; END IF;
    IF p_start IS NOT NULL THEN v_quiet := jsonb_build_object('start', p_start, 'end', p_end); END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended('queue_preferences:' || v_actor::text, 0));
    SELECT * INTO v_pref FROM notification_preferences
    WHERE user_id = v_actor AND clinic_id IS NULL AND (purpose, channel) = (p_purpose, p_channel)
    FOR UPDATE;
    IF NOT FOUND THEN
        IF p_enabled THEN RAISE EXCEPTION 'conflict'; END IF;
        IF p_version <> 0 THEN RAISE EXCEPTION 'stale_revision'; END IF;
        INSERT INTO notification_preferences(user_id, purpose, channel, enabled, locale, quiet_hours)
        VALUES (v_actor, p_purpose, p_channel, false, p_locale, v_quiet) RETURNING * INTO v_pref;
    ELSIF (v_pref.enabled, v_pref.locale, v_pref.quiet_hours) IS DISTINCT FROM (p_enabled, p_locale, v_quiet) THEN
        IF p_enabled AND v_pref.verified_at IS NULL THEN RAISE EXCEPTION 'conflict'; END IF;
        IF p_version <> v_pref.version THEN RAISE EXCEPTION 'stale_revision'; END IF;
        UPDATE notification_preferences SET enabled = p_enabled, locale = p_locale,
            quiet_hours = v_quiet, version = version + 1 WHERE id = v_pref.id RETURNING * INTO v_pref;
    END IF;
    INSERT INTO queue_update_audit(actor_id, action, result, reason_code, request_id)
    VALUES (v_actor, 'set_preference', 'allow', 'authorized', p_request);
    RETURN queue_updates_preference_json(v_pref);
END
$$;

CREATE FUNCTION queue_updates_notice_json(p_notice notifications) RETURNS jsonb
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT jsonb_build_object('id', p_notice.id, 'version', p_notice.version,
        'purpose', p_notice.queue_purpose, 'template', p_notice.template, 'channel', p_notice.channel,
        'status', p_notice.status, 'attempts', p_notice.attempts, 'reason', p_notice.error_code,
        'read_at', p_notice.read_at, 'deliver_at', p_notice.deliver_at)
$$;

CREATE FUNCTION queue_updates_inbox(p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_items jsonb;
BEGIN
    -- The staff inbox is branch-scoped separately. This is the personal patient inbox.
    SELECT actor_id INTO v_actor FROM patient_portal_resolve_patient();
    SELECT coalesce(jsonb_agg(queue_updates_notice_json(n) ORDER BY n.created_at DESC), '[]'::jsonb)
    INTO v_items FROM (
        SELECT x.* FROM notifications x WHERE x.user_id = v_actor AND x.queue_purpose IN ('reminders','clinic_updates')
          AND x.channel = 'in_app' AND x.status = 'delivered'
        ORDER BY x.created_at DESC LIMIT 50
    ) n;
    INSERT INTO queue_update_audit(actor_id, action, result, reason_code, request_id)
    VALUES (v_actor, 'inbox', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('items', v_items);
END
$$;

CREATE FUNCTION queue_updates_read_notice(p_id uuid, p_version integer, p_request text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_notice notifications;
BEGIN
    SELECT actor_id INTO v_actor FROM patient_portal_resolve_patient();
    SELECT * INTO v_notice FROM notifications WHERE id = p_id AND user_id = v_actor
      AND queue_purpose IN ('reminders','clinic_updates') AND channel = 'in_app' AND status = 'delivered'
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_notice.read_at IS NULL THEN
        IF p_version <> v_notice.version THEN RAISE EXCEPTION 'stale_revision'; END IF;
        UPDATE notifications SET read_at = clock_timestamp(), version = version + 1 WHERE id = p_id RETURNING * INTO v_notice;
    END IF;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_actor, v_notice.clinic_id, v_notice.branch_id, 'read_notice', 'allow', 'authorized', p_request);
    RETURN queue_updates_notice_json(v_notice);
END
$$;

CREATE FUNCTION queue_updates_enqueue(p_appt appointments, p_purpose text, p_template text, p_revision integer)
RETURNS integer LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_user uuid;
    v_count integer;
BEGIN
    SELECT user_id INTO v_user FROM patients WHERE id = p_appt.patient_id AND status = 'active';
    IF v_user IS NULL OR coalesce(privacy_check_send_permitted(p_appt.patient_id, p_purpose)->>'permitted', 'false') <> 'true'
    THEN RETURN 0; END IF;
    INSERT INTO notifications(clinic_id, branch_id, user_id, appointment_id, channel, template, dedupe_key,
        status, queue_purpose, queue_revision)
    SELECT p_appt.clinic_id, p_appt.branch_id, v_user, p_appt.id, channel, p_template,
        concat('queue:', p_template, ':', p_appt.id, ':', p_revision, ':', channel),
        CASE WHEN channel = 'in_app' THEN 'delivered' ELSE 'queued' END, p_purpose, p_revision
    FROM (
        VALUES ('in_app')
        UNION ALL
        SELECT f.channel FROM notification_preferences f WHERE f.clinic_id IS NULL AND f.user_id = v_user
          AND f.purpose = p_purpose AND f.verified_at IS NOT NULL AND f.enabled
          AND NOT EXISTS (SELECT FROM notification_preferences blocked
            WHERE (blocked.user_id, blocked.clinic_id, blocked.purpose, blocked.channel)
                = (v_user, p_appt.clinic_id, p_purpose, f.channel) AND NOT blocked.enabled)
    ) channels(channel)
    ON CONFLICT ON CONSTRAINT uq_notifications_clinic_dedupe DO NOTHING;
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RETURN v_count;
END
$$;

CREATE FUNCTION queue_updates_delay(p_clinic uuid, p_branch uuid, p_id uuid, p_version integer, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_turn queue_entries;
    v_appt appointments;
    v_count integer;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_desk THEN RAISE EXCEPTION 'forbidden'; END IF;
    SELECT * INTO v_turn FROM queue_entries WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_id);
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    -- Follow the shift writer's order: appointment, then queue ticket.
    SELECT * INTO STRICT v_appt FROM appointments WHERE id = v_turn.appointment_id FOR UPDATE;
    SELECT * INTO STRICT v_turn FROM queue_entries WHERE id = p_id FOR UPDATE;
    IF v_turn.version <> p_version THEN RAISE EXCEPTION 'stale_revision'; END IF;
    IF v_turn.delay_minutes <= 0 OR v_turn.status NOT IN ('waiting','called')
         OR v_appt.status <> 'checked_in' THEN RAISE EXCEPTION 'conflict'; END IF;
    v_count := queue_updates_enqueue(v_appt, 'clinic_updates', 'queue_delay', p_version);
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_staff.actor_id, p_clinic, p_branch, 'delay', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('eligible_count', CASE WHEN v_count > 0 THEN 1 ELSE 0 END);
END
$$;

CREATE FUNCTION queue_updates_reminders(p_clinic uuid, p_branch uuid, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_appt appointments;
    v_count integer := 0;
    v_credentials integer;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_desk THEN RAISE EXCEPTION 'forbidden'; END IF;
    FOR v_appt IN SELECT a.* FROM appointments a
        WHERE (a.clinic_id, a.branch_id) = (p_clinic, p_branch) AND a.status = 'confirmed'
          AND a.starts_at > clock_timestamp() AND a.starts_at <= clock_timestamp() + interval '1 day'
        ORDER BY a.starts_at, a.id LIMIT 100
    LOOP
        v_count := v_count + queue_updates_enqueue(v_appt, 'reminders', 'visit_reminder', v_appt.version);
    END LOOP;
    INSERT INTO notifications(clinic_id, branch_id, user_id, channel, template, dedupe_key,
        status, queue_purpose, queue_revision)
    SELECT p_clinic, p_branch, v_staff.actor_id, 'in_app', 'credential_expiry',
        concat('queue_credential:', v.id, ':', v.version, ':', v_staff.actor_id, ':', p_branch),
        'delivered', 'credentials', v.version
    FROM verifications v WHERE v.status = 'approved'
      AND v.expires_at > clock_timestamp() AND v.expires_at <= clock_timestamp() + interval '30 days'
      AND ((v.clinic_id, v.branch_id) = (p_clinic, p_branch)
        OR EXISTS (SELECT FROM doctor_branches d WHERE (d.clinic_id, d.branch_id, d.doctor_id)
            = (p_clinic, p_branch, v.doctor_id) AND d.status = 'active'))
    ON CONFLICT ON CONSTRAINT uq_notifications_clinic_dedupe DO NOTHING;
    GET DIAGNOSTICS v_credentials = ROW_COUNT;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_staff.actor_id, p_clinic, p_branch, 'reminders', 'allow', 'authorized', p_request);
    RETURN jsonb_build_object('queued_count', v_count, 'credential_notice_count', v_credentials);
END
$$;

CREATE FUNCTION queue_updates_delivery(p_clinic uuid, p_branch uuid, p_id uuid, p_mode text, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_notice notifications;
    v_pref notification_preferences;
    v_appt appointments;
    v_allowed boolean;
    v_now timestamptz := clock_timestamp();
    v_quiet boolean;
    v_start time;
    v_end time;
    v_local time := (v_now AT TIME ZONE 'Africa/Cairo')::time;
    v_attempt integer;
    v_items jsonb;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_desk THEN RAISE EXCEPTION 'forbidden'; END IF;
    INSERT INTO queue_update_audit(actor_id, clinic_id, branch_id, action, result, reason_code, request_id)
    VALUES (v_staff.actor_id, p_clinic, p_branch, 'delivery', 'allow', 'authorized', p_request);
    IF p_id IS NULL THEN
        SELECT coalesce(jsonb_agg(queue_updates_notice_json(n) ORDER BY n.created_at DESC), '[]'::jsonb)
        INTO v_items FROM (
            SELECT x.* FROM notifications x WHERE (x.clinic_id, x.branch_id) = (p_clinic, p_branch)
              AND x.queue_purpose IS NOT NULL
              AND (x.channel <> 'in_app' OR (x.queue_purpose = 'credentials' AND x.user_id = v_staff.actor_id))
            ORDER BY x.created_at DESC LIMIT 50
        ) n;
        RETURN jsonb_build_object('items', v_items);
    END IF;
    SELECT * INTO v_notice FROM notifications WHERE (clinic_id, branch_id, id) = (p_clinic, p_branch, p_id)
      AND queue_purpose IN ('reminders','clinic_updates') AND channel IN ('sms','email','web_push')
    FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    IF v_notice.status NOT IN ('queued', 'failed') OR v_notice.deliver_at > v_now THEN
        RETURN queue_updates_notice_json(v_notice);
    END IF;
    SELECT * INTO v_appt FROM appointments WHERE id = v_notice.appointment_id;
    SELECT * INTO v_pref FROM notification_preferences f WHERE f.user_id = v_notice.user_id
      AND f.clinic_id IS NULL AND (f.purpose, f.channel) = (v_notice.queue_purpose, v_notice.channel)
    FOR UPDATE;
    v_allowed := v_pref.enabled IS TRUE AND v_pref.verified_at IS NOT NULL
        AND v_appt.status IN ('confirmed','checked_in')
        AND EXISTS (SELECT FROM patients p WHERE p.id = v_appt.patient_id AND p.user_id = v_notice.user_id)
        AND coalesce(privacy_check_send_permitted(v_appt.patient_id, v_notice.queue_purpose)->>'permitted', 'false') = 'true'
        AND NOT EXISTS (SELECT FROM notification_preferences f
          WHERE (f.user_id, f.clinic_id, f.purpose, f.channel) =
                (v_notice.user_id, p_clinic, v_notice.queue_purpose, v_notice.channel)
            AND NOT f.enabled);
    IF v_allowed AND v_notice.template = 'queue_delay' THEN
        v_allowed := EXISTS (SELECT FROM queue_entries q WHERE q.appointment_id = v_appt.id
            AND q.version = v_notice.queue_revision AND q.status IN ('waiting','called'));
    ELSIF v_allowed AND v_notice.template = 'visit_reminder' THEN
        v_allowed := v_appt.version = v_notice.queue_revision AND v_appt.starts_at > v_now;
    END IF;
    IF v_notice.error_code = 'ack_unknown' THEN
        -- Resolve only the prior acknowledgment. An unresolved adapter result never causes a second attempt.
        UPDATE notifications SET status = CASE WHEN p_mode = 'reconciled' THEN 'delivered' ELSE 'exhausted' END,
            error_code = CASE WHEN p_mode = 'reconciled' THEN NULL ELSE 'unconfirmed_delivery' END,
            updated_at = v_now, version = version + 1 WHERE id = p_id RETURNING * INTO v_notice;
    ELSIF NOT coalesce(v_allowed, false) THEN
        UPDATE notifications SET status = 'skipped', error_code = 'authorization_or_visit_changed',
            updated_at = v_now, version = version + 1 WHERE id = p_id RETURNING * INTO v_notice;
    ELSE
        IF v_pref.quiet_hours IS NOT NULL THEN
            v_start := (v_pref.quiet_hours->>'start')::time;
            v_end := (v_pref.quiet_hours->>'end')::time;
            v_quiet := CASE WHEN v_start < v_end THEN v_local >= v_start AND v_local < v_end
                            ELSE v_local >= v_start OR v_local < v_end END;
        ELSE
            v_quiet := false;
        END IF;
        IF v_quiet THEN
            UPDATE notifications SET deliver_at = (
                ((v_now AT TIME ZONE 'Africa/Cairo')::date
                + CASE WHEN v_start > v_end AND v_local >= v_start THEN 1 ELSE 0 END) + v_end
            ) AT TIME ZONE 'Africa/Cairo', updated_at = v_now, version = version + 1
            WHERE id = p_id RETURNING * INTO v_notice;
        ELSE
            v_attempt := v_notice.attempts + 1;
            UPDATE notifications SET attempts = v_attempt, updated_at = v_now, version = version + 1,
                provider_ref = 'simulated-' || p_id::text,
                status = CASE WHEN p_mode = 'delivered' THEN 'delivered'
                              WHEN p_mode = 'uncertain' OR v_attempt < 3 THEN 'failed' ELSE 'exhausted' END,
                error_code = CASE WHEN p_mode = 'delivered' THEN NULL WHEN p_mode = 'uncertain' THEN 'ack_unknown'
                                  ELSE 'simulated_rejection' END,
                deliver_at = CASE WHEN p_mode IN ('rejected', 'uncertain') THEN v_now + interval '30 seconds'
                                  ELSE v_notice.deliver_at END
            WHERE id = p_id RETURNING * INTO v_notice;
        END IF;
    END IF;
    RETURN queue_updates_notice_json(v_notice);
END
$$;

-- Feature 013 keeps its retry contract for support notices. Queue notices have
-- a separate consent and acknowledgment protocol owned by this revision.
ALTER FUNCTION support_gov_process_notification_retry(uuid, jsonb, text)
    RENAME TO queue_updates_support_retry_original;

CREATE FUNCTION support_gov_process_notification_retry(p_notification_id uuid, p_body jsonb, p_request text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    PERFORM support_gov_resolve_actor();
    IF EXISTS (SELECT FROM notifications WHERE id = p_notification_id AND queue_purpose IS NOT NULL) THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    RETURN queue_updates_support_retry_original(p_notification_id, p_body, p_request);
END
$$;
