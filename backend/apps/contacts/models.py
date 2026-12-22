import uuid

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.tenant_context import TenantModel, get_current_tenant


class Contact(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    region = models.ForeignKey("core.Region", on_delete=models.RESTRICT)
    full_name = models.CharField(max_length=255)
    phone_e164 = models.CharField(max_length=20)
    phone_hash = models.CharField(max_length=64)
    support_score = models.SmallIntegerField(default=0)
    last_contacted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "contacts"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_contacts_tenant_id"),
            models.UniqueConstraint(
                fields=["tenant_id", "phone_hash"], name="uq_contacts_tenant_phone"
            ),
            models.CheckConstraint(
                check=models.Q(support_score__gte=-5, support_score__lte=5),
                name="ck_contact_score",
            ),
        ]

    def clean(self):
        if self.region_id and self.tenant_id and self.region.tenant_id != self.tenant_id:
            raise ValidationError("Contact region belongs to a different tenant.")

    def save(self, *args, **kwargs):
        self.full_clean(exclude=["tenant_id"] if not self.tenant_id else [])
        if not self.tenant_id:
            self.tenant_id = get_current_tenant()
        super().save(*args, **kwargs)


class ConsentRecord(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE)
    channel = models.CharField(
        max_length=20,
        choices=[("sms", "sms"), ("whatsapp_manual", "whatsapp_manual"), ("voice", "voice")],
    )
    keyword = models.CharField(max_length=50, null=True, blank=True)
    state = models.CharField(
        max_length=20,
        choices=[("granted", "granted"), ("withdrawn", "withdrawn"), ("unknown", "unknown")],
    )
    consent_source = models.CharField(max_length=255)
    consent_date = models.DateTimeField()
    opt_in_method = models.CharField(max_length=50, null=True, blank=True)
    opt_out_at = models.DateTimeField(null=True, blank=True)
    opt_out_keyword = models.CharField(max_length=20, null=True, blank=True)
    captured_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "consent_records"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_consent_tenant_id"),
            models.UniqueConstraint(
                fields=["tenant_id", "contact", "channel", "keyword"], name="uq_consent_channel"
            ),
        ]
