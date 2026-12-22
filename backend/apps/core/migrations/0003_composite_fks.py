"""Composite FKs (tenant_id, fk) -> parent(tenant_id, id). Postgres-only; skipped on sqlite."""

from django.db import migrations

PAIRS = [
    ("contacts", "region_id", "regions"),
    ("consent_records", "contact_id", "contacts"),
    ("sms_messages", "campaign_id", "sms_campaigns"),
    ("sms_messages", "contact_id", "contacts"),
    ("volunteers", "region_id", "regions"),
    ("walk_lists", "region_id", "regions"),
    ("canvassing_records", "contact_id", "contacts"),
    ("events", "region_id", "regions"),
    ("event_rsvps", "event_id", "events"),
    ("event_rsvps", "contact_id", "contacts"),
    ("donations", "contact_id", "contacts"),
]


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        for table, col, parent in PAIRS:
            name = f"fk_{table}_{col}_tenant"
            cur.execute(
                f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}; "
                f"ALTER TABLE {table} ADD CONSTRAINT {name} "
                f"FOREIGN KEY (tenant_id, {col}) REFERENCES {parent}(tenant_id, id) "
                f"ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED;"
            )


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        for table, col, parent in PAIRS:
            cur.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS fk_{table}_{col}_tenant;")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("ai", "0001_initial"),
        ("compliance", "0001_initial"),
        ("contacts", "0001_initial"),
        ("core", "0004_unique_tenant_pairs"),
        ("donations", "0001_initial"),
        ("events", "0001_initial"),
        ("field", "0001_initial"),
        ("sms", "0001_initial"),
        ("whatsapp", "0001_initial"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
