import uuid

from django.db import models

from apps.core.tenant_context import TenantModel


class Donation(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contact = models.ForeignKey(
        "contacts.Contact", null=True, blank=True, on_delete=models.SET_NULL
    )
    donor_name = models.CharField(max_length=255)
    amount_kes = models.DecimalField(max_digits=12, decimal_places=2)
    mpesa_reference = models.CharField(max_length=50, null=True, blank=True)
    received_at = models.DateTimeField()
    recorded_by = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "donations"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_don_tenant_id"),
            models.CheckConstraint(check=models.Q(amount_kes__gt=0), name="ck_don_amount"),
        ]
