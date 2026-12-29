"""Additive PostgreSQL 16 migration for Feature 003 (Secure account lifecycle)."""

from pathlib import Path
import re

from alembic import op
import sqlalchemy as sa

revision = "002_secure_account_lifecycle"
down_revision = "001_workplace_directory"
branch_labels = None
depends_on = None

IDENTITY_RLS_TABLES = (
    "users",
    "patients",
    "sessions",
    "auth_challenges",
    "auth_factors",
    "identity_login_throttles",
    "consents",
)

IDENTITY_FUNCTIONS = (
    "account_session_identity()",
    "identity_throttle_state(text, timestamp with time zone)",
    "identity_throttle_record_failure(text, integer, integer, integer, timestamp with time zone)",
    "identity_throttle_clear(text)",
    "identity_register_patient(text, text, text, text, text, date, text, text, text, text, text, timestamp with time zone)",
    "identity_lookup_login(text)",
    "identity_rehash_password(uuid, text)",
    "identity_create_session(uuid, text, text, text, text, timestamp with time zone, timestamp with time zone)",
    "identity_touch_session()",
    "identity_revoke_my_session(uuid)",
    "identity_update_my_profile(integer, text, text, boolean, text, date, boolean)",
    "identity_create_challenge(uuid, text, text, text, integer, timestamp with time zone)",
    "identity_consume_reset(text, text, timestamp with time zone)",
    "identity_change_my_password(text, text, text, timestamp with time zone)",
    "identity_enrol_mfa(text, text, text[], text, integer, timestamp with time zone)",
    "identity_lookup_challenge(text)",
    "identity_increment_challenge_attempt(uuid)",
    "identity_get_user_totp_factors(uuid, boolean)",
    "identity_complete_mfa_verify(uuid, text, uuid, uuid, uuid, text, text, text, timestamp with time zone)",
    "identity_consume_recovery_code(uuid, text, text, uuid, uuid, text, text, text, timestamp with time zone)",
    "identity_remove_my_factor(uuid, timestamp with time zone)",
    "identity_has_confirmed_mfa(uuid)",
    "identity_password_hash_for_self()",
)


def migration_target():
    attrs = op.get_context().config.attributes
    db = op.get_bind()
    schema, runtime = attrs["schema"], attrs["runtime_role"]
    if not re.fullmatch(r"(workplace|identity)_[a-f0-9]{32}", schema) or not re.fullmatch(
        r"runtime_[a-f0-9]{32}", runtime
    ):
        raise RuntimeError("Use isolated Feature 001/003 schema and role names")
    version, database, current_schema, owner = db.execute(sa.text(
        "SELECT current_setting('server_version_num')::int, current_database(), current_schema(), current_user"
    )).one()
    if not 160000 <= version < 170000 or database not in {"caredesk_001_test", "caredesk_003_test"} or current_schema != schema:
        raise RuntimeError("Feature 003 migration requires a disposable PostgreSQL 16 test database")
    flags = db.execute(sa.text(
        "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolreplication, "
        "pg_has_role(rolname, current_user, 'MEMBER') FROM pg_roles WHERE rolname = :role"
    ), {"role": runtime}).one()
    if not re.fullmatch(r"migrate_[a-f0-9]{32}", owner) or runtime == owner or any(flags):
        raise RuntimeError("Runtime must be a separate non-owner without bypass privileges")
    return db, schema, runtime, owner


def upgrade() -> None:
    db, schema, runtime, owner = migration_target()
    db.exec_driver_sql(f"SET LOCAL search_path = {schema}, pg_catalog, public, pg_temp")
    ddl = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    db.exec_driver_sql(ddl.replace("@schema@", schema))

    for table in IDENTITY_RLS_TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(
            f'CREATE POLICY identity_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )

    function_grants = "\n".join(
        f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC; GRANT EXECUTE ON FUNCTION {fn} TO {runtime};"
        for fn in IDENTITY_FUNCTIONS
    )

    db.exec_driver_sql(f"""
        {function_grants}
        GRANT SELECT (id, created_at, updated_at, version, display_name, email, phone, locale, status, auth_version, verified_at, audience, legacy_review_status)
            ON users TO {runtime};
        GRANT SELECT ON patients, sessions, consents TO {runtime};
        GRANT SELECT (id, created_at, updated_at, version, user_id, kind, credential_ref, confirmed_at, revoked_at)
            ON auth_factors TO {runtime};

        CREATE POLICY identity_users_self ON users FOR SELECT TO {runtime}
            USING (id = (SELECT actor_id FROM account_session_identity()));
        CREATE POLICY identity_patients_self ON patients FOR SELECT TO {runtime}
            USING (user_id = (SELECT actor_id FROM account_session_identity()));
        CREATE POLICY identity_sessions_self ON sessions FOR SELECT TO {runtime}
            USING (user_id = (SELECT actor_id FROM account_session_identity()));
        CREATE POLICY identity_factors_self ON auth_factors FOR SELECT TO {runtime}
            USING (user_id = (SELECT actor_id FROM account_session_identity()));
        CREATE POLICY identity_consents_self ON consents FOR SELECT TO {runtime}
            USING (actor_id = (SELECT actor_id FROM account_session_identity()));

        CREATE POLICY identity_audit ON audit_logs FOR INSERT TO {runtime} WITH CHECK (
            clinic_id IS NULL AND branch_id IS NULL AND action IN (
                'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change',
                'reset_request', 'reset_confirm', 'session_list', 'session_revoke',
                'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle'
            )
        );
    """)


def downgrade() -> None:
    db, schema, runtime, _ = migration_target()
    db.exec_driver_sql(f"SET LOCAL search_path = {schema}, pg_catalog, public, pg_temp")
    db.exec_driver_sql("DROP POLICY IF EXISTS identity_audit ON audit_logs")
    for table in ("users", "sessions"):
        db.exec_driver_sql(f"DROP POLICY IF EXISTS identity_{table}_self ON {table}")
        db.exec_driver_sql(f"DROP POLICY IF EXISTS identity_owner ON {table}")
        db.exec_driver_sql(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"REVOKE ALL ON {table} FROM {runtime}")

    db.exec_driver_sql("DROP TABLE consents, identity_login_throttles, auth_factors, auth_challenges, patients")
    drop_fns = ", ".join(IDENTITY_FUNCTIONS)
    db.exec_driver_sql(f"DROP FUNCTION {drop_fns}")

    db.exec_driver_sql("""
        DROP INDEX IF EXISTS ix_sessions_user_expires;
        ALTER TABLE sessions
            DROP CONSTRAINT IF EXISTS ck_sessions_csrf_digest,
            DROP CONSTRAINT IF EXISTS ck_sessions_device_label,
            DROP CONSTRAINT IF EXISTS ck_sessions_audience,
            DROP COLUMN IF EXISTS mfa_at,
            DROP COLUMN IF EXISTS csrf_digest,
            DROP COLUMN IF EXISTS device_label,
            DROP COLUMN IF EXISTS audience;

        DROP INDEX IF EXISTS ix_users_status;
        DROP INDEX IF EXISTS ix_users_phone;
        DROP INDEX IF EXISTS uq_users_legacy_patient_account_id;
        DROP INDEX IF EXISTS uq_users_email;
        ALTER TABLE users
            DROP CONSTRAINT IF EXISTS ck_users_legacy_patient_account_id,
            DROP CONSTRAINT IF EXISTS ck_users_legacy_review_status,
            DROP CONSTRAINT IF EXISTS ck_users_audience,
            DROP CONSTRAINT IF EXISTS ck_users_locale,
            DROP CONSTRAINT IF EXISTS ck_users_e164_phone,
            DROP CONSTRAINT IF EXISTS ck_users_normalized_email,
            DROP CONSTRAINT IF EXISTS ck_users_nonblank_display_name,
            DROP COLUMN IF EXISTS legacy_patient_account_id,
            DROP COLUMN IF EXISTS legacy_review_status,
            DROP COLUMN IF EXISTS audience,
            DROP COLUMN IF EXISTS verified_at,
            DROP COLUMN IF EXISTS locale,
            DROP COLUMN IF EXISTS password_hash,
            DROP COLUMN IF EXISTS phone,
            DROP COLUMN IF EXISTS email,
            DROP COLUMN IF EXISTS display_name;

        ALTER TABLE audit_logs
            DROP CONSTRAINT ck_audit_logs_action,
            DROP CONSTRAINT ck_audit_logs_resource_type,
            DROP CONSTRAINT ck_audit_logs_decision;
        ALTER TABLE audit_logs
            ADD CONSTRAINT ck_audit_logs_action CHECK (action IN ('discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration')),
            ADD CONSTRAINT ck_audit_logs_resource_type CHECK (resource_type IN ('assignment', 'directory', 'roster')),
            ADD CONSTRAINT ck_audit_logs_decision CHECK (
                (result = 'allow' AND actor_id IS NOT NULL AND reason_code = 'authorized')
                OR (result = 'deny' AND reason_code IN ('unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable'))
            );
    """)
