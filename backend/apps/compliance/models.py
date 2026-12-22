import uuid

from django.db import models

from apps.core.tenant_context import TenantModel


class BreachIncident(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    detected_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    severity = models.CharField(max_length=20)
    affected_records_count = models.IntegerField(default=0)
    description = models.TextField()
    odpc_notified_at = models.DateTimeField(null=True, blank=True)
    odpc_reference = models.CharField(max_length=100, blank=True, default="")
    status = models.CharField(max_length=20, default="open")

    class Meta:
        db_table = "breach_incidents"


class ComplianceTicket(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    raised_by = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    reason = models.TextField()
    status = models.CharField(max_length=20, default="open")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "compliance_tickets"
