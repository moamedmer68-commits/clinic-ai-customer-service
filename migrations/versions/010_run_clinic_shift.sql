-- Feature 012 (OPS-01): Clinic shift operations, daily queue, invoicing, cash collection,
-- cash expenses and daily drawer reconciliation with independent step-up variance approval.

-- =============================================================================
-- 1. Canonical Feature 012 tables (forced RLS, owner-only direct access)
-- =============================================================================

CREATE TABLE queue_entries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    appointment_id uuid NOT NULL UNIQUE,
    doctor_id uuid NOT NULL REFERENCES doctors (id),
    local_day date NOT NULL,
    number integer NOT NULL CHECK (number > 0),
    status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'called', 'serving', 'done', 'left')),
    called_at timestamptz,
    served_at timestamptz,
    estimated_at timestamptz,
    delay_minutes integer NOT NULL DEFAULT 0 CHECK (delay_minutes >= 0 AND delay_minutes <= 240),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments (clinic_id, branch_id, id),
    UNIQUE (branch_id, doctor_id, local_day, number)
);
CREATE INDEX ix_queue_entries_branch_day_status ON queue_entries (branch_id, local_day, status);

CREATE TABLE invoices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid,
    appointment_id uuid,
    subscription_id uuid,
    number text NOT NULL UNIQUE CHECK (length(btrim(number)) BETWEEN 1 AND 64),
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    currency char(3) NOT NULL DEFAULT 'EGP' CHECK (length(currency) = 3 AND currency = upper(currency)),
    status text NOT NULL DEFAULT 'issued' CHECK (status IN ('issued', 'paid', 'void')),
    issued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    due_at timestamptz NOT NULL,
    CHECK (num_nonnulls(appointment_id, subscription_id) = 1),
    CHECK (appointment_id IS NULL OR branch_id IS NOT NULL),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, appointment_id) REFERENCES appointments (clinic_id, branch_id, id),
    UNIQUE (clinic_id, branch_id, id)
);
CREATE UNIQUE INDEX uq_invoices_active_appointment ON invoices (appointment_id)
    WHERE appointment_id IS NOT NULL AND status <> 'void';
CREATE INDEX ix_invoices_status_due ON invoices (status, due_at);
CREATE INDEX ix_invoices_branch_issued ON invoices (branch_id, issued_at);

CREATE TABLE payments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL REFERENCES clinics (id),
    branch_id uuid NOT NULL,
    invoice_id uuid NOT NULL,
    checkout_id uuid,
    collected_by uuid REFERENCES users (id),
    method text NOT NULL CHECK (method IN ('cash', 'card', 'wallet', 'bank_transfer')),
    provider text NOT NULL CHECK (length(btrim(provider)) BETWEEN 1 AND 64),
    reference text NOT NULL CHECK (length(btrim(reference)) BETWEEN 1 AND 128),
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    currency char(3) NOT NULL CHECK (length(currency) = 3 AND currency = upper(currency)),
    status text NOT NULL CHECK (status IN ('pending', 'authorized', 'captured', 'failed', 'refunded')),
    captured_at timestamptz,
    receipt_no text CHECK (receipt_no IS NULL OR length(btrim(receipt_no)) BETWEEN 1 AND 64),
    refund_of_payment_id uuid REFERENCES payments (id),
    refund_reason text CHECK (refund_reason IS NULL OR length(btrim(refund_reason)) BETWEEN 1 AND 300),
    CHECK (method <> 'cash' OR collected_by IS NOT NULL),
    CHECK (refund_of_payment_id IS NULL OR (status = 'refunded' AND refund_of_payment_id <> id)),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    FOREIGN KEY (clinic_id, branch_id, invoice_id) REFERENCES invoices (clinic_id, branch_id, id),
    UNIQUE (provider, reference)
);
CREATE UNIQUE INDEX uq_payments_receipt_no ON payments (receipt_no) WHERE receipt_no IS NOT NULL;
CREATE INDEX ix_payments_invoice_status ON payments (invoice_id, status);
CREATE INDEX ix_payments_captured_at ON payments (captured_at);
CREATE INDEX ix_payments_refund_of ON payments (refund_of_payment_id) WHERE refund_of_payment_id IS NOT NULL;

CREATE TABLE cash_expenses (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    local_day date NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    currency char(3) NOT NULL DEFAULT 'EGP' CHECK (length(currency) = 3 AND currency = upper(currency)),
    category text NOT NULL CHECK (length(btrim(category)) BETWEEN 1 AND 64),
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 300),
    recorded_by uuid NOT NULL REFERENCES users (id),
    status text NOT NULL DEFAULT 'posted' CHECK (status IN ('posted', 'void')),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);
CREATE INDEX ix_cash_expenses_branch_day ON cash_expenses (branch_id, local_day, status);

CREATE TABLE reconciliations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    local_day date NOT NULL,
    closed_by uuid NOT NULL REFERENCES users (id),
    expected_minor bigint NOT NULL,
    actual_minor bigint NOT NULL CHECK (actual_minor >= 0),
    variance_minor bigint NOT NULL,
    currency char(3) NOT NULL DEFAULT 'EGP' CHECK (length(currency) = 3 AND currency = upper(currency)),
    status text NOT NULL CHECK (status IN ('interim', 'pending_approval', 'closed')),
    reason text CHECK (reason IS NULL OR length(btrim(reason)) BETWEEN 1 AND 500),
    approved_by uuid REFERENCES users (id),
    approved_at timestamptz,
    approval_reason text CHECK (approval_reason IS NULL OR length(btrim(approval_reason)) BETWEEN 1 AND 500),
    CHECK (variance_minor = actual_minor - expected_minor),
    CHECK (variance_minor = 0 OR reason IS NOT NULL),
    CHECK ((approved_by IS NULL) = (approved_at IS NULL)),
    CHECK (approved_by IS NULL OR approved_by <> closed_by),
    CHECK (status <> 'closed' OR variance_minor = 0 OR approved_by IS NOT NULL),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
    UNIQUE (branch_id, local_day, currency)
);
CREATE INDEX ix_reconciliations_status_day ON reconciliations (status, local_day);

-- =============================================================================
-- 2. Collision-free shared CHECK constraints (008 + optional 011 + 012)
-- =============================================================================

DO $$
DECLARE
    v_has_privacy boolean := (
        to_regclass('@schema@.privacy_requests') IS NOT NULL
        OR to_regclass('privacy_requests') IS NOT NULL
    );
BEGIN
    ALTER TABLE idempotency_keys DROP CONSTRAINT idempotency_keys_operation_check;
    IF v_has_privacy THEN
        ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
            operation IN (
                'booking_create', 'booking_hold', 'booking_confirm',
                'booking_cancel', 'booking_reschedule', 'booking_patient_register',
                'support_ticket_create', 'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_export_reissue',
                'shift_checkin', 'shift_transition', 'shift_queue_call',
                'shift_invoice_create', 'shift_cash_collect', 'shift_cash_refund',
                'shift_cash_expense', 'shift_close_submit', 'shift_close_approve'
            )
        );
    ELSE
        ALTER TABLE idempotency_keys ADD CONSTRAINT idempotency_keys_operation_check CHECK (
            operation IN (
                'booking_create', 'booking_hold', 'booking_confirm',
                'booking_cancel', 'booking_reschedule', 'booking_patient_register',
                'support_ticket_create', 'support_ticket_reply', 'support_ticket_close',
                'shift_checkin', 'shift_transition', 'shift_queue_call',
                'shift_invoice_create', 'shift_cash_collect', 'shift_cash_refund',
                'shift_cash_expense', 'shift_close_submit', 'shift_close_approve'
            )
        );
    END IF;

    ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_action;
    IF v_has_privacy THEN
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
                'directory_continuity_read', 'directory_preview_read',
                'booking_create', 'booking_hold', 'booking_confirm', 'booking_cancel',
                'booking_reschedule', 'booking_read', 'booking_lookup',
                'booking_patient_register', 'booking_expire',
                'patient_visits_list', 'support_ticket_create', 'support_ticket_read',
                'support_ticket_reply', 'support_ticket_close',
                'privacy_request_create', 'privacy_request_read', 'privacy_export_download',
                'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct',
                'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release',
                'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay',
                'privacy_audit_read',
                'shift_agenda_read', 'shift_patient_search', 'shift_checkin', 'shift_transition',
                'shift_queue_read', 'shift_queue_call', 'shift_invoice_create', 'shift_cash_collect',
                'shift_receipt_read', 'shift_cash_refund', 'shift_cash_expense', 'shift_close_read',
                'shift_close_submit', 'shift_close_approve'
            )
        );
    ELSE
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
                'directory_continuity_read', 'directory_preview_read',
                'booking_create', 'booking_hold', 'booking_confirm', 'booking_cancel',
                'booking_reschedule', 'booking_read', 'booking_lookup',
                'booking_patient_register', 'booking_expire',
                'patient_visits_list', 'support_ticket_create', 'support_ticket_read',
                'support_ticket_reply', 'support_ticket_close',
                'shift_agenda_read', 'shift_patient_search', 'shift_checkin', 'shift_transition',
                'shift_queue_read', 'shift_queue_call', 'shift_invoice_create', 'shift_cash_collect',
                'shift_receipt_read', 'shift_cash_refund', 'shift_cash_expense', 'shift_close_read',
                'shift_close_submit', 'shift_close_approve'
            )
        );
    END IF;

    ALTER TABLE audit_logs DROP CONSTRAINT ck_audit_logs_resource_type;
    IF v_has_privacy THEN
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket',
                'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone',
                'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense'
            )
        );
    ELSE
        ALTER TABLE audit_logs ADD CONSTRAINT ck_audit_logs_resource_type CHECK (
            resource_type IN (
                'assignment', 'directory', 'roster',
                'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated',
                'appointment', 'clinic_patient', 'operation', 'support_ticket',
                'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense'
            )
        );
    END IF;
END
$$;

-- =============================================================================
-- 3. Internal shift_* helpers
-- =============================================================================

CREATE FUNCTION shift_next_code(p_prefix text) RETURNS text
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT p_prefix || '-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 10))
$$;

CREATE FUNCTION shift_resolve_staff(p_clinic uuid, p_branch uuid)
RETURNS TABLE(
    actor_id uuid,
    actor_name text,
    mfa_at timestamptz,
    roles text[],
    doctor_id uuid,
    can_desk boolean,
    can_doctor boolean,
    can_finance_collect boolean,
    can_close boolean,
    can_provisional_register boolean,
    is_accountant_only boolean
)
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_audience text;
    v_mfa timestamptz;
    v_name text;
    v_roles text[];
    v_doctor uuid;
    v_can_desk boolean;
    v_can_doctor boolean;
    v_can_collect boolean;
    v_can_close boolean;
    v_can_reg boolean;
    v_acc_only boolean;
BEGIN
    SELECT i.actor_id, i.audience, i.mfa_at, u.display_name
    INTO v_actor, v_audience, v_mfa, v_name
    FROM account_session_identity() i
    JOIN sessions s ON s.id = i.session_id AND s.expires_at > clock_timestamp() AND s.revoked_at IS NULL
    JOIN users u ON u.id = i.actor_id AND u.status = 'active'
    WHERE (u.legacy_review_status IS NULL OR u.legacy_review_status = 'approved');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'unauthorized';
    END IF;
    IF v_audience <> 'staff' THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF NOT EXISTS (
        SELECT FROM branches b
        JOIN clinics c ON c.id = b.clinic_id AND c.status = 'active'
        WHERE (b.clinic_id, b.id) = (p_clinic, p_branch) AND b.status = 'active'
    ) THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    SELECT array_agg(DISTINCT r.code ORDER BY r.code) INTO v_roles
    FROM user_roles g
    JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (g.clinic_id, g.user_id, g.membership_id)
      AND m.status = 'active'
    JOIN roles r ON r.id = g.role_id AND r.scope = 'clinic' AND r.enabled
    WHERE g.user_id = v_actor
      AND g.clinic_id = p_clinic
      AND g.revoked_at IS NULL
      AND (g.branch_id = p_branch OR (g.branch_id IS NULL AND r.code = 'clinic_owner'));

    IF v_roles IS NULL OR array_length(v_roles, 1) IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    v_can_desk := v_roles && ARRAY['clinic_owner', 'clinic_manager', 'receptionist'];
    v_can_doctor := 'doctor' = ANY(v_roles);
    v_can_collect := v_roles && ARRAY['clinic_owner', 'clinic_manager', 'receptionist', 'accountant'];
    v_can_close := v_roles && ARRAY['clinic_owner', 'clinic_manager', 'accountant'];
    v_can_reg := workplace_has_permission(v_actor, p_clinic, p_branch, 'clinic_patient.register');
    v_acc_only := ('accountant' = ANY(v_roles)) AND NOT (v_can_desk OR v_can_doctor);

    IF v_can_doctor THEN
        SELECT db.doctor_id INTO v_doctor
        FROM doctor_branches db
        JOIN clinic_memberships m ON (m.clinic_id, m.user_id, m.id) = (db.clinic_id, db.user_id, db.membership_id)
          AND m.status = 'active'
        WHERE db.clinic_id = p_clinic
          AND db.branch_id = p_branch
          AND db.user_id = v_actor
          AND db.status = 'active'
        ORDER BY db.created_at DESC
        LIMIT 1;
    END IF;

    RETURN QUERY SELECT
        v_actor, v_name, v_mfa, v_roles, v_doctor,
        v_can_desk, v_can_doctor, v_can_collect, v_can_close, v_can_reg, v_acc_only;
END
$$;

CREATE FUNCTION shift_permitted_transitions(
    p_appt appointments,
    p_can_desk boolean,
    p_can_doctor boolean,
    p_doctor_id uuid,
    p_now timestamptz
) RETURNS text[]
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_out text[] := ARRAY[]::text[];
    v_is_assigned_doctor boolean := p_can_doctor AND p_doctor_id IS NOT NULL AND p_appt.doctor_id = p_doctor_id;
    v_grace_elapsed boolean := p_now >= p_appt.starts_at + interval '15 minutes';
BEGIN
    IF p_appt.status = 'confirmed' THEN
        IF p_can_desk THEN
            v_out := array_append(v_out, 'checked_in');
            IF v_grace_elapsed THEN
                v_out := array_append(v_out, 'no_show');
            END IF;
            v_out := array_append(v_out, 'cancelled');
        ELSIF v_is_assigned_doctor THEN
            IF v_grace_elapsed THEN
                v_out := array_append(v_out, 'no_show');
            END IF;
            v_out := array_append(v_out, 'cancelled');
        END IF;
    ELSIF p_appt.status = 'checked_in' THEN
        IF v_is_assigned_doctor THEN
            v_out := array_append(v_out, 'in_service');
        END IF;
        IF p_can_desk OR v_is_assigned_doctor THEN
            v_out := array_append(v_out, 'cancelled');
        END IF;
    ELSIF p_appt.status = 'in_service' THEN
        IF v_is_assigned_doctor THEN
            v_out := array_append(v_out, 'completed');
        END IF;
    END IF;
    RETURN v_out;
END
$$;

CREATE FUNCTION shift_format_queue_entry(p_entry queue_entries, p_public boolean)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_doc doctors%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_cp clinic_patients%ROWTYPE;
    v_base jsonb;
BEGIN
    SELECT * INTO v_doc FROM doctors WHERE id = p_entry.doctor_id;
    v_base := jsonb_build_object(
        'id', p_entry.id,
        'version', p_entry.version,
        'doctor_id', p_entry.doctor_id,
        'doctor_labels', jsonb_build_object('ar', v_doc.name_ar, 'en', v_doc.name_en),
        'local_day', to_char(p_entry.local_day, 'YYYY-MM-DD'),
        'number', p_entry.number,
        'display_token', '#' || p_entry.number::text,
        'status', p_entry.status,
        'delay_minutes', p_entry.delay_minutes,
        'called_at', CASE WHEN p_entry.called_at IS NOT NULL
            THEN to_char(p_entry.called_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'served_at', CASE WHEN p_entry.served_at IS NOT NULL
            THEN to_char(p_entry.served_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'estimated_at', CASE WHEN p_entry.estimated_at IS NOT NULL
            THEN to_char(p_entry.estimated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
    );
    IF p_public THEN
        RETURN v_base;
    END IF;
    SELECT * INTO v_appt FROM appointments WHERE id = p_entry.appointment_id;
    SELECT * INTO v_cp FROM clinic_patients WHERE id = v_appt.clinic_patient_id;
    RETURN v_base || jsonb_build_object(
        'appointment_id', p_entry.appointment_id,
        'appointment_status', v_appt.status,
        'appointment_version', v_appt.version,
        'public_reference', v_appt.public_reference,
        'patient_name', v_cp.display_name,
        'local_ref', v_cp.local_ref,
        'starts_at', to_char(v_appt.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

CREATE FUNCTION shift_format_invoice(p_inv invoices)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_appt appointments%ROWTYPE;
    v_cp clinic_patients%ROWTYPE;
    v_doc doctors%ROWTYPE;
    v_captured bigint;
    v_refunded bigint;
    v_payments jsonb;
BEGIN
    SELECT coalesce(sum(p.amount_minor), 0) INTO v_captured
    FROM payments p
    WHERE p.invoice_id = p_inv.id AND p.status = 'captured';

    SELECT coalesce(sum(p.amount_minor), 0) INTO v_refunded
    FROM payments p
    WHERE p.invoice_id = p_inv.id AND p.status = 'refunded' AND p.refund_of_payment_id IS NOT NULL;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', p.id,
        'method', p.method,
        'provider', p.provider,
        'reference', p.reference,
        'amount_minor', p.amount_minor,
        'currency', trim(p.currency),
        'status', p.status,
        'receipt_no', p.receipt_no,
        'collected_by', p.collected_by,
        'collector_name', u.display_name,
        'refund_of_payment_id', p.refund_of_payment_id,
        'refund_reason', p.refund_reason,
        'captured_at', CASE WHEN p.captured_at IS NOT NULL
            THEN to_char(p.captured_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
    ) ORDER BY p.created_at ASC, p.id ASC), '[]'::jsonb)
    INTO v_payments
    FROM payments p
    LEFT JOIN users u ON u.id = p.collected_by
    WHERE p.invoice_id = p_inv.id;

    IF p_inv.appointment_id IS NOT NULL THEN
        SELECT * INTO v_appt FROM appointments WHERE id = p_inv.appointment_id;
        SELECT * INTO v_cp FROM clinic_patients WHERE id = v_appt.clinic_patient_id;
        SELECT * INTO v_doc FROM doctors WHERE id = v_appt.doctor_id;
    END IF;

    RETURN jsonb_build_object(
        'id', p_inv.id,
        'version', p_inv.version,
        'clinic_id', p_inv.clinic_id,
        'branch_id', p_inv.branch_id,
        'appointment_id', p_inv.appointment_id,
        'appointment_reference', v_appt.public_reference,
        'patient_name', v_cp.display_name,
        'local_ref', v_cp.local_ref,
        'doctor_labels', CASE WHEN v_doc.id IS NOT NULL
            THEN jsonb_build_object('ar', v_doc.name_ar, 'en', v_doc.name_en) END,
        'number', p_inv.number,
        'amount_minor', p_inv.amount_minor,
        'captured_minor', v_captured,
        'refunded_minor', v_refunded,
        'net_paid_minor', greatest(0, v_captured - v_refunded),
        'balance_due_minor', greatest(0, p_inv.amount_minor - (v_captured - v_refunded)),
        'currency', trim(p_inv.currency),
        'status', p_inv.status,
        'issued_at', to_char(p_inv.issued_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'due_at', to_char(p_inv.due_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'payments', v_payments
    );
END
$$;

CREATE FUNCTION shift_format_payment_receipt(p_pay payments)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_inv invoices%ROWTYPE;
    v_clinic clinics%ROWTYPE;
    v_branch branches%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_cp clinic_patients%ROWTYPE;
    v_collector users%ROWTYPE;
    v_refunded bigint;
    v_refunds jsonb;
BEGIN
    SELECT * INTO v_inv FROM invoices WHERE id = p_pay.invoice_id;
    SELECT * INTO v_clinic FROM clinics WHERE id = p_pay.clinic_id;
    SELECT * INTO v_branch FROM branches WHERE id = p_pay.branch_id;
    SELECT * INTO v_collector FROM users WHERE id = p_pay.collected_by;
    IF v_inv.appointment_id IS NOT NULL THEN
        SELECT * INTO v_appt FROM appointments WHERE id = v_inv.appointment_id;
        SELECT * INTO v_cp FROM clinic_patients WHERE id = v_appt.clinic_patient_id;
    END IF;

    SELECT coalesce(sum(r.amount_minor), 0) INTO v_refunded
    FROM payments r
    WHERE r.refund_of_payment_id = p_pay.id AND r.status = 'refunded';

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', r.id,
        'amount_minor', r.amount_minor,
        'currency', trim(r.currency),
        'reference', r.reference,
        'reason', r.refund_reason,
        'recorded_by', r.collected_by,
        'recorded_by_name', u.display_name,
        'captured_at', CASE WHEN r.captured_at IS NOT NULL
            THEN to_char(r.captured_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
    ) ORDER BY r.created_at ASC), '[]'::jsonb)
    INTO v_refunds
    FROM payments r
    LEFT JOIN users u ON u.id = r.collected_by
    WHERE r.refund_of_payment_id = p_pay.id;

    RETURN jsonb_build_object(
        'id', p_pay.id,
        'receipt_no', p_pay.receipt_no,
        'invoice_id', v_inv.id,
        'invoice_number', v_inv.number,
        'invoice_status', v_inv.status,
        'invoice_total_minor', v_inv.amount_minor,
        'appointment_id', v_inv.appointment_id,
        'appointment_reference', v_appt.public_reference,
        'patient_name', v_cp.display_name,
        'local_ref', v_cp.local_ref,
        'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
        'branch_labels', jsonb_build_object('ar', v_branch.name_ar, 'en', v_branch.name_en),
        'method', p_pay.method,
        'settlement_channel', CASE WHEN p_pay.method = 'cash' THEN 'branch_cash_drawer' ELSE 'online_settlement' END,
        'provider', p_pay.provider,
        'reference', p_pay.reference,
        'amount_minor', p_pay.amount_minor,
        'currency', trim(p_pay.currency),
        'status', p_pay.status,
        'collected_by', p_pay.collected_by,
        'collector_name', v_collector.display_name,
        'captured_at', CASE WHEN p_pay.captured_at IS NOT NULL
            THEN to_char(p_pay.captured_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'refunded_minor', v_refunded,
        'refundable_minor', CASE WHEN p_pay.status = 'captured' AND p_pay.refund_of_payment_id IS NULL
            THEN greatest(0, p_pay.amount_minor - v_refunded) ELSE 0 END,
        'refunds', v_refunds,
        'reprint_side_effects', false
    );
END
$$;

CREATE FUNCTION shift_drawer_totals(p_branch uuid, p_day date, p_currency text)
RETURNS TABLE(
    captured_cash_minor bigint,
    cash_refunds_minor bigint,
    cash_expenses_minor bigint,
    expected_minor bigint,
    receipt_count integer,
    refund_count integer,
    expense_count integer
)
LANGUAGE sql SET search_path = pg_catalog, @schema@, pg_temp AS $$
    WITH cap AS (
        SELECT coalesce(sum(amount_minor), 0)::bigint AS total, count(*)::integer AS cnt
        FROM payments
        WHERE branch_id = p_branch
          AND method = 'cash'
          AND status = 'captured'
          AND refund_of_payment_id IS NULL
          AND currency = upper(p_currency)
          AND (captured_at AT TIME ZONE 'Africa/Cairo')::date = p_day
    ),
    ref AS (
        SELECT coalesce(sum(amount_minor), 0)::bigint AS total, count(*)::integer AS cnt
        FROM payments
        WHERE branch_id = p_branch
          AND method = 'cash'
          AND status = 'refunded'
          AND refund_of_payment_id IS NOT NULL
          AND currency = upper(p_currency)
          AND (captured_at AT TIME ZONE 'Africa/Cairo')::date = p_day
    ),
    exp AS (
        SELECT coalesce(sum(amount_minor), 0)::bigint AS total, count(*)::integer AS cnt
        FROM cash_expenses
        WHERE branch_id = p_branch
          AND local_day = p_day
          AND currency = upper(p_currency)
          AND status = 'posted'
    )
    SELECT
        cap.total,
        ref.total,
        exp.total,
        cap.total - ref.total - exp.total,
        cap.cnt,
        ref.cnt,
        exp.cnt
    FROM cap, ref, exp
$$;

CREATE FUNCTION shift_format_reconciliation(p_rec reconciliations, p_actor uuid, p_can_close boolean)
RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_closer text;
    v_approver text;
BEGIN
    SELECT display_name INTO v_closer FROM users WHERE id = p_rec.closed_by;
    IF p_rec.approved_by IS NOT NULL THEN
        SELECT display_name INTO v_approver FROM users WHERE id = p_rec.approved_by;
    END IF;
    RETURN jsonb_build_object(
        'id', p_rec.id,
        'version', p_rec.version,
        'clinic_id', p_rec.clinic_id,
        'branch_id', p_rec.branch_id,
        'local_day', to_char(p_rec.local_day, 'YYYY-MM-DD'),
        'currency', trim(p_rec.currency),
        'expected_minor', p_rec.expected_minor,
        'actual_minor', p_rec.actual_minor,
        'variance_minor', p_rec.variance_minor,
        'status', p_rec.status,
        'locked', p_rec.status = 'closed',
        'reason', p_rec.reason,
        'closed_by', p_rec.closed_by,
        'closed_by_name', v_closer,
        'approved_by', p_rec.approved_by,
        'approved_by_name', v_approver,
        'approved_at', CASE WHEN p_rec.approved_at IS NOT NULL
            THEN to_char(p_rec.approved_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END,
        'approval_reason', p_rec.approval_reason,
        'can_approve', p_can_close AND p_rec.status = 'pending_approval' AND p_rec.closed_by <> p_actor,
        'created_at', to_char(p_rec.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'updated_at', to_char(p_rec.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
    );
END
$$;

-- =============================================================================
-- 4. Runtime SECURITY DEFINER operations (granted to runtime role only)
-- =============================================================================

CREATE FUNCTION shift_record_denial(
    p_action text, p_resource_type text, p_reason text, p_request text
) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_actor uuid;
    v_action text := CASE WHEN p_action IN (
        'shift_agenda_read', 'shift_patient_search', 'shift_checkin', 'shift_transition',
        'shift_queue_read', 'shift_queue_call', 'shift_invoice_create', 'shift_cash_collect',
        'shift_receipt_read', 'shift_cash_refund', 'shift_cash_expense', 'shift_close_read',
        'shift_close_submit', 'shift_close_approve'
    ) THEN p_action ELSE 'shift_agenda_read' END;
    v_resource text := CASE WHEN p_resource_type IN (
        'appointment', 'clinic_patient', 'queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense'
    ) THEN p_resource_type ELSE 'appointment' END;
    v_reason text := CASE WHEN p_reason IN (
        'unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable',
        'forbidden', 'conflict', 'expired', 'stale_revision', 'throttled', 'mfa_required', 'pending_review'
    ) THEN p_reason ELSE 'validation_error' END;
BEGIN
    SELECT i.actor_id INTO v_actor FROM account_session_identity() i;
    INSERT INTO audit_logs (actor_id, request_id, action, resource_type, result, reason_code)
    VALUES (v_actor, p_request, v_action, v_resource, 'deny', v_reason);
END
$$;

CREATE FUNCTION shift_list_appointments(
    p_clinic uuid,
    p_branch uuid,
    p_day date,
    p_doctor_id uuid,
    p_appointment_id uuid,
    p_status text,
    p_q text,
    p_limit integer,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_day date := coalesce(p_day, (v_now AT TIME ZONE 'Africa/Cairo')::date);
    v_limit integer := greatest(1, least(coalesce(p_limit, 50), 100));
    v_q text := nullif(lower(btrim(coalesce(p_q, ''))), '');
    v_doctor_only boolean;
    v_clinic clinics%ROWTYPE;
    v_branch branches%ROWTYPE;
    v_items jsonb := '[]'::jsonb;
    v_busy jsonb := '[]'::jsonb;
    v_row appointments%ROWTYPE;
    v_cp clinic_patients%ROWTYPE;
    v_qentry queue_entries%ROWTYPE;
    v_inv invoices%ROWTYPE;
    v_receipt jsonb;
    v_perms text[];
BEGIN
    IF p_status IS NOT NULL AND p_status NOT IN (
        'held', 'confirmed', 'checked_in', 'in_service',
        'completed', 'cancelled', 'expired', 'no_show', 'rescheduled'
    ) THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF v_staff.is_accountant_only THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_doctor_only := v_staff.can_doctor AND NOT v_staff.can_desk;
    IF v_doctor_only AND v_staff.doctor_id IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_doctor_only AND p_doctor_id IS NOT NULL AND p_doctor_id <> v_staff.doctor_id THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_clinic FROM clinics WHERE id = p_clinic;
    SELECT * INTO v_branch FROM branches WHERE id = p_branch;

    FOR v_row IN
        SELECT a.*
        FROM appointments a
        JOIN clinic_patients cp ON cp.id = a.clinic_patient_id
        WHERE a.clinic_id = p_clinic
          AND a.branch_id = p_branch
          AND (p_appointment_id IS NULL OR a.id = p_appointment_id)
          AND (p_appointment_id IS NOT NULL OR (a.starts_at AT TIME ZONE 'Africa/Cairo')::date = v_day)
          AND (NOT v_doctor_only OR a.doctor_id = v_staff.doctor_id)
          AND (p_doctor_id IS NULL OR a.doctor_id = p_doctor_id)
          AND (p_status IS NULL OR a.status = p_status)
          AND (
              v_q IS NULL
              OR lower(cp.display_name) LIKE '%' || v_q || '%'
              OR lower(coalesce(cp.phone, '')) LIKE '%' || v_q || '%'
              OR lower(cp.local_ref) LIKE '%' || v_q || '%'
              OR lower(a.public_reference) LIKE '%' || v_q || '%'
          )
        ORDER BY a.starts_at ASC, a.id ASC
        LIMIT v_limit
    LOOP
        SELECT * INTO v_cp FROM clinic_patients WHERE id = v_row.clinic_patient_id;
        SELECT * INTO v_qentry FROM queue_entries WHERE appointment_id = v_row.id;
        SELECT * INTO v_inv FROM invoices WHERE appointment_id = v_row.id AND status <> 'void' LIMIT 1;
        v_perms := shift_permitted_transitions(
            v_row, v_staff.can_desk, v_staff.can_doctor, v_staff.doctor_id, v_now
        );
        v_receipt := booking_format_receipt(v_row) || jsonb_build_object(
            'patient_phone', CASE WHEN v_staff.can_desk THEN v_cp.phone ELSE NULL END,
            'local_ref', v_cp.local_ref,
            'patient_status', v_cp.status,
            'permitted_transitions', to_jsonb(v_perms),
            'grace_eligible_for_no_show', v_row.status = 'confirmed' AND v_now >= v_row.starts_at + interval '15 minutes',
            'queue_entry', CASE WHEN v_qentry.id IS NOT NULL THEN shift_format_queue_entry(v_qentry, false) END,
            'invoice', CASE WHEN v_inv.id IS NOT NULL THEN jsonb_build_object(
                'id', v_inv.id,
                'number', v_inv.number,
                'status', v_inv.status,
                'amount_minor', v_inv.amount_minor,
                'currency', trim(v_inv.currency)
            ) END
        );
        v_items := v_items || jsonb_build_array(v_receipt);
    END LOOP;

    -- For doctors, expose other-clinic / other-branch occupancy ONLY as opaque busy intervals
    -- (ZERO foreign clinic names, ZERO foreign branch IDs, ZERO patient details).
    IF v_staff.can_doctor AND v_staff.doctor_id IS NOT NULL THEN
        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'starts_at', to_char(oa.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'ends_at', to_char(oa.ends_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'busy_from', to_char(oa.busy_from AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'busy_until', to_char(oa.busy_until AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'kind', 'other_clinic_busy'
        ) ORDER BY oa.busy_from ASC), '[]'::jsonb)
        INTO v_busy
        FROM appointments oa
        WHERE oa.doctor_id = v_staff.doctor_id
          AND (oa.clinic_id <> p_clinic OR oa.branch_id <> p_branch)
          AND oa.status IN ('held', 'confirmed', 'checked_in', 'in_service')
          AND (oa.starts_at AT TIME ZONE 'Africa/Cairo')::date = v_day;
    END IF;

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_agenda_read', 'appointment', p_appointment_id, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'clinic_labels', jsonb_build_object('ar', v_clinic.name_ar, 'en', v_clinic.name_en),
        'branch_labels', jsonb_build_object('ar', v_branch.name_ar, 'en', v_branch.name_en),
        'local_day', to_char(v_day, 'YYYY-MM-DD'),
        'branch_clock_utc', to_char(v_now AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'tz', 'Africa/Cairo',
        'actor_id', v_staff.actor_id,
        'actor_name', v_staff.actor_name,
        'roles', to_jsonb(v_staff.roles),
        'doctor_id', v_staff.doctor_id,
        'capabilities', jsonb_build_object(
            'can_desk', v_staff.can_desk,
            'can_doctor', v_staff.can_doctor,
            'can_finance_collect', v_staff.can_finance_collect,
            'can_close', v_staff.can_close,
            'can_provisional_register', v_staff.can_provisional_register
        ),
        'items', v_items,
        'busy_intervals', v_busy
    );
END
$$;

CREATE FUNCTION shift_search_patients(
    p_clinic uuid,
    p_branch uuid,
    p_q text,
    p_phone text,
    p_limit integer,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_limit integer := greatest(1, least(coalesce(p_limit, 25), 50));
    v_q text := nullif(lower(btrim(coalesce(p_q, ''))), '');
    v_phone text := nullif(regexp_replace(coalesce(p_phone, ''), '[^0-9+]', '', 'g'), '');
    v_doctor_only boolean;
    v_items jsonb := '[]'::jsonb;
    v_cp clinic_patients%ROWTYPE;
    v_visits jsonb;
    v_visit_count integer;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF v_staff.is_accountant_only THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_doctor_only := v_staff.can_doctor AND NOT v_staff.can_desk;
    IF v_doctor_only AND v_staff.doctor_id IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Branch-scoped minimal directory: NEVER merges shared phone numbers;
    -- excludes patients who belong exclusively to another branch or clinic.
    FOR v_cp IN
        SELECT cp.*
        FROM clinic_patients cp
        WHERE cp.clinic_id = p_clinic
          AND cp.status <> 'archived'
          AND (
              EXISTS (
                  SELECT FROM appointments a
                  WHERE a.clinic_id = p_clinic
                    AND a.branch_id = p_branch
                    AND a.clinic_patient_id = cp.id
                    AND (NOT v_doctor_only OR a.doctor_id = v_staff.doctor_id)
              )
              OR (
                  NOT v_doctor_only
                  AND EXISTS (
                      SELECT FROM audit_logs al
                      WHERE al.clinic_id = p_clinic
                        AND al.branch_id = p_branch
                        AND al.action = 'booking_patient_register'
                        AND al.resource_type = 'clinic_patient'
                        AND al.resource_id = cp.id
                        AND al.result = 'allow'
                  )
              )
          )
          AND (
              v_q IS NULL
              OR lower(cp.display_name) LIKE '%' || v_q || '%'
              OR lower(cp.local_ref) LIKE '%' || v_q || '%'
              OR lower(coalesce(cp.phone, '')) LIKE '%' || v_q || '%'
          )
          AND (
              v_phone IS NULL
              OR regexp_replace(coalesce(cp.phone, ''), '[^0-9+]', '', 'g') LIKE '%' || v_phone || '%'
          )
        ORDER BY cp.first_seen DESC, cp.id ASC
        LIMIT v_limit
    LOOP
        SELECT count(*)::integer INTO v_visit_count
        FROM appointments a
        WHERE a.clinic_id = p_clinic
          AND a.branch_id = p_branch
          AND a.clinic_patient_id = v_cp.id
          AND (NOT v_doctor_only OR a.doctor_id = v_staff.doctor_id);

        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'id', a.id,
            'public_reference', a.public_reference,
            'status', a.status,
            'source', a.source,
            'starts_at', to_char(a.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
        ) ORDER BY a.starts_at DESC), '[]'::jsonb)
        INTO v_visits
        FROM (
            SELECT a.*
            FROM appointments a
            WHERE a.clinic_id = p_clinic
              AND a.branch_id = p_branch
              AND a.clinic_patient_id = v_cp.id
              AND (NOT v_doctor_only OR a.doctor_id = v_staff.doctor_id)
            ORDER BY a.starts_at DESC
            LIMIT 5
        ) a;

        v_items := v_items || jsonb_build_array(jsonb_build_object(
            'id', v_cp.id,
            'patient_id', v_cp.patient_id,
            'local_ref', v_cp.local_ref,
            'display_name', v_cp.display_name,
            'phone', CASE WHEN v_staff.can_desk THEN v_cp.phone ELSE NULL END,
            'status', v_cp.status,
            'first_seen', to_char(v_cp.first_seen AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
            'branch_visit_count', v_visit_count,
            'recent_visits', v_visits
        ));
    END LOOP;

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_patient_search', 'clinic_patient', NULL, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'shared_phone_merge_policy', 'never_merge',
        'items', v_items
    );
END
$$;

CREATE FUNCTION shift_transition_appointment(
    p_clinic uuid,
    p_branch uuid,
    p_appt_id uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_target text := btrim(coalesce(p_input->>'target_status', ''));
    v_reason_code text := nullif(btrim(coalesce(p_input->>'reason_code', '')), '');
    v_expected_version integer := (p_input->>'expected_version')::integer;
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_op text;
    v_audit_action text;
    v_replay idempotency_keys%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_from text;
    v_seq integer;
    v_local_day date;
    v_next_num integer;
    v_qentry queue_entries%ROWTYPE;
    v_is_assigned_doctor boolean;
    v_payload jsonb;
BEGIN
    IF v_target NOT IN ('checked_in', 'in_service', 'completed', 'no_show', 'cancelled') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    v_op := CASE WHEN v_target = 'checked_in' THEN 'shift_checkin' ELSE 'shift_transition' END;
    v_audit_action := v_op;

    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF v_staff.is_accountant_only THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- Lock appointment row FIRST to serialize check-in races, no-show races, and doctor transitions.
    SELECT * INTO v_appt
    FROM appointments a
    WHERE a.clinic_id = p_clinic AND a.branch_id = p_branch AND a.id = p_appt_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    v_is_assigned_doctor := v_staff.can_doctor AND v_staff.doctor_id IS NOT NULL AND v_appt.doctor_id = v_staff.doctor_id;
    IF NOT v_staff.can_desk AND NOT v_is_assigned_doctor THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Role-based separation of duties (checked BEFORE state transitions for clear 403 denials!)
    IF v_target = 'checked_in' AND NOT v_staff.can_desk THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_target IN ('in_service', 'completed') AND NOT v_is_assigned_doctor THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_target = 'no_show' AND NOT (v_staff.can_desk OR v_is_assigned_doctor) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_target = 'cancelled' AND NOT (v_staff.can_desk OR v_is_assigned_doctor) THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    -- Idempotency check
    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = v_op
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_qentry FROM queue_entries WHERE appointment_id = v_appt.id;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'appointment', booking_format_receipt(v_appt) || jsonb_build_object(
                'permitted_transitions', to_jsonb(shift_permitted_transitions(
                    v_appt, v_staff.can_desk, v_staff.can_doctor, v_staff.doctor_id, v_now
                )),
                'queue_entry', CASE WHEN v_qentry.id IS NOT NULL THEN shift_format_queue_entry(v_qentry, false) END
            )
        );
    END IF;

    IF v_appt.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    v_from := v_appt.status;

    -- State machine enforcement
    IF v_target = 'checked_in' THEN
        IF v_from <> 'confirmed' THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        v_reason_code := coalesce(v_reason_code, 'desk_checked_in');
    ELSIF v_target = 'in_service' THEN
        IF v_from <> 'checked_in' THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        v_reason_code := coalesce(v_reason_code, 'doctor_started_visit');
    ELSIF v_target = 'completed' THEN
        IF v_from <> 'in_service' THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        v_reason_code := coalesce(v_reason_code, 'doctor_completed_visit');
    ELSIF v_target = 'no_show' THEN
        -- Once checked_in, in_service, or completed, no-show is strictly blocked!
        IF v_from IN ('checked_in', 'in_service', 'completed') THEN
            RAISE EXCEPTION 'no_show_blocked_after_checkin';
        END IF;
        IF v_from <> 'confirmed' THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        IF v_now < v_appt.starts_at + interval '15 minutes' THEN
            RAISE EXCEPTION 'grace_period_active';
        END IF;
        v_reason_code := coalesce(v_reason_code, 'no_show_after_grace');
    ELSIF v_target = 'cancelled' THEN
        IF v_from NOT IN ('confirmed', 'checked_in') THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        IF v_reason_code IS NULL THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
    END IF;

    UPDATE appointments
    SET status = v_target,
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
        p_clinic, p_branch, v_appt.id, v_seq,
        v_from, v_target, v_staff.actor_id, v_reason_code, p_request
    );

    -- Queue entry atomic lifecycle
    IF v_target = 'checked_in' THEN
        v_local_day := (v_appt.starts_at AT TIME ZONE 'Africa/Cairo')::date;
        PERFORM pg_advisory_xact_lock(
            hashtext('shift_queue:' || p_branch::text || ':' || v_appt.doctor_id::text || ':' || v_local_day::text)
        );
        SELECT * INTO v_qentry FROM queue_entries WHERE appointment_id = v_appt.id;
        IF NOT FOUND THEN
            SELECT coalesce(max(number), 0) + 1 INTO v_next_num
            FROM queue_entries
            WHERE branch_id = p_branch
              AND doctor_id = v_appt.doctor_id
              AND local_day = v_local_day;

            INSERT INTO queue_entries (
                clinic_id, branch_id, appointment_id, doctor_id,
                local_day, number, status
            ) VALUES (
                p_clinic, p_branch, v_appt.id, v_appt.doctor_id,
                v_local_day, v_next_num, 'waiting'
            ) RETURNING * INTO v_qentry;
        END IF;
    ELSIF v_target = 'in_service' THEN
        UPDATE queue_entries
        SET status = 'serving', served_at = v_now, version = version + 1, updated_at = v_now
        WHERE appointment_id = v_appt.id
        RETURNING * INTO v_qentry;
    ELSIF v_target = 'completed' THEN
        UPDATE queue_entries
        SET status = 'done', version = version + 1, updated_at = v_now
        WHERE appointment_id = v_appt.id
        RETURNING * INTO v_qentry;
    ELSIF v_target = 'cancelled' THEN
        UPDATE queue_entries
        SET status = 'left', version = version + 1, updated_at = v_now
        WHERE appointment_id = v_appt.id
        RETURNING * INTO v_qentry;
    END IF;

    v_payload := booking_format_receipt(v_appt) || jsonb_build_object(
        'permitted_transitions', to_jsonb(shift_permitted_transitions(
            v_appt, v_staff.can_desk, v_staff.can_doctor, v_staff.doctor_id, v_now
        )),
        'queue_entry', CASE WHEN v_qentry.id IS NOT NULL THEN shift_format_queue_entry(v_qentry, false) END
    );

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, v_op, v_key_digest, v_req_digest,
        v_appt.id, 200, jsonb_build_object('appointment_id', v_appt.id, 'status', v_appt.status, 'queue_number', v_qentry.number),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, v_audit_action, 'appointment', v_appt.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 200,
        'appointment', v_payload
    );
END
$$;

CREATE FUNCTION shift_list_queue(
    p_clinic uuid,
    p_branch uuid,
    p_day date,
    p_doctor_id uuid,
    p_view text,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_day date := coalesce(p_day, (v_now AT TIME ZONE 'Africa/Cairo')::date);
    v_view text := coalesce(p_view, 'staff');
    v_public boolean := v_view = 'public';
    v_doctor_only boolean;
    v_items jsonb := '[]'::jsonb;
    v_row queue_entries%ROWTYPE;
BEGIN
    IF v_view NOT IN ('staff', 'public') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF v_staff.is_accountant_only THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    v_doctor_only := v_staff.can_doctor AND NOT v_staff.can_desk;
    IF v_doctor_only AND v_staff.doctor_id IS NULL THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    FOR v_row IN
        SELECT q.*
        FROM queue_entries q
        WHERE q.clinic_id = p_clinic
          AND q.branch_id = p_branch
          AND q.local_day = v_day
          AND (NOT v_doctor_only OR q.doctor_id = v_staff.doctor_id)
          AND (p_doctor_id IS NULL OR q.doctor_id = p_doctor_id)
        ORDER BY q.doctor_id ASC, q.number ASC
    LOOP
        v_items := v_items || jsonb_build_array(shift_format_queue_entry(v_row, v_public));
    END LOOP;

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_queue_read', 'queue_entry', NULL, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'local_day', to_char(v_day, 'YYYY-MM-DD'),
        'view', v_view,
        'items', v_items
    );
END
$$;

CREATE FUNCTION shift_call_queue_entry(
    p_clinic uuid,
    p_branch uuid,
    p_entry_id uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_action text := btrim(coalesce(p_input->>'action', ''));
    v_delay integer := coalesce((p_input->>'delay_minutes')::integer, 0);
    v_expected_version integer := (p_input->>'expected_version')::integer;
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_entry queue_entries%ROWTYPE;
    v_replay idempotency_keys%ROWTYPE;
    v_is_assigned_doctor boolean;
BEGIN
    IF v_action NOT IN ('call', 'delay', 'left') THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF v_staff.is_accountant_only THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_entry
    FROM queue_entries q
    WHERE q.clinic_id = p_clinic AND q.branch_id = p_branch AND q.id = p_entry_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    v_is_assigned_doctor := v_staff.can_doctor AND v_staff.doctor_id IS NOT NULL AND v_entry.doctor_id = v_staff.doctor_id;
    IF NOT v_staff.can_desk AND NOT v_is_assigned_doctor THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    PERFORM pg_advisory_xact_lock(
        hashtext('shift_queue_call:' || p_branch::text || ':' || v_entry.doctor_id::text || ':' || v_entry.local_day::text)
    );

    -- Re-read under doctor/day call lock
    SELECT * INTO v_entry FROM queue_entries WHERE id = p_entry_id FOR UPDATE;

    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_queue_call'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'entry', shift_format_queue_entry(v_entry, false)
        );
    END IF;

    IF v_entry.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;

    IF v_action = 'call' THEN
        IF v_entry.status <> 'waiting' THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        -- Concurrency guard: only one ticket per doctor/day can be actively called at a time
        IF EXISTS (
            SELECT FROM queue_entries q2
            WHERE q2.branch_id = p_branch
              AND q2.doctor_id = v_entry.doctor_id
              AND q2.local_day = v_entry.local_day
              AND q2.status = 'called'
              AND q2.id <> v_entry.id
        ) THEN
            RAISE EXCEPTION 'queue_already_called';
        END IF;
        UPDATE queue_entries
        SET status = 'called', called_at = v_now, version = version + 1, updated_at = v_now
        WHERE id = v_entry.id
        RETURNING * INTO v_entry;
    ELSIF v_action = 'delay' THEN
        IF v_delay < 1 OR v_delay > 240 THEN
            RAISE EXCEPTION 'validation_error';
        END IF;
        IF v_entry.status NOT IN ('waiting', 'called') THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        UPDATE queue_entries
        SET delay_minutes = v_delay, version = version + 1, updated_at = v_now
        WHERE id = v_entry.id
        RETURNING * INTO v_entry;
    ELSIF v_action = 'left' THEN
        IF v_entry.status NOT IN ('waiting', 'called') THEN
            RAISE EXCEPTION 'conflict';
        END IF;
        UPDATE queue_entries
        SET status = 'left', version = version + 1, updated_at = v_now
        WHERE id = v_entry.id
        RETURNING * INTO v_entry;
    END IF;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_queue_call', v_key_digest, v_req_digest,
        v_entry.id, 200, jsonb_build_object('entry_id', v_entry.id, 'status', v_entry.status),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_queue_call', 'queue_entry', v_entry.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 200,
        'entry', shift_format_queue_entry(v_entry, false)
    );
END
$$;

CREATE FUNCTION shift_list_invoices(
    p_clinic uuid,
    p_branch uuid,
    p_day date,
    p_appointment_id uuid,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_day date := coalesce(p_day, (v_now AT TIME ZONE 'Africa/Cairo')::date);
    v_items jsonb := '[]'::jsonb;
    v_inv invoices%ROWTYPE;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_finance_collect THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    FOR v_inv IN
        SELECT i.*
        FROM invoices i
        WHERE i.clinic_id = p_clinic
          AND i.branch_id = p_branch
          AND (p_appointment_id IS NULL OR i.appointment_id = p_appointment_id)
          AND (p_appointment_id IS NOT NULL OR (i.issued_at AT TIME ZONE 'Africa/Cairo')::date = v_day)
        ORDER BY i.issued_at DESC, i.id DESC
    LOOP
        v_items := v_items || jsonb_build_array(shift_format_invoice(v_inv));
    END LOOP;

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_receipt_read', 'invoice', p_appointment_id, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'local_day', to_char(v_day, 'YYYY-MM-DD'),
        'items', v_items
    );
END
$$;

CREATE FUNCTION shift_create_invoice(
    p_clinic uuid,
    p_branch uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_appt_id uuid := (p_input->>'appointment_id')::uuid;
    v_amount bigint := NULLIF(p_input->>'amount_minor', '')::bigint;
    v_currency text := upper(btrim(coalesce(NULLIF(p_input->>'currency', ''), 'EGP')));
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_replay idempotency_keys%ROWTYPE;
    v_appt appointments%ROWTYPE;
    v_inv invoices%ROWTYPE;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_finance_collect THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_invoice_create'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_inv FROM invoices WHERE id = v_replay.resource_id;
        RETURN jsonb_build_object('replayed', true, 'status_code', 200, 'invoice', shift_format_invoice(v_inv));
    END IF;

    SELECT * INTO v_appt
    FROM appointments a
    WHERE a.clinic_id = p_clinic AND a.branch_id = p_branch AND a.id = v_appt_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    v_amount := coalesce(v_amount, v_appt.amount_minor, 0);
    IF v_amount < 0 OR length(v_currency) <> 3 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_inv
    FROM invoices i
    WHERE i.appointment_id = v_appt.id AND i.status <> 'void';
    IF FOUND THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    INSERT INTO invoices (
        clinic_id, branch_id, appointment_id, number,
        amount_minor, currency, status, issued_at, due_at
    ) VALUES (
        p_clinic, p_branch, v_appt.id, shift_next_code('INV'),
        v_amount, v_currency, CASE WHEN v_amount = 0 THEN 'paid' ELSE 'issued' END,
        v_now, v_now + interval '7 days'
    ) RETURNING * INTO v_inv;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_invoice_create', v_key_digest, v_req_digest,
        v_inv.id, 201, jsonb_build_object('invoice_id', v_inv.id, 'number', v_inv.number),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_invoice_create', 'invoice', v_inv.id, p_request);

    RETURN jsonb_build_object('replayed', false, 'status_code', 201, 'invoice', shift_format_invoice(v_inv));
END
$$;

CREATE FUNCTION shift_collect_cash(
    p_clinic uuid,
    p_branch uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_today date := (v_now AT TIME ZONE 'Africa/Cairo')::date;
    v_invoice_id uuid := (p_input->>'invoice_id')::uuid;
    v_amount bigint := (p_input->>'amount_minor')::bigint;
    v_currency text := upper(btrim(coalesce(NULLIF(p_input->>'currency', ''), 'EGP')));
    v_ref text := btrim(coalesce(p_input->>'collector_reference', ''));
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_replay idempotency_keys%ROWTYPE;
    v_inv invoices%ROWTYPE;
    v_pay payments%ROWTYPE;
    v_captured bigint;
    v_refunded bigint;
    v_net_paid bigint;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_finance_collect THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_amount IS NULL OR v_amount <= 0 OR length(v_ref) < 2 OR length(v_ref) > 80 OR length(v_currency) <> 3 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    -- Idempotency check FIRST so retries always return the exact same single receipt!
    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_cash_collect'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_pay FROM payments WHERE id = v_replay.resource_id;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'receipt', shift_format_payment_receipt(v_pay)
        );
    END IF;

    -- Block cash posting if today's drawer is already closed
    IF EXISTS (
        SELECT FROM reconciliations r
        WHERE r.branch_id = p_branch
          AND r.local_day = v_today
          AND r.currency = v_currency
          AND r.status = 'closed'
    ) THEN
        RAISE EXCEPTION 'drawer_closed';
    END IF;

    SELECT * INTO v_inv
    FROM invoices i
    WHERE i.clinic_id = p_clinic AND i.branch_id = p_branch AND i.id = v_invoice_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_inv.status = 'void' THEN
        RAISE EXCEPTION 'conflict';
    END IF;
    IF trim(v_inv.currency) <> v_currency THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT coalesce(sum(amount_minor), 0) INTO v_captured
    FROM payments WHERE invoice_id = v_inv.id AND status = 'captured';
    SELECT coalesce(sum(amount_minor), 0) INTO v_refunded
    FROM payments WHERE invoice_id = v_inv.id AND status = 'refunded' AND refund_of_payment_id IS NOT NULL;
    v_net_paid := v_captured - v_refunded;

    IF v_net_paid + v_amount > v_inv.amount_minor THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    BEGIN
        INSERT INTO payments (
            clinic_id, branch_id, invoice_id, collected_by, method,
            provider, reference, amount_minor, currency, status,
            captured_at, receipt_no
        ) VALUES (
            p_clinic, p_branch, v_inv.id, v_staff.actor_id, 'cash',
            'branch_cash', v_ref, v_amount, v_currency, 'captured',
            v_now, shift_next_code('RCP')
        ) RETURNING * INTO v_pay;
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'conflict';
    END;

    IF v_net_paid + v_amount >= v_inv.amount_minor AND v_inv.status <> 'paid' THEN
        UPDATE invoices
        SET status = 'paid', version = version + 1, updated_at = v_now
        WHERE id = v_inv.id;
    END IF;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_cash_collect', v_key_digest, v_req_digest,
        v_pay.id, 201, jsonb_build_object('payment_id', v_pay.id, 'receipt_no', v_pay.receipt_no),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_cash_collect', 'payment', v_pay.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'receipt', shift_format_payment_receipt(v_pay)
    );
END
$$;

CREATE FUNCTION shift_get_receipt(
    p_clinic uuid,
    p_branch uuid,
    p_payment_id uuid,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_pay payments%ROWTYPE;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_finance_collect THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_pay
    FROM payments p
    WHERE p.clinic_id = p_clinic AND p.branch_id = p_branch AND p.id = p_payment_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Read-only proof: NEVER posts a payment or modifies any financial balance!
    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_receipt_read', 'payment', v_pay.id, p_request);

    RETURN shift_format_payment_receipt(v_pay);
END
$$;

CREATE FUNCTION shift_refund_cash(
    p_clinic uuid,
    p_branch uuid,
    p_payment_id uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_today date := (v_now AT TIME ZONE 'Africa/Cairo')::date;
    v_amount bigint := (p_input->>'amount_minor')::bigint;
    v_reason text := btrim(coalesce(p_input->>'reason', ''));
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_replay idempotency_keys%ROWTYPE;
    v_orig payments%ROWTYPE;
    v_ref payments%ROWTYPE;
    v_already_refunded bigint;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_finance_collect THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_amount IS NULL OR v_amount <= 0 OR length(v_reason) < 3 OR length(v_reason) > 300 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_cash_refund'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_orig FROM payments WHERE id = p_payment_id;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'receipt', shift_format_payment_receipt(v_orig)
        );
    END IF;

    SELECT * INTO v_orig
    FROM payments p
    WHERE p.clinic_id = p_clinic AND p.branch_id = p_branch AND p.id = p_payment_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;
    IF v_orig.status <> 'captured' OR v_orig.refund_of_payment_id IS NOT NULL THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    IF EXISTS (
        SELECT FROM reconciliations r
        WHERE r.branch_id = p_branch
          AND r.local_day = v_today
          AND r.currency = trim(v_orig.currency)
          AND r.status = 'closed'
    ) THEN
        RAISE EXCEPTION 'drawer_closed';
    END IF;

    SELECT coalesce(sum(amount_minor), 0) INTO v_already_refunded
    FROM payments
    WHERE refund_of_payment_id = v_orig.id AND status = 'refunded';

    IF v_amount > (v_orig.amount_minor - v_already_refunded) THEN
        RAISE EXCEPTION 'over_refund';
    END IF;

    INSERT INTO payments (
        clinic_id, branch_id, invoice_id, collected_by, method,
        provider, reference, amount_minor, currency, status,
        captured_at, refund_of_payment_id, refund_reason
    ) VALUES (
        p_clinic, p_branch, v_orig.invoice_id, v_staff.actor_id, 'cash',
        'branch_cash_refund', shift_next_code('REF'), v_amount, trim(v_orig.currency), 'refunded',
        v_now, v_orig.id, v_reason
    ) RETURNING * INTO v_ref;

    UPDATE invoices
    SET status = 'issued', version = version + 1, updated_at = v_now
    WHERE id = v_orig.invoice_id AND status = 'paid';

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_cash_refund', v_key_digest, v_req_digest,
        v_ref.id, 201, jsonb_build_object('refund_id', v_ref.id, 'amount_minor', v_ref.amount_minor),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_cash_refund', 'payment', v_ref.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'refund_id', v_ref.id,
        'receipt', shift_format_payment_receipt(v_orig)
    );
END
$$;

CREATE FUNCTION shift_record_expense(
    p_clinic uuid,
    p_branch uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_day date := coalesce(NULLIF(p_input->>'local_day', '')::date, (v_now AT TIME ZONE 'Africa/Cairo')::date);
    v_amount bigint := (p_input->>'amount_minor')::bigint;
    v_currency text := upper(btrim(coalesce(NULLIF(p_input->>'currency', ''), 'EGP')));
    v_cat text := btrim(coalesce(p_input->>'category', ''));
    v_reason text := btrim(coalesce(p_input->>'reason', ''));
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_replay idempotency_keys%ROWTYPE;
    v_exp cash_expenses%ROWTYPE;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_close THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_amount IS NULL OR v_amount <= 0 OR length(v_cat) < 2 OR length(v_cat) > 64
       OR length(v_reason) < 3 OR length(v_reason) > 300 OR length(v_currency) <> 3 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_cash_expense'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_exp FROM cash_expenses WHERE id = v_replay.resource_id;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'expense', jsonb_build_object(
                'id', v_exp.id,
                'local_day', to_char(v_exp.local_day, 'YYYY-MM-DD'),
                'amount_minor', v_exp.amount_minor,
                'currency', trim(v_exp.currency),
                'category', v_exp.category,
                'reason', v_exp.reason,
                'status', v_exp.status
            )
        );
    END IF;

    IF EXISTS (
        SELECT FROM reconciliations r
        WHERE r.branch_id = p_branch AND r.local_day = v_day AND r.currency = v_currency AND r.status = 'closed'
    ) THEN
        RAISE EXCEPTION 'drawer_closed';
    END IF;

    INSERT INTO cash_expenses (
        clinic_id, branch_id, local_day, amount_minor, currency,
        category, reason, recorded_by, status
    ) VALUES (
        p_clinic, p_branch, v_day, v_amount, v_currency,
        v_cat, v_reason, v_staff.actor_id, 'posted'
    ) RETURNING * INTO v_exp;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_cash_expense', v_key_digest, v_req_digest,
        v_exp.id, 201, jsonb_build_object('expense_id', v_exp.id),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_cash_expense', 'cash_expense', v_exp.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'expense', jsonb_build_object(
            'id', v_exp.id,
            'local_day', to_char(v_exp.local_day, 'YYYY-MM-DD'),
            'amount_minor', v_exp.amount_minor,
            'currency', trim(v_exp.currency),
            'category', v_exp.category,
            'reason', v_exp.reason,
            'status', v_exp.status
        )
    );
END
$$;

CREATE FUNCTION shift_get_close(
    p_clinic uuid,
    p_branch uuid,
    p_day date,
    p_currency text,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_day date := coalesce(p_day, (v_now AT TIME ZONE 'Africa/Cairo')::date);
    v_currency text := upper(btrim(coalesce(NULLIF(p_currency, ''), 'EGP')));
    v_totals record;
    v_rec reconciliations%ROWTYPE;
    v_expenses jsonb;
BEGIN
    IF length(v_currency) <> 3 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_finance_collect THEN
        RAISE EXCEPTION 'forbidden';
    END IF;

    SELECT * INTO v_totals FROM shift_drawer_totals(p_branch, v_day, v_currency);
    SELECT * INTO v_rec
    FROM reconciliations r
    WHERE r.branch_id = p_branch AND r.local_day = v_day AND r.currency = v_currency;

    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'id', e.id,
        'category', e.category,
        'reason', e.reason,
        'amount_minor', e.amount_minor,
        'currency', trim(e.currency),
        'recorded_by_name', u.display_name,
        'status', e.status
    ) ORDER BY e.created_at ASC), '[]'::jsonb)
    INTO v_expenses
    FROM cash_expenses e
    JOIN users u ON u.id = e.recorded_by
    WHERE e.branch_id = p_branch AND e.local_day = v_day AND e.currency = v_currency AND e.status = 'posted';

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_close_read', 'reconciliation', v_rec.id, p_request);

    RETURN jsonb_build_object(
        'clinic_id', p_clinic,
        'branch_id', p_branch,
        'local_day', to_char(v_day, 'YYYY-MM-DD'),
        'currency', v_currency,
        'snapshot_kind', CASE WHEN v_rec.id IS NULL THEN 'interim' ELSE v_rec.status END,
        'captured_cash_minor', v_totals.captured_cash_minor,
        'cash_refunds_minor', v_totals.cash_refunds_minor,
        'cash_expenses_minor', v_totals.cash_expenses_minor,
        'expected_minor', v_totals.expected_minor,
        'receipt_count', v_totals.receipt_count,
        'refund_count', v_totals.refund_count,
        'expense_count', v_totals.expense_count,
        'expenses', v_expenses,
        'can_close', v_staff.can_close AND v_rec.id IS NULL,
        'reconciliation', CASE WHEN v_rec.id IS NOT NULL
            THEN shift_format_reconciliation(v_rec, v_staff.actor_id, v_staff.can_close) END
    );
END
$$;

CREATE FUNCTION shift_submit_close(
    p_clinic uuid,
    p_branch uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_day date := coalesce(NULLIF(p_input->>'local_day', '')::date, (v_now AT TIME ZONE 'Africa/Cairo')::date);
    v_currency text := upper(btrim(coalesce(NULLIF(p_input->>'currency', ''), 'EGP')));
    v_actual bigint := (p_input->>'actual_minor')::bigint;
    v_reason text := nullif(btrim(coalesce(p_input->>'reason', '')), '');
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_replay idempotency_keys%ROWTYPE;
    v_totals record;
    v_variance bigint;
    v_status text;
    v_rec reconciliations%ROWTYPE;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_close THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF v_actual IS NULL OR v_actual < 0 OR length(v_currency) <> 3 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    PERFORM pg_advisory_xact_lock(
        hashtext('shift_close:' || p_branch::text || ':' || v_day::text || ':' || v_currency)
    );

    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_close_submit'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        SELECT * INTO v_rec FROM reconciliations WHERE id = v_replay.resource_id;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'reconciliation', shift_format_reconciliation(v_rec, v_staff.actor_id, v_staff.can_close)
        );
    END IF;

    IF EXISTS (
        SELECT FROM reconciliations r
        WHERE r.branch_id = p_branch AND r.local_day = v_day AND r.currency = v_currency
    ) THEN
        RAISE EXCEPTION 'drawer_closed';
    END IF;

    SELECT * INTO v_totals FROM shift_drawer_totals(p_branch, v_day, v_currency);
    v_variance := v_actual - v_totals.expected_minor;

    IF v_variance <> 0 AND (v_reason IS NULL OR length(v_reason) < 3) THEN
        RAISE EXCEPTION 'variance_reason_required';
    END IF;

    v_status := CASE WHEN v_variance = 0 THEN 'closed' ELSE 'pending_approval' END;

    INSERT INTO reconciliations (
        clinic_id, branch_id, local_day, closed_by,
        expected_minor, actual_minor, variance_minor, currency,
        status, reason
    ) VALUES (
        p_clinic, p_branch, v_day, v_staff.actor_id,
        v_totals.expected_minor, v_actual, v_variance, v_currency,
        v_status, v_reason
    ) RETURNING * INTO v_rec;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_close_submit', v_key_digest, v_req_digest,
        v_rec.id, 201, jsonb_build_object('reconciliation_id', v_rec.id, 'status', v_rec.status, 'variance_minor', v_rec.variance_minor),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_close_submit', 'reconciliation', v_rec.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 201,
        'reconciliation', shift_format_reconciliation(v_rec, v_staff.actor_id, v_staff.can_close)
    );
END
$$;

CREATE FUNCTION shift_approve_close(
    p_clinic uuid,
    p_branch uuid,
    p_rec_id uuid,
    p_input jsonb,
    p_request text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, @schema@, pg_temp AS $$
DECLARE
    v_staff record;
    v_now timestamptz := clock_timestamp();
    v_expected_version integer := (p_input->>'expected_version')::integer;
    v_approval_reason text := btrim(coalesce(p_input->>'approval_reason', ''));
    v_key_digest text := coalesce(p_input->>'key_digest', '');
    v_req_digest text := coalesce(p_input->>'request_digest', '');
    v_replay idempotency_keys%ROWTYPE;
    v_rec reconciliations%ROWTYPE;
BEGIN
    SELECT * INTO v_staff FROM shift_resolve_staff(p_clinic, p_branch);
    IF NOT v_staff.can_close THEN
        RAISE EXCEPTION 'forbidden';
    END IF;
    IF length(v_approval_reason) < 3 OR length(v_approval_reason) > 500 THEN
        RAISE EXCEPTION 'validation_error';
    END IF;

    SELECT * INTO v_rec
    FROM reconciliations r
    WHERE r.clinic_id = p_clinic AND r.branch_id = p_branch AND r.id = p_rec_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found';
    END IF;

    -- Independent approver check (blocks self-approval!)
    IF v_rec.closed_by = v_staff.actor_id THEN
        RAISE EXCEPTION 'self_approval_forbidden';
    END IF;

    -- Fresh MFA step-up required (within 15 minutes)
    PERFORM workplace_assert_fresh_mfa(v_staff.mfa_at);

    SELECT * INTO v_replay
    FROM idempotency_keys ik
    WHERE ik.clinic_id = p_clinic
      AND ik.actor_id = v_staff.actor_id
      AND ik.operation = 'shift_close_approve'
      AND ik.key_digest = v_key_digest
      AND ik.expires_at > v_now
    FOR UPDATE;
    IF FOUND THEN
        IF v_replay.request_digest <> v_req_digest THEN
            RAISE EXCEPTION 'idempotency_mismatch';
        END IF;
        RETURN jsonb_build_object(
            'replayed', true,
            'status_code', 200,
            'reconciliation', shift_format_reconciliation(v_rec, v_staff.actor_id, v_staff.can_close)
        );
    END IF;

    IF v_rec.version <> v_expected_version THEN
        RAISE EXCEPTION 'stale_revision';
    END IF;
    IF v_rec.status <> 'pending_approval' THEN
        RAISE EXCEPTION 'conflict';
    END IF;

    UPDATE reconciliations
    SET status = 'closed',
        approved_by = v_staff.actor_id,
        approved_at = v_now,
        approval_reason = v_approval_reason,
        version = version + 1,
        updated_at = v_now
    WHERE id = v_rec.id
    RETURNING * INTO v_rec;

    INSERT INTO idempotency_keys (
        clinic_id, branch_id, actor_id, operation, key_digest, request_digest,
        resource_id, status_code, result, expires_at
    ) VALUES (
        p_clinic, p_branch, v_staff.actor_id, 'shift_close_approve', v_key_digest, v_req_digest,
        v_rec.id, 200, jsonb_build_object('reconciliation_id', v_rec.id, 'status', 'closed'),
        v_now + interval '48 hours'
    );

    PERFORM booking_audit_allow(v_staff.actor_id, p_clinic, p_branch, 'shift_close_approve', 'reconciliation', v_rec.id, p_request);

    RETURN jsonb_build_object(
        'replayed', false,
        'status_code', 200,
        'reconciliation', shift_format_reconciliation(v_rec, v_staff.actor_id, v_staff.can_close)
    );
END
$$;
