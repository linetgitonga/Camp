import uuid

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.tenant_context import TenantModel


class WhatsappGroup(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    purpose = models.TextField(blank=True, default="")
    member_count = models.SmallIntegerField(default=0)
    admin_contact = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(
        max_length=20, default="active", choices=[("active", "active"), ("archived", "archived")]
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "whatsapp_groups"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_wagroup_tenant_id"),
            models.CheckConstraint(check=models.Q(member_count__lte=32), name="ck_wagroup_size"),
        ]

    def clean(self):
        if self.member_count and self.member_count > 32:
            raise ValidationError("WhatsApp group member_count must be <= 32.")
