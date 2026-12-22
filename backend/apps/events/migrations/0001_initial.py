import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ("contacts", "0001_initial"),
        ("core", "0001b_constraints_logs"),
        ("accounts", "0001_initial"),
    ]
    operations = [
        migrations.CreateModel(
            name="Event",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("event_date", models.DateTimeField()),
                ("location_text", models.TextField(blank=True, default="")),
                ("capacity", models.IntegerField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("region", models.ForeignKey(on_delete=models.deletion.RESTRICT, to="core.region")),
                (
                    "created_by",
                    models.ForeignKey(on_delete=models.deletion.RESTRICT, to="accounts.user"),
                ),
            ],
            options={"db_table": "events"},
        ),
        migrations.CreateModel(
            name="EventRsvp",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("rsvp_status", models.CharField(max_length=20)),
                ("checked_in_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("event", models.ForeignKey(on_delete=models.deletion.CASCADE, to="events.event")),
                (
                    "contact",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="contacts.contact"),
                ),
            ],
            options={"db_table": "event_rsvps"},
        ),
    ]
