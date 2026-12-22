import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial"), ("accounts", "0001_initial")]
    operations = [
        migrations.AddConstraint(
            model_name="region",
            constraint=models.UniqueConstraint(
                fields=("tenant_id", "id"), name="uq_regions_tenant_id"
            ),
        ),
        migrations.CreateModel(
            name="RegionClosure",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("tenant_id", models.UUIDField(db_index=True)),
                ("depth", models.IntegerField()),
                (
                    "ancestor",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="closure_ancestors",
                        to="core.region",
                    ),
                ),
                (
                    "descendant",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="closure_descendants",
                        to="core.region",
                    ),
                ),
            ],
            options={"db_table": "region_closures"},
        ),
        migrations.CreateModel(
            name="AuditLog",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("tenant_id", models.UUIDField(db_index=True)),
                ("action", models.CharField(max_length=100)),
                ("object_type", models.CharField(blank=True, max_length=50, null=True)),
                ("object_id", models.UUIDField(blank=True, null=True)),
                ("ip_address", models.GenericIPAddressField(blank=True, null=True)),
                ("user_agent", models.TextField(blank=True, default="")),
                ("outcome", models.CharField(max_length=20)),
                ("metadata", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "user",
                    models.ForeignKey(
                        null=True, on_delete=models.deletion.SET_NULL, to="accounts.user"
                    ),
                ),
            ],
            options={"db_table": "audit_log"},
        ),
        migrations.CreateModel(
            name="EventBusOutbox",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("event_type", models.CharField(max_length=100)),
                ("payload", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"db_table": "event_bus_outbox"},
        ),
        migrations.CreateModel(
            name="TenantModuleState",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("module_name", models.CharField(max_length=50)),
                ("enabled", models.BooleanField(default=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "updated_by",
                    models.ForeignKey(
                        null=True, on_delete=models.deletion.SET_NULL, to="accounts.user"
                    ),
                ),
            ],
            options={"db_table": "tenant_module_state"},
        ),
    ]
