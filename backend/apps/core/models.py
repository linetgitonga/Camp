import uuid

from django.db import models

from apps.core.tenant_context import TenantManager, TenantModel, UnscopedManager


class Tenant(models.Model):
    objects = UnscopedManager()
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=63, unique=True)
    name = models.CharField(max_length=255)
    campaign_level = models.CharField(
        max_length=20,
        choices=[
            ("county", "county"),
            ("constituency", "constituency"),
            ("ward", "ward"),
            ("national", "national"),
        ],
    )
    odpc_status = models.CharField(
        max_length=20,
        default="pending",
        choices=[
            ("pending", "pending"),
            ("registered", "registered"),
            ("expired", "expired"),
            ("revoked", "revoked"),
        ],
    )
    odpc_registration_no = models.CharField(max_length=100, blank=True, default="")
    odpc_expires_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        default="active",
        choices=[
            ("active", "active"),
            ("suspended", "suspended"),
            ("pending_deletion", "pending_deletion"),
        ],
    )
    deletion_scheduled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantManager()

    class Meta:
        db_table = "tenants"


class Region(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, db_column="parent_id"
    )
    region_type = models.CharField(
        max_length=20,
        choices=[
            ("county", "county"),
            ("constituency", "constituency"),
            ("ward", "ward"),
            ("polling_station", "polling_station"),
        ],
    )
    name = models.CharField(max_length=255)
    iebc_code = models.CharField(max_length=20, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "regions"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_regions_tenant_id"),
            models.UniqueConstraint(
                fields=["tenant_id", "iebc_code"], name="uq_regions_tenant_iebc"
            ),
        ]


class RegionClosure(TenantModel):
    ancestor = models.ForeignKey(Region, on_delete=models.CASCADE, related_name="closure_ancestors")
    descendant = models.ForeignKey(
        Region, on_delete=models.CASCADE, related_name="closure_descendants"
    )
    depth = models.IntegerField()

    class Meta:
        db_table = "region_closures"
        constraints = [
            models.UniqueConstraint(fields=["ancestor", "descendant"], name="pk_region_closures"),
        ]


class AuditLog(models.Model):
    objects = UnscopedManager()
    id = models.BigAutoField(primary_key=True)
    tenant_id = models.UUIDField(db_index=True)
    user = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=50, null=True, blank=True)
    object_id = models.UUIDField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    outcome = models.CharField(
        max_length=20,
        choices=[("success", "success"), ("failure", "failure"), ("blocked", "blocked")],
    )
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_log"


class EventBusOutbox(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "event_bus_outbox"


class TenantModuleState(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module_name = models.CharField(max_length=50)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL)

    class Meta:
        db_table = "tenant_module_state"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant_id", "module_name"], name="uq_module_tenant_name"
            ),
        ]
