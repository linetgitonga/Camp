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
            name="Volunteer",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("skills", models.JSONField(default=list)),
                ("availability", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=models.deletion.CASCADE, to="accounts.user")),
                ("region", models.ForeignKey(on_delete=models.deletion.RESTRICT, to="core.region")),
            ],
            options={"db_table": "volunteers"},
        ),
        migrations.CreateModel(
            name="WalkList",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("region", models.ForeignKey(on_delete=models.deletion.RESTRICT, to="core.region")),
                (
                    "assigned_to",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        to="field.volunteer",
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(on_delete=models.deletion.RESTRICT, to="accounts.user"),
                ),
            ],
            options={"db_table": "walk_lists"},
        ),
        migrations.CreateModel(
            name="WalkListContact",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("sort_order", models.IntegerField(default=0)),
                (
                    "walk_list",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="field.walklist"),
                ),
                (
                    "contact",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="contacts.contact"),
                ),
            ],
            options={"db_table": "walk_list_contacts"},
        ),
        migrations.CreateModel(
            name="CanvassingRecord",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("result", models.CharField(max_length=20)),
                ("notes", models.TextField(blank=True, default="")),
                ("voice_transcript", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "contact",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="contacts.contact"),
                ),
                (
                    "volunteer",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="field.volunteer"),
                ),
            ],
            options={"db_table": "canvassing_records"},
        ),
    ]
