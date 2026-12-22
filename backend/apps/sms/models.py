import uuid

from django.db import models

from apps.core.tenant_context import TenantModel


class SmsCampaign(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    message_body = models.TextField()
    sender_id = models.CharField(max_length=50)
    pre_vetting_submitted_at = models.DateTimeField(null=True, blank=True)
    scheduled_send_at = models.DateTimeField(null=True, blank=True)
    actual_send_started_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        default="draft",
        choices=[
            (s, s)
            for s in (
                "draft",
                "pending_vetting",
                "approved",
                "sending",
                "sent",
                "blocked",
                "cancelled",
            )
        ],
    )
    created_by = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)
    is_ai_generated = models.BooleanField(default=False)

    class Meta:
        db_table = "sms_campaigns"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_smscamp_tenant_id"),
        ]


class SmsMessage(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(SmsCampaign, on_delete=models.CASCADE)
    contact = models.ForeignKey("contacts.Contact", on_delete=models.CASCADE)
    phone_e164 = models.CharField(max_length=20)
    status = models.CharField(
        max_length=20,
        default="queued",
        choices=[(s, s) for s in ("queued", "sent", "delivered", "failed", "blocked", "opted_out")],
    )
    blocked_reason = models.CharField(max_length=100, null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sms_messages"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_smsmsg_tenant_id"),
            models.UniqueConstraint(
                fields=["tenant_id", "campaign", "contact"], name="uq_smsmsg_camp_contact"
            ),
        ]


class SmsInbound(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    from_phone = models.CharField(max_length=20)
    body = models.TextField()
    received_at = models.DateTimeField(auto_now_add=True)
    matched_contact = models.ForeignKey(
        "contacts.Contact", null=True, blank=True, on_delete=models.SET_NULL
    )
    is_opt_out = models.BooleanField(default=False)

    class Meta:
        db_table = "sms_inbound"
