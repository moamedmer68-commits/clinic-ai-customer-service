"""Identity, patient profile, session, challenge, MFA factor, throttle, and consent tables."""

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    text,
)

from clinic_platform.schema import metadata, record_columns, versioned_columns


users = Table(
    "users", metadata, *versioned_columns(),
    Column("display_name", String),
    Column("email", String),
    Column("phone", String),
    Column("password_hash", String),
    Column("locale", String, nullable=False, server_default=text("'ar-EG'")),
    Column("status", String, nullable=False),
    Column("auth_version", Integer, nullable=False, server_default=text("1")),
    Column("verified_at", DateTime(timezone=True)),
    Column("audience", String, nullable=False, server_default=text("'staff'")),
    Column("legacy_review_status", String),
    Column("legacy_patient_account_id", Integer),
    CheckConstraint("status IN ('active', 'suspended', 'erased')", name="status"),
    CheckConstraint("auth_version > 0", name="positive_auth_version"),
    CheckConstraint("display_name IS NULL OR btrim(display_name) <> ''", name="nonblank_display_name"),
    CheckConstraint("locale IN ('ar-EG', 'en-EG')", name="locale"),
    CheckConstraint("audience IN ('patient', 'staff', 'platform')", name="audience"),
)

patients = Table(
    "patients", metadata, *versioned_columns(),
    Column("user_id", Uuid, ForeignKey(users.c.id)),
    Column("display_name", String, nullable=False),
    Column("birth_date", Date),
    Column("status", String, nullable=False, server_default=text("'active'")),
    Column("origin_clinic_id", Uuid),
    CheckConstraint("btrim(display_name) <> ''", name="nonblank_name"),
    CheckConstraint("status IN ('active', 'provisional', 'suspended', 'erased')", name="status"),
    CheckConstraint("user_id IS NOT NULL OR origin_clinic_id IS NOT NULL", name="origin_or_user"),
)

staff_links = Table(
    "staff_links", metadata, *versioned_columns(),
    Column("legacy_staff_id", Integer, nullable=False, unique=True),
    Column("user_id", Uuid, ForeignKey(users.c.id), nullable=False, unique=True),
    Column("reviewed_by", Uuid, ForeignKey(users.c.id), nullable=False, index=True),
    Column("revoked_at", DateTime(timezone=True)),
    CheckConstraint("legacy_staff_id > 0", name="positive_staff_id"),
    CheckConstraint("reviewed_by <> user_id", name="independent_reviewer"),
)

sessions = Table(
    "sessions", metadata, *versioned_columns(),
    Column("user_id", Uuid, ForeignKey(users.c.id), nullable=False, index=True),
    Column("token_digest", String(64), nullable=False, unique=True),
    Column("auth_version", Integer, nullable=False),
    Column("audience", String, nullable=False, server_default=text("'staff'")),
    Column("device_label", String),
    Column("csrf_digest", String(64)),
    Column("mfa_at", DateTime(timezone=True)),
    Column("last_seen_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("revoked_at", DateTime(timezone=True)),
    CheckConstraint("auth_version > 0", name="positive_auth_version"),
    CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'", name="digest_format"),
    CheckConstraint("last_seen_at < expires_at", name="valid_lifetime"),
    CheckConstraint("audience IN ('patient', 'staff', 'platform')", name="audience"),
    Index("ix_sessions_user_expires", "user_id", "expires_at"),
)

auth_challenges = Table(
    "auth_challenges", metadata, *versioned_columns(),
    Column("user_id", Uuid, ForeignKey(users.c.id), nullable=False),
    Column("kind", String, nullable=False),
    Column("audience", String, nullable=False),
    Column("digest", String(64), nullable=False, unique=True),
    Column("attempts", Integer, nullable=False, server_default=text("0")),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("used_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    CheckConstraint("kind IN ('reset', 'verify', 'mfa_step_up', 'mfa_enrol', 'mfa_recover')", name="kind"),
    CheckConstraint("audience IN ('patient', 'staff', 'platform')", name="audience"),
    CheckConstraint("digest ~ '^[0-9a-f]{64}$'", name="digest"),
    CheckConstraint("attempts >= 0 AND attempts <= 5", name="attempts"),
    Index("ix_auth_challenges_user_kind_expires", "user_id", "kind", "expires_at"),
)

auth_factors = Table(
    "auth_factors", metadata, *versioned_columns(),
    Column("user_id", Uuid, ForeignKey(users.c.id), nullable=False),
    Column("kind", String, nullable=False),
    Column("credential_ref", String, nullable=False, unique=True),
    Column("secret_payload", String),
    Column("confirmed_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    CheckConstraint("kind IN ('totp', 'recovery_code', 'passkey')", name="kind"),
    CheckConstraint("revoked_at IS NULL OR secret_payload IS NULL", name="secret_wiped_on_revoke"),
    Index("ix_auth_factors_user_kind", "user_id", "kind"),
)

login_throttles = Table(
    "identity_login_throttles", metadata, *versioned_columns(),
    Column("bucket_digest", String(64), nullable=False),
    Column("window_start", DateTime(timezone=True), nullable=False),
    Column("attempts", Integer, nullable=False, server_default=text("0")),
    Column("blocked_until", DateTime(timezone=True)),
    UniqueConstraint("bucket_digest", "window_start", name="uq_identity_login_throttles_bucket_window"),
    CheckConstraint("bucket_digest ~ '^[0-9a-f]{64}$'", name="bucket_digest"),
    CheckConstraint("attempts >= 0", name="attempts"),
    Index("ix_identity_login_throttles_blocked_until", "blocked_until"),
)

consents = Table(
    "consents", metadata, *record_columns(),
    Column("patient_id", Uuid, ForeignKey(patients.c.id), nullable=False),
    Column("actor_id", Uuid, ForeignKey(users.c.id), nullable=False),
    Column("purpose", String, nullable=False),
    Column("policy_version", String, nullable=False),
    Column("decision", String, nullable=False),
    Column("effective_at", DateTime(timezone=True), nullable=False),
    Column("proof_digest", String(64), nullable=False),
    UniqueConstraint("patient_id", "purpose", "effective_at", name="uq_consents_patient_purpose_effective"),
    CheckConstraint("purpose IN ('terms', 'privacy', 'account_processing', 'platform_support')", name="purpose"),
    CheckConstraint("decision IN ('granted', 'withdrawn')", name="decision"),
    CheckConstraint("proof_digest ~ '^[0-9a-f]{64}$'", name="proof_digest"),
    Index("ix_consents_actor_effective", "actor_id", "effective_at"),
)
