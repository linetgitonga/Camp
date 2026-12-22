import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0001b_constraints_logs"), ("accounts", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="Contact",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("full_name", models.CharField(max_length=255)),
                ("phone_e164", models.CharField(max_length=20)),
                ("phone_hash", models.CharField(max_length=64)),
                ("support_score", models.SmallIntegerField(default=0)),
                ("last_contacted_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("region", models.ForeignKey(on_delete=models.deletion.RESTRICT, to="core.region")),
            ],
            options={"db_table": "contacts"},
        ),
        migrations.CreateModel(
            name="ConsentRecord",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("channel", models.CharField(max_length=20)),
                ("keyword", models.CharField(blank=True, max_length=50, null=True)),
                ("state", models.CharField(max_length=20)),
                ("consent_source", models.CharField(max_length=255)),
                ("consent_date", models.DateTimeField()),
                ("opt_in_method", models.CharField(blank=True, max_length=50, null=True)),
                ("opt_out_at", models.DateTimeField(blank=True, null=True)),
                ("opt_out_keyword", models.CharField(blank=True, max_length=20, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "contact",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="contacts.contact"),
                ),
                (
                    "captured_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        to="accounts.user",
                    ),
                ),
            ],
            options={"db_table": "consent_records"},
        ),
    ]
