-- Guarded downgrade for Feature 009 (only permitted when all booking tables are empty).

CREATE OR REPLACE FUNCTION schedule_public_slots(p_clinic uuid,p_branch uuid,p_service uuid,p_start date,p_end date)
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

CREATE OR REPLACE FUNCTION schedule_live_next_times(p_services uuid[],p_start date,p_end date)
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

DROP FUNCTION
    booking_lookup_operation(uuid, uuid, text, text, text),
    booking_patient_read(uuid, text),
    booking_read(uuid, uuid, uuid, text),
    booking_reschedule_commit_successor(uuid, uuid, uuid, jsonb, jsonb, text),
    booking_reschedule_retire(uuid, uuid, uuid, jsonb, text),
    booking_cancel(uuid, uuid, uuid, jsonb, text),
    booking_confirm_hold(uuid, uuid, uuid, jsonb, text),
    booking_create_or_hold(uuid, uuid, text, jsonb, text),
    booking_register_clinic_patient(uuid, uuid, jsonb, text),
    booking_idempotency_replay(uuid, uuid, text, text, text),
    booking_terms_match(jsonb, jsonb),
    booking_format_receipt(appointments),
    booking_permitted_actions(appointments),
    booking_slot_terms(uuid, uuid, uuid),
    booking_expire_stale_holds(uuid, uuid, boolean, text),
    booking_resolve_session(),
    booking_staff_can_access_doctor(uuid, uuid, uuid, uuid),
    booking_staff_is_broad_manager_or_desk(uuid, uuid, uuid),
    booking_staff_is_branch_member(uuid, uuid, uuid),
    booking_record_denial(text, text, text),
    booking_audit_allow(uuid, uuid, uuid, text, text, uuid, text),
    booking_next_reference();

DROP TABLE outbox_events, idempotency_keys, appointment_history, appointments, clinic_patients;

ALTER TABLE appointment_slots DROP CONSTRAINT booking_slot_scope_key;
ALTER TABLE pricing DROP CONSTRAINT booking_pricing_scope_key;

DELETE FROM role_permissions WHERE permission_id IN (
    SELECT id FROM permissions WHERE code IN ('booking.manage', 'clinic_patient.register')
);
DELETE FROM permissions WHERE code IN ('booking.manage', 'clinic_patient.register');

CREATE OR REPLACE FUNCTION workplace_seed_role_permissions() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
BEGIN
    INSERT INTO role_permissions (role_id, permission_id, valid_from)
    SELECT NEW.id, p.id, statement_timestamp()
    FROM permissions p
    WHERE (NEW.code IN ('clinic_owner', 'clinic_manager') AND p.code IN ('team.manage', 'directory.manage'))
       OR (NEW.code = 'clinic_owner' AND p.code = 'team.elevated')
       OR (NEW.code = 'platform_super_admin' AND p.code IN ('platform.accounts.read', 'directory.verify', 'directory.suspend'));
    RETURN NEW;
END
$$;

ALTER TABLE permissions DROP CONSTRAINT ck_permissions_scoped_operation;
ALTER TABLE permissions ADD CONSTRAINT ck_permissions_scoped_operation CHECK (
    (scope = 'clinic' AND code IN ('roster.read', 'team.manage', 'team.elevated', 'directory.manage'))
    OR (scope = 'platform' AND code IN ('platform.accounts.read', 'directory.verify', 'directory.suspend'))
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
        'directory_continuity_read', 'directory_preview_read'
    )
);

ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
    resource_type IN (
        'assignment', 'directory', 'roster',
        'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated'
    )
);
