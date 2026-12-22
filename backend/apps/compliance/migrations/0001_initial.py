import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="BreachIncident",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("detected_at", models.DateTimeField()),
                ("confirmed_at", models.DateTimeField(blank=True, null=True)),
                ("severity", models.CharField(max_length=20)),
                ("affected_records_count", models.IntegerField(default=0)),
                ("description", models.TextField()),
                ("odpc_notified_at", models.DateTimeField(blank=True, null=True)),
                ("odpc_reference", models.CharField(blank=True, default="", max_length=100)),
                ("status", models.CharField(default="open", max_length=20)),
            ],
            options={"db_table": "breach_incidents"},
        ),
        migrations.CreateModel(
            name="ComplianceTicket",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("reason", models.TextField()),
                ("status", models.CharField(default="open", max_length=20)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                (
                    "raised_by",
                    models.ForeignKey(on_delete=models.deletion.RESTRICT, to="accounts.user"),
                ),
            ],
            options={"db_table": "compliance_tickets"},
        ),
    ]
