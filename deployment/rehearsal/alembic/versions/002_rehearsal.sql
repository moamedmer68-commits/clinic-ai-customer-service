CREATE TABLE workplace (
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL UNIQUE,
    PRIMARY KEY (clinic_id, branch_id)
);

CREATE TABLE scope_grant (
    role_name name NOT NULL,
    actor_id uuid NOT NULL,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('import', 'read', 'audit', 'handover')),
    revision text NOT NULL CHECK (length(revision) BETWEEN 1 AND 128),
    active boolean NOT NULL,
    PRIMARY KEY (role_name, actor_id, clinic_id, branch_id, purpose),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
);

CREATE FUNCTION permitted(required_purpose text) RETURNS boolean
    STABLE SECURITY DEFINER LANGUAGE sql SET search_path = @schema@, pg_catalog, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM scope_grant
        WHERE role_name = session_user AND active AND purpose = required_purpose
          AND actor_id::text = current_setting('rehearsal.actor', true)
          AND clinic_id::text = current_setting('rehearsal.clinic', true)
          AND branch_id::text = current_setting('rehearsal.branch', true)
          AND revision = current_setting('rehearsal.revision', true)
    )
$$;

CREATE FUNCTION same_scope(clinic uuid, branch uuid) RETURNS boolean STABLE LANGUAGE sql AS $$
    SELECT clinic::text = current_setting('rehearsal.clinic', true)
       AND branch::text = current_setting('rehearsal.branch', true)
$$;

CREATE FUNCTION authorized_auditor(actor uuid) RETURNS boolean
    STABLE SECURITY DEFINER LANGUAGE sql SET search_path = @schema@, pg_catalog, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM scope_grant
        WHERE role_name = session_user AND purpose = 'audit' AND actor_id = actor
    )
$$;

CREATE TABLE rehearsal_batch (
    id uuid PRIMARY KEY,
    digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
    mapping_revision text NOT NULL CHECK (length(mapping_revision) BETWEEN 1 AND 128),
    stage integer NOT NULL DEFAULT 0 CHECK (stage BETWEEN 0 AND 3),
    verified boolean NOT NULL DEFAULT false,
    reconciliation_digest text CHECK (reconciliation_digest ~ '^[0-9a-f]{64}$'),
    CHECK (NOT verified OR (stage = 3 AND reconciliation_digest IS NOT NULL))
);

CREATE FUNCTION verified_batch(batch uuid) RETURNS boolean
    STABLE SECURITY DEFINER LANGUAGE sql SET search_path = @schema@, pg_catalog, pg_temp AS $$
    SELECT EXISTS (SELECT 1 FROM rehearsal_batch WHERE id = batch AND verified)
$$;

CREATE TABLE row_disposition (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    installation text NOT NULL,
    domain text NOT NULL,
    source_relation text NOT NULL,
    source_key_digest text NOT NULL CHECK (source_key_digest ~ '^[0-9a-f]{64}$'),
    row_digest text NOT NULL CHECK (row_digest ~ '^[0-9a-f]{64}$'),
    disposition text NOT NULL CHECK (disposition IN ('imported', 'archived', 'rejected', 'approved_alias', 'intentional_exclusion')),
    reason_code text,
    exception_owner text,
    blocks_handover boolean NOT NULL,
    CHECK ((disposition = 'imported') = (reason_code IS NULL)),
    CHECK ((exception_owner IS NOT NULL) = (disposition = 'rejected')),
    CHECK (NOT blocks_handover OR disposition = 'rejected'),
    UNIQUE (clinic_id, branch_id, batch_id, id),
    UNIQUE (installation, domain, source_relation, source_key_digest),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
);

CREATE TABLE row_target (
    row_id uuid NOT NULL,
    batch_id uuid NOT NULL,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    target_relation text NOT NULL CHECK (target_relation IN ('account_projection', 'patient_projection', 'doctor_assignment', 'slot_projection', 'visit_projection', 'visit_history')),
    target_id uuid NOT NULL,
    PRIMARY KEY (row_id, target_relation),
    FOREIGN KEY (clinic_id, branch_id, batch_id, row_id) REFERENCES row_disposition (clinic_id, branch_id, batch_id, id)
);

CREATE TABLE account_projection (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('pending_review', 'approved', 'disabled')),
    legacy_number bigint CHECK (legacy_number BETWEEN 1000000 AND 99999999),
    email_digest text NOT NULL CHECK (email_digest ~ '^[0-9a-f]{64}$'),
    CHECK (status != 'pending_review' OR legacy_number IS NULL),
    UNIQUE (batch_id, clinic_id, branch_id, id),
    UNIQUE (clinic_id, email_digest),
    UNIQUE (clinic_id, legacy_number),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
);

CREATE TABLE patient_projection (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    assigned_number bigint NOT NULL CHECK (assigned_number BETWEEN 1000000 AND 99999999),
    account_id uuid,
    UNIQUE (clinic_id, branch_id, id),
    UNIQUE (clinic_id, branch_id, assigned_number),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace,
    FOREIGN KEY (batch_id, clinic_id, branch_id, account_id) REFERENCES account_projection (batch_id, clinic_id, branch_id, id)
);

CREATE TABLE doctor_assignment (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    doctor_id uuid NOT NULL,
    proof_digest text NOT NULL CHECK (proof_digest ~ '^[0-9a-f]{64}$'),
    UNIQUE (clinic_id, branch_id, doctor_id, id),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace
);

CREATE TABLE slot_projection (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    doctor_id uuid NOT NULL,
    assignment_id uuid NOT NULL,
    service_id uuid NOT NULL,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL,
    busy_from timestamptz NOT NULL,
    busy_until timestamptz NOT NULL,
    zone text NOT NULL,
    offset_minutes integer NOT NULL CHECK (offset_minutes BETWEEN -840 AND 840),
    CHECK (busy_from <= starts_at AND starts_at < ends_at AND ends_at <= busy_until),
    UNIQUE (batch_id, clinic_id, branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, doctor_id, assignment_id) REFERENCES doctor_assignment (clinic_id, branch_id, doctor_id, id),
    EXCLUDE USING gist (doctor_id WITH =, tstzrange(busy_from, busy_until, '[)') WITH &&)
);

CREATE TABLE visit_projection (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    slot_id uuid NOT NULL UNIQUE,
    patient_id uuid NOT NULL,
    amount_minor bigint CHECK (amount_minor >= 0),
    currency text CHECK (currency ~ '^[A-Z]{3}$'),
    CHECK ((amount_minor IS NULL) = (currency IS NULL)),
    UNIQUE (batch_id, clinic_id, branch_id, id),
    FOREIGN KEY (batch_id, clinic_id, branch_id, slot_id) REFERENCES slot_projection (batch_id, clinic_id, branch_id, id),
    FOREIGN KEY (clinic_id, branch_id, patient_id) REFERENCES patient_projection (clinic_id, branch_id, id)
);

CREATE TABLE visit_history (
    id uuid PRIMARY KEY,
    batch_id uuid NOT NULL REFERENCES rehearsal_batch,
    clinic_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    visit_id uuid NOT NULL,
    sequence integer NOT NULL CHECK (sequence = 1),
    to_status text NOT NULL CHECK (to_status = 'imported'),
    actor_id uuid NOT NULL,
    request_id uuid NOT NULL,
    reason_code text NOT NULL CHECK (reason_code = 'legacy_occupancy'),
    UNIQUE (visit_id, sequence),
    FOREIGN KEY (batch_id, clinic_id, branch_id, visit_id) REFERENCES visit_projection (batch_id, clinic_id, branch_id, id)
);

CREATE TABLE audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid NOT NULL,
    clinic_id uuid,
    branch_id uuid,
    request_id uuid NOT NULL,
    action text NOT NULL CHECK (action IN ('preview', 'apply', 'reconcile', 'handover', 'restore')),
    resource_type text NOT NULL CHECK (resource_type = 'synthetic_batch'),
    resource_id uuid,
    result text NOT NULL CHECK (result IN ('allow', 'deny')),
    reason_code text NOT NULL CHECK (reason_code IN ('verified', 'scope_unavailable', 'invalid_manifest', 'conflict', 'not_ready')),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (clinic_id, branch_id) REFERENCES workplace MATCH FULL
);

CREATE FUNCTION protect_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'immutable rehearsal evidence';
END
$$;

CREATE TRIGGER immutable_audit BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_logs
    FOR EACH STATEMENT EXECUTE FUNCTION protect_evidence();
CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE OR TRUNCATE ON visit_history
    FOR EACH STATEMENT EXECUTE FUNCTION protect_evidence();
