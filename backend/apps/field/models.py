import uuid

from django.db import models

from apps.core.tenant_context import TenantModel


class Volunteer(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE)
    region = models.ForeignKey("core.Region", on_delete=models.RESTRICT)
    skills = models.JSONField(default=list)
    availability = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "volunteers"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_vol_tenant_id"),
            models.UniqueConstraint(fields=["tenant_id", "user"], name="uq_vol_tenant_user"),
        ]


class WalkList(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    region = models.ForeignKey("core.Region", on_delete=models.RESTRICT)
    name = models.CharField(max_length=255)
    assigned_to = models.ForeignKey(Volunteer, null=True, blank=True, on_delete=models.SET_NULL)
    created_by = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "walk_lists"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_walk_tenant_id"),
        ]


class WalkListContact(models.Model):
    walk_list = models.ForeignKey(WalkList, on_delete=models.CASCADE)
    contact = models.ForeignKey("contacts.Contact", on_delete=models.CASCADE)
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = "walk_list_contacts"
        constraints = [
            models.UniqueConstraint(fields=["walk_list", "contact"], name="uq_walk_contact"),
        ]


class CanvassingRecord(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contact = models.ForeignKey("contacts.Contact", on_delete=models.CASCADE)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE)
    result = models.CharField(
        max_length=20,
        choices=[
            ("support", "support"),
            ("oppose", "oppose"),
            ("undecided", "undecided"),
            ("not_home", "not_home"),
        ],
    )
    notes = models.TextField(blank=True, default="")
    voice_transcript = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "canvassing_records"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_canv_tenant_id"),
        ]
