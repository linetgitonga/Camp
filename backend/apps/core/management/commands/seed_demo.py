"""Seed demo tenant + admin + region for smoke tests. Idempotent."""

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Seed demo tenant/user/region for smoke tests"

    def handle(self, *args, **options):
        from apps.accounts.models import Permission, Role, User, UserRole
        from apps.core.models import Tenant, Region
        from apps.core.tenant_context import set_current_tenant

        tenant, _ = Tenant.objects.unscoped().get_or_create(
            slug="demo",
            defaults={
                "name": "Demo Campaign",
                "campaign_level": "county",
                "odpc_status": "registered",
            },
        )
        set_current_tenant(tenant.id)
        region, _ = Region.objects.get_or_create(
            tenant_id=tenant.id,
            iebc_code="047",
            defaults={"region_type": "county", "name": "Nairobi"},
        )
        user, created = User.objects.unscoped().get_or_create(
            email="admin@demo.test", defaults={"username": "demo-admin", "tenant": tenant}
        )
        if created:
            user.set_password("demo1234")
            user.tenant = tenant
            user.save()
        for action in ("contact.read", "contact.write", "sms.read", "sms.send"):
            perm, _ = Permission.objects.get_or_create(action=action)
        role, _ = Role.objects.get_or_create(tenant_id=tenant.id, name="Tenant Admin")
        role.permissions.add(
            *Permission.objects.filter(
                action__in=("contact.read", "contact.write", "sms.read", "sms.send")
            )
        )
        UserRole.objects.get_or_create(user=user, role=role, region=None)
        self.stdout.write(
            self.style.SUCCESS(f"seeded tenant={tenant.id} user={user.email} region={region.id}")
        )
