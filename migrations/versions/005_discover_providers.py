"""Expose current verified previews to the Feature 007 anonymous read service."""

from importlib import import_module


revision = "005_discover_providers"
down_revision = "004_verify_clinic_directory"
branch_labels = None
depends_on = None


def upgrade():
    db, schema, runtime, _owner = import_module("migrations.versions.004_verify_clinic_directory")._target()
    db.exec_driver_sql(f"""
        CREATE FUNCTION catalog_current_previews() RETURNS SETOF jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, {schema}, pg_temp AS $$
        DECLARE
            clinic_ref uuid;
            effective_at timestamptz := statement_timestamp();
        BEGIN
            FOR clinic_ref IN
                SELECT id FROM clinics WHERE status = 'active' ORDER BY id
            LOOP
                BEGIN
                    RETURN NEXT directory_public_preview(clinic_ref, 'en-EG', effective_at);
                EXCEPTION WHEN raise_exception THEN
                    IF SQLERRM <> 'not_found' THEN RAISE; END IF;
                END;
            END LOOP;
            RETURN;
        END
        $$;
        REVOKE ALL ON FUNCTION catalog_current_previews() FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION catalog_current_previews() TO {runtime};
    """)


def downgrade():
    db, _schema, _runtime, _owner = import_module("migrations.versions.004_verify_clinic_directory")._target()
    db.exec_driver_sql("DROP FUNCTION catalog_current_previews()")
