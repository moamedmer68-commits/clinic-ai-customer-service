"""Scoped workplace directory and effective role assignments."""

from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, Integer, String, Table, UniqueConstraint, Uuid, func, text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint, JSONB

from clinic_platform.identity.models import users
from clinic_platform.schema import metadata, versioned_columns


def label_columns():
    return (
        Column("name_ar", String, nullable=False),
        Column("name_en", String, nullable=False),
        CheckConstraint("btrim(name_ar) <> '' AND btrim(name_en) <> ''", name="nonblank_labels"),
    )


clinics = Table(
    "clinics", metadata, *versioned_columns(), *label_columns(),
    Column("status", String, nullable=False),
    CheckConstraint("status IN ('draft', 'review', 'active', 'suspended', 'archived')", name="status"),
)

branches = Table(
    "branches", metadata, *versioned_columns(), *label_columns(),
    Column("clinic_id", Uuid, ForeignKey(clinics.c.id), nullable=False),
    Column("status", String, nullable=False),
    UniqueConstraint("clinic_id", "id"),
    CheckConstraint("status IN ('active', 'suspended', 'archived')", name="status"),
)

memberships = Table(
    "clinic_memberships", metadata, *versioned_columns(),
    Column("clinic_id", Uuid, ForeignKey(clinics.c.id), nullable=False),
    Column("user_id", Uuid, ForeignKey(users.c.id), nullable=False, index=True),
    Column("status", String, nullable=False),
    Column("auth_version", Integer, nullable=False, server_default=text("1")),
    Column("display_name", String, nullable=False),
    Column("public_staff_ref", Uuid, nullable=False, server_default=text("gen_random_uuid()")),
    UniqueConstraint("clinic_id", "user_id", "id"),
    UniqueConstraint("clinic_id", "public_staff_ref"),
    CheckConstraint("status IN ('invited', 'active', 'suspended', 'revoked')", name="status"),
    CheckConstraint("auth_version > 0", name="positive_auth_version"),
    CheckConstraint("btrim(display_name) <> ''", name="nonblank_name"),
)
Index("uq_clinic_memberships_open", memberships.c.clinic_id, memberships.c.user_id,
      unique=True, postgresql_where=memberships.c.status != "revoked")


def authority_columns():
    return (
        Column("code", String, nullable=False, unique=True),
        Column("scope", String, nullable=False),
        Column("enabled", Boolean, nullable=False, server_default=text("true")),
        CheckConstraint("scope IN ('platform', 'clinic', 'patient')", name="scope"),
    )


roles = Table(
    "roles", metadata, *versioned_columns(), *authority_columns(),
    Column("labels", JSONB, nullable=False),
    CheckConstraint(
        "code IN ('platform_super_admin', 'platform_support', 'clinic_owner', 'clinic_manager', "
        "'doctor', 'receptionist', 'accountant', 'patient')", name="matrix_code",
    ),
    CheckConstraint(
        "CASE WHEN code IN ('platform_super_admin', 'platform_support') THEN scope = 'platform' "
        "WHEN code = 'patient' THEN scope = 'patient' ELSE scope = 'clinic' END",
        name="matrix_scope",
    ),
    CheckConstraint(
        "jsonb_typeof(labels) = 'object' AND labels ?& ARRAY['ar', 'en'] AND "
        "jsonb_typeof(labels->'ar') = 'string' AND jsonb_typeof(labels->'en') = 'string' AND "
        "length(labels->>'ar') BETWEEN 1 AND 128 AND length(labels->>'en') BETWEEN 1 AND 128",
        name="bilingual_labels",
    ),
)

permissions = Table(
    "permissions", metadata, *versioned_columns(), *authority_columns(),
    CheckConstraint("code = 'roster.read' AND scope = 'clinic'", name="directory_operation"),
)

role_permissions = Table(
    "role_permissions", metadata, *versioned_columns(),
    Column("role_id", Uuid, ForeignKey(roles.c.id), nullable=False),
    Column("permission_id", Uuid, ForeignKey(permissions.c.id), nullable=False, index=True),
    Column("valid_from", DateTime(timezone=True), nullable=False),
    Column("valid_until", DateTime(timezone=True)),
    UniqueConstraint("role_id", "permission_id", "valid_from"),
    CheckConstraint("valid_until IS NULL OR valid_until > valid_from", name="ordered_window"),
)
role_permissions.append_constraint(ExcludeConstraint(
    (role_permissions.c.role_id, "="), (role_permissions.c.permission_id, "="),
    (func.tstzrange(role_permissions.c.valid_from, role_permissions.c.valid_until), "&&"),
    name="ex_role_permissions_window",
))

user_roles = Table(
    "user_roles", metadata, *versioned_columns(),
    Column("user_id", Uuid, ForeignKey(users.c.id), nullable=False),
    Column("role_id", Uuid, ForeignKey(roles.c.id), nullable=False, index=True),
    Column("clinic_id", Uuid, ForeignKey(clinics.c.id), nullable=False),
    Column("membership_id", Uuid, nullable=False),
    Column("branch_id", Uuid),
    Column("granted_by", Uuid, ForeignKey(users.c.id), nullable=False, index=True),
    Column("revoked_at", DateTime(timezone=True)),
    ForeignKeyConstraint(
        ["clinic_id", "user_id", "membership_id"],
        [memberships.c.clinic_id, memberships.c.user_id, memberships.c.id],
    ),
    ForeignKeyConstraint(["clinic_id", "branch_id"], [branches.c.clinic_id, branches.c.id]),
    Index("ix_user_roles_membership", "clinic_id", "user_id", "membership_id"),
    Index("ix_user_roles_branch", "clinic_id", "branch_id"),
    Index("ix_user_roles_user", "user_id"),
)
Index("uq_user_roles_live", user_roles.c.user_id, user_roles.c.role_id,
      user_roles.c.clinic_id, user_roles.c.branch_id, unique=True,
      postgresql_nulls_not_distinct=True, postgresql_where=user_roles.c.revoked_at.is_(None))
