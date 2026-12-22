"""FORCE RLS + tenant policy on audit_log (was missing from 0002 TABLES)."""

from django.db import migrations


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        cur.execute("ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;")
        cur.execute("ALTER TABLE audit_log FORCE ROW LEVEL SECURITY;")
        cur.execute("DROP POLICY IF EXISTS tenant_isolation ON audit_log;")
        cur.execute(
            "CREATE POLICY tenant_isolation ON audit_log "
            "USING (tenant_id = boundary_current_tenant_id()) "
            "WITH CHECK (tenant_id = boundary_current_tenant_id());"
        )
        cur.execute(
            "DO $$ BEGIN "
            "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN "
            "REVOKE UPDATE, DELETE ON audit_log FROM app_role; "
            "REVOKE UPDATE, DELETE ON ai_audit_log FROM app_role; "
            "END IF; END $$;"
        )


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        cur.execute("DROP POLICY IF EXISTS tenant_isolation ON audit_log;")


class Migration(migrations.Migration):
    dependencies = [("core", "0003_composite_fks")]
    operations = [migrations.RunPython(forwards, backwards)]
