import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="AiAuditLog",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("module", models.CharField(max_length=50)),
                ("action_type", models.CharField(max_length=50)),
                ("input_hash", models.CharField(max_length=64)),
                ("output_hash", models.CharField(max_length=64)),
                ("model_version", models.CharField(max_length=50)),
                ("prompt_version", models.CharField(blank=True, max_length=50, null=True)),
                ("human_reviewed", models.BooleanField(default=False)),
                ("human_reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("correlation_id", models.UUIDField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=models.deletion.RESTRICT, to="accounts.user")),
                (
                    "human_reviewer",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        related_name="ai_reviews",
                        to="accounts.user",
                    ),
                ),
            ],
            options={"db_table": "ai_audit_log"},
        ),
        migrations.CreateModel(
            name="SentimentAnalysisBatch",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("source", models.CharField(max_length=100)),
                ("status", models.CharField(default="pending", max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "uploaded_by",
                    models.ForeignKey(on_delete=models.deletion.RESTRICT, to="accounts.user"),
                ),
            ],
            options={"db_table": "sentiment_batches"},
        ),
        migrations.CreateModel(
            name="SentimentResult",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("text_hash", models.CharField(max_length=64)),
                ("sentiment_label", models.CharField(max_length=20)),
                ("confidence", models.FloatField()),
                ("themes", models.JSONField(default=list)),
                (
                    "batch",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE, to="ai.sentimentanalysisbatch"
                    ),
                ),
            ],
            options={"db_table": "sentiment_results"},
        ),
    ]
