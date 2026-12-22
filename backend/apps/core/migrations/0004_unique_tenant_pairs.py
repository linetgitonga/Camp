"""Add UNIQUE(tenant_id, id) on every tenant table (required for composite FKs + RLS)."""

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


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        for t in TABLES:
            cur.execute(
                f"ALTER TABLE {t} DROP CONSTRAINT IF EXISTS uq_{t}_tenant_id; "
                f"ALTER TABLE {t} ADD CONSTRAINT uq_{t}_tenant_id UNIQUE (tenant_id, id);"
            )


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        for t in TABLES:
            cur.execute(f"ALTER TABLE {t} DROP CONSTRAINT IF EXISTS uq_{t}_tenant_id;")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("ai", "0001_initial"),
        ("compliance", "0001_initial"),
        ("contacts", "0001_initial"),
        ("core", "0002_rls_policies"),
        ("donations", "0001_initial"),
        ("events", "0001_initial"),
        ("field", "0001_initial"),
        ("sms", "0001_initial"),
        ("whatsapp", "0001_initial"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
