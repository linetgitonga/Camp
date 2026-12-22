import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.tenant_context import TenantModel


from django.contrib.auth.models import UserManager


class UnscopedUserManager(UserManager):
    def unscoped(self):
        return super().get_queryset()


class User(AbstractUser):
    objects = UnscopedUserManager()
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("core.Tenant", null=True, blank=True, on_delete=models.CASCADE)
    email = models.EmailField(unique=True)
    last_login = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def has_perm_action(self, action):
        if self.is_superuser:
            return True
        if UserRole.objects.filter(user=self, role__name="Super Admin").exists():
            return True
        return UserRole.objects.filter(user=self, role__permissions__action=action).exists()

    class Meta:
        db_table = "users"


class Permission(models.Model):
    action = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "permissions"


class Role(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    is_system = models.BooleanField(default=False)
    is_protected = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    permissions = models.ManyToManyField(Permission, through="RolePermission", related_name="roles")

    class Meta:
        db_table = "roles"
        constraints = [
            models.UniqueConstraint(fields=["tenant_id", "id"], name="uq_roles_tenant_id"),
            models.UniqueConstraint(fields=["tenant_id", "name"], name="uq_roles_tenant_name"),
        ]


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        db_table = "role_permissions"
        constraints = [
            models.UniqueConstraint(fields=["role", "permission"], name="uq_role_permission"),
        ]


class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    region = models.ForeignKey("core.Region", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        db_table = "user_roles"
        constraints = [
            models.UniqueConstraint(fields=["user", "role", "region"], name="uq_user_role"),
        ]
