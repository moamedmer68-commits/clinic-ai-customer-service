ALTER TABLE doctor_branches ADD CONSTRAINT schedule_assignment_scope_key UNIQUE (clinic_id, branch_id, id);
ALTER TABLE doctor_branches ADD CONSTRAINT schedule_assignment_doctor_key UNIQUE (clinic_id, branch_id, id, doctor_id);
ALTER TABLE services ADD CONSTRAINT schedule_service_scope_key UNIQUE (clinic_id, branch_id, doctor_branch_id, id);

CREATE TABLE schedule_versions (
    clinic_id uuid NOT NULL,
    branch_id uuid PRIMARY KEY,
    revision integer NOT NULL CHECK (revision > 0),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE TABLE working_hours (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    doctor_branch_id uuid NOT NULL,
    weekday integer NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    opens time NOT NULL,
    closes time NOT NULL CHECK (opens <> closes),
    valid_from date NOT NULL,
    valid_until date CHECK (valid_until > valid_from),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (clinic_id, branch_id, doctor_branch_id) REFERENCES doctor_branches (clinic_id, branch_id, id),
    UNIQUE (doctor_branch_id, weekday, opens, valid_from)
);

CREATE TABLE schedule_exceptions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    doctor_branch_id uuid,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
    kind text NOT NULL CHECK (kind IN ('emergency','closure','extra_hours')),
    reason_code text NOT NULL CHECK (reason_code ~ '^[a-z][a-z0-9_]{1,63}$'),
    created_by uuid NOT NULL REFERENCES users (id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    reopened_at timestamptz,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, doctor_branch_id) REFERENCES doctor_branches (clinic_id, branch_id, id),
    UNIQUE (clinic_id, branch_id, id)
);
CREATE INDEX schedule_exceptions_branch_time ON schedule_exceptions (branch_id, starts_at);

CREATE TABLE appointment_slots (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    doctor_id uuid NOT NULL,
    doctor_branch_id uuid NOT NULL,
    service_id uuid NOT NULL,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL,
    busy_from timestamptz NOT NULL,
    busy_until timestamptz NOT NULL,
    tz text NOT NULL CHECK (tz = 'Africa/Cairo'),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','withdrawn','elapsed')),
    schedule_revision integer NOT NULL CHECK (schedule_revision > 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (busy_from <= starts_at AND starts_at < ends_at AND ends_at <= busy_until),
    FOREIGN KEY (clinic_id, branch_id, doctor_branch_id, doctor_id) REFERENCES doctor_branches (clinic_id, branch_id, id, doctor_id),
    FOREIGN KEY (clinic_id, branch_id, doctor_branch_id, service_id) REFERENCES services (clinic_id, branch_id, doctor_branch_id, id),
    UNIQUE (service_id, starts_at, schedule_revision),
    EXCLUDE USING gist (
        doctor_id WITH =, branch_id WITH <>, tstzrange(busy_from, busy_until, '[)') WITH &&
    ) WHERE (status = 'open')
);
CREATE UNIQUE INDEX schedule_slot_open_start ON appointment_slots (service_id, starts_at) WHERE status = 'open';
CREATE INDEX schedule_slots_by_branch ON appointment_slots (branch_id, status, starts_at);

-- Synthetic continuity bridge. No appointment writer or patient records belong to SCH.
CREATE TABLE schedule_fixture_commitments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    assignment_id uuid NOT NULL,
    busy_from timestamptz NOT NULL,
    busy_until timestamptz NOT NULL CHECK (busy_until > busy_from),
    status text NOT NULL CHECK (status IN ('held','confirmed','checked_in','in_service','resolved')),
    FOREIGN KEY (clinic_id, branch_id, assignment_id) REFERENCES doctor_branches (clinic_id, branch_id, id),
    UNIQUE (clinic_id, branch_id, id)
);

CREATE TABLE schedule_closure_cases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    exception_id uuid NOT NULL,
    visit_ref uuid NOT NULL,
    visit_status text NOT NULL,
    owner_id uuid NOT NULL REFERENCES users (id),
    required_action text NOT NULL CHECK (required_action IN ('review_hold','contact_patient','staff_assistance','continue_care')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (clinic_id, branch_id, exception_id) REFERENCES schedule_exceptions (clinic_id, branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, visit_ref) REFERENCES schedule_fixture_commitments (clinic_id, branch_id, id),
    UNIQUE (exception_id, visit_ref)
);

CREATE TABLE schedule_previews (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid NOT NULL REFERENCES users (id),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    revision integer NOT NULL,
    intent jsonb NOT NULL,
    impact jsonb NOT NULL,
    expires_at timestamptz NOT NULL,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE TABLE schedule_outbox (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind = 'schedule.closure.follow_up'),
    aggregate_id uuid NOT NULL REFERENCES schedule_closure_cases (id),
    aggregate_version integer NOT NULL CHECK (aggregate_version > 0),
    event_key text NOT NULL,
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'ready' CHECK (status IN ('ready','leased','published','dead')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    lease_until timestamptz,
    lease_owner uuid,
    schema_revision integer NOT NULL DEFAULT 1,
    request_id text NOT NULL,
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    UNIQUE (clinic_id, event_key)
);
CREATE INDEX schedule_outbox_available ON schedule_outbox(status, available_at);

CREATE TABLE schedule_audit (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid REFERENCES users (id),
    clinic_id uuid,
    branch_id uuid,
    action text NOT NULL CHECK (action IN ('hours_read','hours_write','exceptions_read','preview','close','reopen','slots_read')),
    result text NOT NULL CHECK (result IN ('allow','deny')),
    reason text NOT NULL,
    request_id text NOT NULL,
    at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE FUNCTION schedule_actor(p_clinic uuid, p_branch uuid, p_assignment uuid, p_lock boolean, p_calendar boolean)
RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog,@schema@,pg_temp AS $$
DECLARE
    actor uuid;
    manager boolean;
    own_assignment boolean;
    roster boolean;
    lock_doctor uuid;
BEGIN
    SELECT i.actor_id INTO actor FROM account_session_identity() i
    JOIN sessions s ON s.id=i.session_id AND s.expires_at > clock_timestamp()
    JOIN users u ON u.id=i.actor_id AND u.status='active'
    WHERE i.audience='staff'
      AND (u.legacy_review_status IS NULL OR u.legacy_review_status='approved');
    IF actor IS NULL THEN RAISE EXCEPTION 'unauthorized'; END IF;

    IF p_lock THEN
        -- A clinic-scoped owner/doctor check precedes acquiring any resource lock.
        PERFORM schedule_actor(p_clinic,p_branch,p_assignment,false,p_calendar);
        PERFORM FROM branches b WHERE (b.clinic_id,b.id)=(p_clinic,p_branch) FOR UPDATE;
        FOR lock_doctor IN
            SELECT DISTINCT a.doctor_id FROM doctor_branches a
            WHERE (a.clinic_id,a.branch_id)=(p_clinic,p_branch)
              AND (p_assignment IS NULL OR a.id=p_assignment)
            ORDER BY a.doctor_id
        LOOP
            PERFORM pg_advisory_xact_lock(hashtextextended(lock_doctor::text, 805));
        END LOOP;
    END IF;

    IF NOT EXISTS (
        SELECT FROM branches b JOIN clinics c ON c.id=b.clinic_id AND c.status='active'
        WHERE (b.clinic_id,b.id)=(p_clinic,p_branch) AND b.status='active' AND b.tz='Africa/Cairo'
    ) THEN RAISE EXCEPTION 'not_found'; END IF;

    manager := workplace_has_permission(actor,p_clinic,p_branch,'directory.manage');
    roster := p_calendar AND workplace_has_permission(actor,p_clinic,p_branch,'roster.read') AND EXISTS (
        SELECT FROM user_roles g JOIN roles r ON r.id=g.role_id AND r.code='receptionist' AND r.enabled
        JOIN clinic_memberships m ON (m.clinic_id,m.user_id,m.id)=(g.clinic_id,g.user_id,g.membership_id) AND m.status='active'
        WHERE (g.clinic_id,g.branch_id,g.user_id)=(p_clinic,p_branch,actor) AND g.revoked_at IS NULL
    );
    SELECT EXISTS (
        SELECT FROM doctor_branches a
        JOIN clinic_memberships m ON (m.clinic_id,m.user_id,m.id)=(a.clinic_id,a.user_id,a.membership_id)
          AND m.status='active'
        JOIN user_roles g ON (g.clinic_id,g.user_id,g.membership_id,g.branch_id)=(a.clinic_id,a.user_id,a.membership_id,a.branch_id)
          AND g.revoked_at IS NULL
        JOIN roles r ON r.id=g.role_id AND r.code='doctor' AND r.scope='clinic' AND r.enabled
        WHERE (a.clinic_id,a.branch_id,a.user_id)=(p_clinic,p_branch,actor)
          AND a.status='active' AND (a.active_until IS NULL OR a.active_until > (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date)
          AND (p_assignment IS NULL OR a.id=p_assignment)
    ) INTO own_assignment;
    IF NOT (manager OR own_assignment OR roster) THEN RAISE EXCEPTION 'not_found'; END IF;
    IF p_assignment IS NOT NULL AND NOT EXISTS (
        SELECT FROM doctor_branches a WHERE (a.clinic_id,a.branch_id,a.id)=(p_clinic,p_branch,p_assignment)
    ) THEN RAISE EXCEPTION 'not_found'; END IF;
    RETURN actor;
END
$$;

CREATE FUNCTION schedule_impact(p_clinic uuid,p_branch uuid,p_assignment uuid,p_period tstzrange)
RETURNS jsonb LANGUAGE sql SET search_path=pg_catalog,@schema@,pg_temp AS $$
    SELECT coalesce(jsonb_agg(jsonb_build_object('id',f.id,'status',f.status) ORDER BY f.id),'[]'::jsonb)
    FROM schedule_fixture_commitments f
    WHERE (f.clinic_id,f.branch_id)=(p_clinic,p_branch)
      AND (p_assignment IS NULL OR f.assignment_id=p_assignment)
      AND f.status IN ('held','confirmed','checked_in','in_service')
      AND tstzrange(f.busy_from,f.busy_until,'[)') && p_period
$$;

CREATE FUNCTION schedule_cases(p_exception uuid)
RETURNS jsonb LANGUAGE sql SET search_path=pg_catalog,@schema@,pg_temp AS $$
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id',c.id,'owner_id',c.owner_id,'visit_status',c.visit_status,'required_action',c.required_action
    ) ORDER BY c.created_at,c.id),'[]'::jsonb)
    FROM schedule_closure_cases c WHERE c.exception_id=p_exception
$$;

CREATE FUNCTION schedule_audit_allow(p_actor uuid,p_clinic uuid,p_branch uuid,p_action text,p_request text)
RETURNS void LANGUAGE sql SET search_path=pg_catalog,@schema@,pg_temp AS $$
    INSERT INTO schedule_audit(actor_id,clinic_id,branch_id,action,result,reason,request_id)
    VALUES (p_actor,p_clinic,p_branch,p_action,'allow','authorized',p_request)
$$;

CREATE FUNCTION schedule_rules_conflict(p_assignment uuid,p_rules jsonb)
RETURNS boolean LANGUAGE sql SET search_path=pg_catalog,@schema@,pg_temp AS $$
    WITH origin AS (
        SELECT doctor_id,branch_id,active_from,active_until FROM doctor_branches WHERE id=p_assignment
    ), rules AS (
        SELECT true AS local,r.weekday,r.opens,r.closes,r.valid_from,r.valid_until,a.active_from,a.active_until
        FROM jsonb_to_recordset(p_rules) r(weekday int,opens time,closes time,valid_from date,valid_until date)
        CROSS JOIN origin a
        UNION ALL
        SELECT false,w.weekday,w.opens,w.closes,w.valid_from,w.valid_until,a.active_from,a.active_until
        FROM origin o JOIN doctor_branches a ON a.doctor_id=o.doctor_id AND a.branch_id<>o.branch_id AND a.status='active'
        JOIN working_hours w ON w.doctor_branch_id=a.id
    ), periods AS (
        SELECT local,weekday,opens,CASE WHEN closes<opens THEN '24:00'::time ELSE closes END AS closes,
            greatest(valid_from,active_from) AS first_date,least(valid_until,active_until) AS last_date
        FROM rules
        UNION ALL
        SELECT local,weekday%7+1,'00:00'::time,closes,greatest(valid_from+1,active_from),least(valid_until+1,active_until)
        FROM rules WHERE closes<opens AND closes>'00:00'::time
    )
    SELECT EXISTS (
        SELECT FROM periods p JOIN periods f ON p.local AND NOT f.local AND p.weekday=f.weekday
          AND p.opens<f.closes AND f.opens<p.closes
        CROSS JOIN LATERAL (SELECT greatest(p.first_date,f.first_date) AS first_day) d
        WHERE d.first_day+((p.weekday-extract(isodow FROM d.first_day)::int+7)%7) <
            coalesce(least(p.last_date,f.last_date),'infinity'::date)
    )
$$;

CREATE FUNCTION schedule_record_denial(p_action text,p_reason text,p_request text)
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,@schema@,pg_temp AS $$
    INSERT INTO schedule_audit(actor_id,action,result,reason,request_id)
    VALUES ((SELECT actor_id FROM account_session_identity()),p_action,'deny',p_reason,p_request)
$$;

CREATE FUNCTION schedule_context(p_clinic uuid,p_branch uuid,p_assignment uuid,p_action text,p_input jsonb,p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,@schema@,pg_temp AS $$
DECLARE
    actor uuid;
    revision integer;
    manager boolean;
    preview_id uuid;
    impact jsonb;
    counts jsonb;
    branch_label jsonb;
    assignments jsonb;
    exceptions jsonb;
    replay jsonb;
    receptionist boolean;
    conflict boolean := false;
BEGIN
    IF p_action NOT IN ('hours_read','hours_write','exceptions_read','preview','close','reopen') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    actor := schedule_actor(p_clinic,p_branch,p_assignment,p_action IN ('hours_write','preview','close','reopen'),p_action='hours_read');
    manager := workplace_has_permission(actor,p_clinic,p_branch,'directory.manage');
    receptionist := p_action='hours_read' AND workplace_has_permission(actor,p_clinic,p_branch,'roster.read') AND EXISTS (
        SELECT FROM user_roles g JOIN roles r ON r.id=g.role_id AND r.code='receptionist' AND r.enabled
        JOIN clinic_memberships m ON (m.clinic_id,m.user_id,m.id)=(g.clinic_id,g.user_id,g.membership_id) AND m.status='active'
        WHERE (g.clinic_id,g.branch_id,g.user_id)=(p_clinic,p_branch,actor) AND g.revoked_at IS NULL
    );
    IF p_action IN ('preview','close','reopen') AND p_assignment IS NULL AND NOT manager THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    SELECT coalesce(v.revision,1), jsonb_build_object('ar',b.name_ar,'en',b.name_en)
      INTO revision, branch_label
      FROM branches b LEFT JOIN schedule_versions v ON v.branch_id=b.id
      WHERE (b.clinic_id,b.id)=(p_clinic,p_branch);

    IF p_action IN ('hours_write','close','reopen') THEN
        replay := directory_receipt_get(actor,p_branch,'schedule_'||p_action,p_input);
        IF replay IS NOT NULL THEN
            PERFORM schedule_audit_allow(actor,p_clinic,p_branch,p_action,p_request);
            RETURN jsonb_build_object('replay',replay);
        END IF;
        IF revision IS DISTINCT FROM (p_input->>'revision')::int THEN RAISE EXCEPTION 'stale_revision'; END IF;
    END IF;

    IF p_action='preview' THEN
        impact := CASE WHEN p_input->>'kind'='extra_hours' THEN '[]'::jsonb ELSE schedule_impact(p_clinic,p_branch,p_assignment,
            tstzrange((p_input->>'starts_at')::timestamptz,(p_input->>'ends_at')::timestamptz,'[)')) END;
        IF p_input->>'kind'='extra_hours' THEN
            SELECT EXISTS (
                SELECT FROM doctor_branches a JOIN appointment_slots s ON s.doctor_id=a.doctor_id AND s.branch_id<>p_branch
                WHERE (a.clinic_id,a.branch_id)=(p_clinic,p_branch) AND (p_assignment IS NULL OR a.id=p_assignment)
                  AND a.status='active' AND s.status='open'
                  AND tstzrange(s.busy_from,s.busy_until,'[)') &&
                      tstzrange((p_input->>'starts_at')::timestamptz,(p_input->>'ends_at')::timestamptz,'[)')
            ) INTO conflict;
        END IF;
        SELECT coalesce(jsonb_object_agg(status,total),'{}'::jsonb) INTO counts
        FROM (SELECT item->>'status' AS status,count(*) AS total FROM jsonb_array_elements(impact) item GROUP BY 1) grouped;
        DELETE FROM schedule_previews WHERE branch_id=p_branch AND actor_id=actor AND expires_at<=clock_timestamp();
        INSERT INTO schedule_previews(actor_id,clinic_id,branch_id,revision,intent,impact,expires_at)
        VALUES (actor,p_clinic,p_branch,revision,p_input,impact,clock_timestamp()+interval '5 minutes')
        RETURNING id INTO preview_id;
        PERFORM schedule_audit_allow(actor,p_clinic,p_branch,p_action,p_request);
        RETURN jsonb_build_object('preview_id',preview_id,'affected_count',jsonb_array_length(impact),'revision',revision,
            'counts',counts,'unavailable',conflict);
    END IF;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id',e.id,'assignment_id',e.doctor_branch_id,'kind',e.kind,'starts_at',e.starts_at,'ends_at',e.ends_at,
        'reason_code',e.reason_code,'reopened_at',e.reopened_at,
        'cases',CASE WHEN manager OR e.doctor_branch_id IS NOT NULL THEN schedule_cases(e.id) ELSE '[]'::jsonb END,
        'notification_status',CASE WHEN e.kind IN ('emergency','closure') THEN 'pending' END
    ) ORDER BY e.created_at DESC,e.id),'[]'::jsonb) INTO exceptions
    FROM schedule_exceptions e
    WHERE (e.clinic_id,e.branch_id)=(p_clinic,p_branch)
      AND (manager OR e.doctor_branch_id IN (SELECT a.id FROM doctor_branches a WHERE a.user_id=actor AND a.branch_id=p_branch));

    IF p_action='exceptions_read' THEN
        PERFORM schedule_audit_allow(actor,p_clinic,p_branch,p_action,p_request);
        RETURN jsonb_build_object('revision',revision,'items',exceptions);
    END IF;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id',a.id,'doctor_id',a.doctor_id,'labels',jsonb_build_object('ar',d.name_ar,'en',d.name_en),
        'active_from',a.active_from,'active_until',a.active_until,
        'rules',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'weekday',w.weekday,'opens',w.opens,'closes',w.closes,'valid_from',w.valid_from,'valid_until',w.valid_until
        ) ORDER BY w.weekday,w.opens,w.valid_from) FROM working_hours w WHERE w.doctor_branch_id=a.id AND (manager OR NOT receptionist)),'[]'::jsonb),
        'exceptions',CASE WHEN p_action='hours_read' THEN '[]'::jsonb ELSE coalesce((
            SELECT jsonb_agg(jsonb_build_object('id',e.id,'kind',e.kind,'starts_at',e.starts_at,'ends_at',e.ends_at))
            FROM schedule_exceptions e WHERE e.branch_id=p_branch AND e.reopened_at IS NULL
              AND (e.doctor_branch_id IS NULL OR e.doctor_branch_id=a.id)
              AND e.ends_at>clock_timestamp()
        ),'[]'::jsonb) END,
        'services',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'id',s.id,'labels',s.labels,'minutes',s.minutes,'buffer_before',s.buffer_before,'buffer_after',s.buffer_after,
            'window_start',s.window_start,'window_end',s.window_end
        ) ORDER BY s.id) FROM services s JOIN consultation_types ct ON ct.id=s.consultation_type_id AND ct.active AND ct.channel='in_person'
        WHERE s.doctor_branch_id=a.id AND s.active AND (s.clinic_id,s.branch_id)=(p_clinic,p_branch)),'[]'::jsonb)
    ) ORDER BY d.name_en,a.id),'[]'::jsonb) INTO assignments
    FROM doctor_branches a JOIN doctors d ON d.id=a.doctor_id AND d.status='verified'
    WHERE (a.clinic_id,a.branch_id)=(p_clinic,p_branch) AND a.status='active'
      AND (p_assignment IS NULL OR a.id=p_assignment)
      AND (manager OR a.user_id=actor OR receptionist);
    IF p_action='hours_read' THEN
        PERFORM schedule_audit_allow(actor,p_clinic,p_branch,p_action,p_request);
    END IF;
    RETURN jsonb_build_object('revision',revision,'zone','Africa/Cairo','branch_labels',branch_label,
        'assignments',assignments,'exceptions',exceptions);
END
$$;

CREATE FUNCTION schedule_commit(p_clinic uuid,p_branch uuid,p_assignment uuid,p_action text,p_input jsonb,p_offers jsonb,p_request text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,@schema@,pg_temp AS $$
DECLARE
    context jsonb;
    preview schedule_previews%ROWTYPE;
    actor uuid;
    revision integer;
    exception_id uuid;
    affected jsonb;
    outcome jsonb;
    offer_count integer;
    scope_ids uuid[];
BEGIN
    IF p_action NOT IN ('hours_write','close','reopen') THEN RAISE EXCEPTION 'validation_error'; END IF;
    context := schedule_context(p_clinic,p_branch,p_assignment,p_action,p_input,p_request);
    IF context ? 'replay' THEN RETURN context->'replay'; END IF;
    actor := schedule_actor(p_clinic,p_branch,p_assignment,false,false);
    revision := (context->>'revision')::int+1;
    SELECT array_agg((item->>'id')::uuid) INTO scope_ids FROM jsonb_array_elements(context->'assignments') item;

    IF p_action='hours_write' THEN
        IF p_assignment IS NULL OR scope_ids IS NULL THEN RAISE EXCEPTION 'not_found'; END IF;
        IF schedule_rules_conflict(p_assignment,p_input->'rules') THEN RAISE EXCEPTION 'conflict'; END IF;
        DELETE FROM working_hours WHERE doctor_branch_id=p_assignment;
        INSERT INTO working_hours(clinic_id,branch_id,doctor_branch_id,weekday,opens,closes,valid_from,valid_until)
        SELECT p_clinic,p_branch,p_assignment,r.weekday,r.opens,r.closes,r.valid_from,r.valid_until
        FROM jsonb_to_recordset(p_input->'rules') r(weekday int,opens time,closes time,valid_from date,valid_until date);
    ELSIF p_action='close' THEN
        SELECT * INTO preview FROM schedule_previews
        WHERE id=(p_input->>'preview_id')::uuid AND actor_id=actor AND (clinic_id,branch_id)=(p_clinic,p_branch);
        IF NOT FOUND OR preview.expires_at<=clock_timestamp() THEN RAISE EXCEPTION 'expired'; END IF;
        IF preview.revision<>revision-1 OR preview.intent<>p_input-ARRAY['preview_id','revision','idempotency_key'] THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        affected := CASE WHEN p_input->>'kind'='extra_hours' THEN '[]'::jsonb ELSE
            schedule_impact(p_clinic,p_branch,p_assignment,tstzrange((p_input->>'starts_at')::timestamptz,
                                                                   (p_input->>'ends_at')::timestamptz,'[)')) END;
        IF affected<>preview.impact THEN RAISE EXCEPTION 'conflict'; END IF;
        INSERT INTO schedule_exceptions(clinic_id,branch_id,doctor_branch_id,starts_at,ends_at,kind,reason_code,created_by)
        VALUES (p_clinic,p_branch,p_assignment,(p_input->>'starts_at')::timestamptz,(p_input->>'ends_at')::timestamptz,
                p_input->>'kind',p_input->>'reason_code',actor) RETURNING id INTO exception_id;
        WITH cases AS (
            INSERT INTO schedule_closure_cases (clinic_id,branch_id,exception_id,visit_ref,visit_status,owner_id,required_action)
            SELECT p_clinic,p_branch,exception_id,(a->>'id')::uuid,a->>'status',actor,
                CASE a->>'status'
                    WHEN 'held' THEN 'review_hold'
                    WHEN 'confirmed' THEN 'contact_patient'
                    WHEN 'checked_in' THEN 'staff_assistance'
                    WHEN 'in_service' THEN 'continue_care'
                END
            FROM jsonb_array_elements(affected) a RETURNING id
        )
        INSERT INTO schedule_outbox(clinic_id,branch_id,kind,aggregate_id,aggregate_version,event_key,payload,request_id)
        SELECT p_clinic,p_branch,'schedule.closure.follow_up',id,1,'closure_case:'||id,jsonb_build_object('case_id',id),p_request FROM cases;
        DELETE FROM schedule_previews WHERE id=preview.id;
    ELSE
        UPDATE schedule_exceptions e SET reopened_at=clock_timestamp()
        WHERE (e.clinic_id,e.branch_id,e.id)=(p_clinic,p_branch,(p_input->>'exception_id')::uuid)
          AND e.doctor_branch_id IS NOT DISTINCT FROM p_assignment AND e.reopened_at IS NULL
          AND e.kind IN ('closure','emergency')
        RETURNING id INTO exception_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'not_found'; END IF;
    END IF;

    INSERT INTO schedule_versions VALUES (p_clinic,p_branch,revision)
        ON CONFLICT (branch_id) DO UPDATE SET revision=EXCLUDED.revision;
    UPDATE appointment_slots s SET status=CASE WHEN s.ends_at<=clock_timestamp() THEN 'elapsed' ELSE 'withdrawn' END
    WHERE s.branch_id=p_branch AND s.status='open' AND s.doctor_branch_id=ANY(scope_ids);

    INSERT INTO appointment_slots(clinic_id,branch_id,doctor_id,doctor_branch_id,service_id,starts_at,ends_at,busy_from,busy_until,tz,schedule_revision)
    SELECT p_clinic,p_branch,a.doctor_id,a.id,s.id,o.starts_at,o.ends_at,o.busy_from,o.busy_until,'Africa/Cairo',revision
    FROM jsonb_to_recordset(p_offers) o(service_id uuid,starts_at timestamptz,ends_at timestamptz,busy_from timestamptz,busy_until timestamptz)
    JOIN services s ON (s.clinic_id,s.branch_id,s.id)=(p_clinic,p_branch,o.service_id) AND s.active
    JOIN doctor_branches a ON (a.clinic_id,a.branch_id,a.id)=(p_clinic,p_branch,s.doctor_branch_id)
      AND a.id=ANY(scope_ids) AND a.status='active'
    WHERE o.starts_at>clock_timestamp()
      AND (o.starts_at AT TIME ZONE 'Africa/Cairo')::date < (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date+60
      AND o.ends_at=o.starts_at+make_interval(mins=>s.minutes)
      AND o.busy_from=o.starts_at-make_interval(mins=>s.buffer_before)
      AND o.busy_until=o.ends_at+make_interval(mins=>s.buffer_after)
      AND NOT EXISTS (
        SELECT FROM schedule_fixture_commitments f JOIN doctor_branches fa ON fa.id=f.assignment_id
        WHERE fa.doctor_id=a.doctor_id AND f.status IN ('held','confirmed','checked_in','in_service')
          AND tstzrange(f.busy_from,f.busy_until,'[)') && tstzrange(o.busy_from,o.busy_until,'[)')
      );
    GET DIAGNOSTICS offer_count=ROW_COUNT;

    outcome := jsonb_build_object('revision',revision,'published_count',offer_count);
    IF exception_id IS NOT NULL THEN
        SELECT outcome||jsonb_build_object('id',e.id,'assignment_id',e.doctor_branch_id,'kind',e.kind,
            'starts_at',e.starts_at,'ends_at',e.ends_at,'reason_code',e.reason_code,'reopened_at',e.reopened_at,
            'cases',schedule_cases(e.id),'notification_status','pending')
        INTO outcome FROM schedule_exceptions e WHERE e.id=exception_id;
    END IF;
    PERFORM directory_receipt_save(actor,p_branch,'schedule_'||p_action,p_input,outcome);
    PERFORM schedule_audit_allow(actor,p_clinic,p_branch,p_action,p_request);
    RETURN outcome;
END
$$;

CREATE FUNCTION schedule_public_slots(p_clinic uuid,p_branch uuid,p_service uuid,p_start date,p_end date)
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
      );
    RETURN jsonb_build_object('items',offers,'branch_labels',branch->'labels','service_labels',service->'labels','doctor_labels',doctor_labels);
END
$$;

CREATE FUNCTION schedule_live_next_times(p_services uuid[],p_start date,p_end date)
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
    schedule_actor(uuid,uuid,uuid,boolean,boolean),schedule_impact(uuid,uuid,uuid,tstzrange),schedule_cases(uuid),
    schedule_rules_conflict(uuid,jsonb),
    schedule_audit_allow(uuid,uuid,uuid,text,text),schedule_record_denial(text,text,text),
    schedule_context(uuid,uuid,uuid,text,jsonb,text),schedule_commit(uuid,uuid,uuid,text,jsonb,jsonb,text),
    schedule_public_slots(uuid,uuid,uuid,date,date),
    schedule_live_next_times(uuid[],date,date) FROM PUBLIC;
