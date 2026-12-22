"""RLS: enable + force on tenant tables, helper fn, append-only revokes."""

from django.db import migrations

TABLES = [
    "regions",
    "region_closures",
    "event_bus_outbox",
    "tenant_module_state",
    "roles",
    "contacts",
    "consent_records",
    "sms_campaigns",
    "sms_messages",
    "sms_inbound",
    "whatsapp_groups",
    "volunteers",
    "walk_lists",
    "canvassing_records",
    "events",
    "event_rsvps",
    "donations",
    "ai_audit_log",
    "sentiment_batches",
    "breach_incidents",
    "compliance_tickets",
]

FORWARD = (
    """
CREATE OR REPLACE FUNCTION boundary_current_tenant_id() RETURNS UUID AS $$
BEGIN
    RETURN current_setting('app.current_tenant')::UUID;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""
    + "\n".join(
        f"""
ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;
ALTER TABLE {t} FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON {t};
CREATE POLICY tenant_isolation ON {t}
    USING (tenant_id = boundary_current_tenant_id())
    WITH CHECK (tenant_id = boundary_current_tenant_id());
"""
        for t in TABLES
    )
    + """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN
        REVOKE UPDATE, DELETE ON audit_log FROM app_role;
        REVOKE UPDATE, DELETE ON ai_audit_log FROM app_role;
    END IF;
END $$;
"""
)

BACKWARD = "\n".join(f"DROP POLICY IF EXISTS tenant_isolation ON {t};" for t in TABLES)


FN_SQL = """
CREATE OR REPLACE FUNCTION boundary_current_tenant_id() RETURNS UUID AS $$
BEGIN
    RETURN current_setting('app.current_tenant')::UUID;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""

REVOKE_SQL = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN
        REVOKE UPDATE, DELETE ON audit_log FROM app_role;
        REVOKE UPDATE, DELETE ON ai_audit_log FROM app_role;
    END IF;
END $$;
"""


def _apply(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        cur.execute(FN_SQL)
        for t in TABLES:
            cur.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;")
            cur.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY;")
            cur.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t};")
            cur.execute(
                f"CREATE POLICY tenant_isolation ON {t} "
                "USING (tenant_id = boundary_current_tenant_id()) "
                "WITH CHECK (tenant_id = boundary_current_tenant_id());"
            )
        cur.execute(REVOKE_SQL)


def _backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        for t in TABLES:
            cur.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t};")


class Migration(migrations.Migration):
    dependencies = [("core", "0001b_constraints_logs")]
    operations = [migrations.RunPython(_apply, _backwards)]
