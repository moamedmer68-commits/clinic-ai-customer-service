"""Provisioned user, immutable staff link, and paired session projection."""

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, String, Table, Uuid, text

from clinic_platform.schema import metadata, versioned_columns


users = Table(
    "users", metadata, *versioned_columns(),
    Column("status", String, nullable=False),
    Column("auth_version", Integer, nullable=False, server_default=text("1")),
    CheckConstraint("status IN ('active', 'suspended', 'erased')", name="status"),
    CheckConstraint("auth_version > 0", name="positive_auth_version"),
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
    Column("last_seen_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("revoked_at", DateTime(timezone=True)),
    CheckConstraint("auth_version > 0", name="positive_auth_version"),
    CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'", name="digest_format"),
    CheckConstraint("last_seen_at < expires_at", name="valid_lifetime"),
)
