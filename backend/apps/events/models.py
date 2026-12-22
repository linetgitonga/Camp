import uuid

from django.db import models

from apps.core.tenant_context import TenantModel


class Event(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    region = models.ForeignKey("core.Region", on_delete=models.RESTRICT)
    name = models.CharField(max_length=255)
    event_date = models.DateTimeField()
    location_text = models.TextField(blank=True, default="")
    capacity = models.IntegerField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "events"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_event_tenant_id"),
        ]


class EventRsvp(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    contact = models.ForeignKey("contacts.Contact", on_delete=models.CASCADE)
    rsvp_status = models.CharField(
        max_length=20, choices=[("yes", "yes"), ("no", "no"), ("maybe", "maybe")]
    )
    checked_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_rsvps"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_rsvp_tenant_id"),
            models.UniqueConstraint(
                fields=["tenant_id", "event", "contact"], name="uq_rsvp_event_contact"
            ),
        ]
