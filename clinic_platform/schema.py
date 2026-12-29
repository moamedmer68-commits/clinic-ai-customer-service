"""SQLAlchemy metadata for the separately migrated workplace directory."""

from sqlalchemy import CheckConstraint, Column, DateTime, Integer, MetaData, Uuid, text

metadata = MetaData(naming_convention={
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s",
    "pk": "pk_%(table_name)s",
})


def record_columns():
    return (
        Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


def versioned_columns():
    return (
        *record_columns(),
        Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
        Column("version", Integer, nullable=False, server_default=text("1")),
        CheckConstraint("version > 0", name="positive_version"),
    )
