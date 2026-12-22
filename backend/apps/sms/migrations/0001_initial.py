import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("contacts", "0001_initial"), ("accounts", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="SmsCampaign",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("message_body", models.TextField()),
                ("sender_id", models.CharField(max_length=50)),
                ("pre_vetting_submitted_at", models.DateTimeField(blank=True, null=True)),
                ("scheduled_send_at", models.DateTimeField(blank=True, null=True)),
                ("actual_send_started_at", models.DateTimeField(blank=True, null=True)),
                ("status", models.CharField(default="draft", max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("is_ai_generated", models.BooleanField(default=False)),
                (
                    "created_by",
                    models.ForeignKey(on_delete=models.deletion.RESTRICT, to="accounts.user"),
                ),
            ],
            options={"db_table": "sms_campaigns"},
        ),
        migrations.CreateModel(
            name="SmsMessage",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("phone_e164", models.CharField(max_length=20)),
                ("status", models.CharField(default="queued", max_length=20)),
                ("blocked_reason", models.CharField(blank=True, max_length=100, null=True)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("delivered_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "campaign",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="sms.smscampaign"),
                ),
                (
                    "contact",
                    models.ForeignKey(on_delete=models.deletion.CASCADE, to="contacts.contact"),
                ),
            ],
            options={"db_table": "sms_messages"},
        ),
        migrations.CreateModel(
            name="SmsInbound",
            fields=[
                ("tenant_id", models.UUIDField(db_index=True)),
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("from_phone", models.CharField(max_length=20)),
                ("body", models.TextField()),
                ("received_at", models.DateTimeField(auto_now_add=True)),
                ("is_opt_out", models.BooleanField(default=False)),
                (
                    "matched_contact",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        to="contacts.contact",
                    ),
                ),
            ],
            options={"db_table": "sms_inbound"},
        ),
    ]
