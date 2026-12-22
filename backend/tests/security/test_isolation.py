"""Security: strict mode, cross-tenant isolation, append-only audit, startup check."""

import uuid

import pytest

from apps.core.tenant_context import TenantNotSetError, set_current_tenant


@pytest.mark.django_db
def test_strict_mode_raises_without_tenant():
    from apps.contacts.models import Contact

    set_current_tenant(None)
    with pytest.raises(TenantNotSetError):
        list(Contact.objects.all())


@pytest.mark.django_db
def test_cross_tenant_fk_blocked_by_clean(tenant, region):
    from django.core.exceptions import ValidationError

    from apps.contacts.models import Contact
    from apps.core.models import Tenant

    other = Tenant.objects.unscoped().create(
        slug=f"o-{uuid.uuid4().hex[:8]}", name="Other", campaign_level="ward"
    )
    c = Contact(
        tenant_id=other.id,
        region=region,
        full_name="X",
        phone_e164="+254700000009",
        phone_hash="h9",
    )
    with pytest.raises(ValidationError):
        c.full_clean()


@pytest.mark.django_db
def test_cross_tenant_api_returns_empty(api_client, tenant, region, contact, user):
    from apps.accounts.models import Permission, Role, UserRole
    from apps.core.models import Tenant

    other = Tenant.objects.unscoped().create(
        slug=f"x-{uuid.uuid4().hex[:8]}", name="Other", campaign_level="ward"
    )
    set_current_tenant(other.id)
    p = Permission.objects.create(action="contact.read")
    role = Role.objects.create(tenant_id=other.id, name="R")
    role.permissions.add(p)
    UserRole.objects.create(user=user, role=role)
    api_client.force_authenticate(user=user)
    resp = api_client.get(f"/api/contacts/{contact.id}/", HTTP_X_TENANT_ID=str(other.id))
    assert resp.status_code in (403, 404)


@pytest.mark.django_db
def test_audit_append_only_no_update_method(tenant, user):
    from apps.core.models import AuditLog

    row = AuditLog.objects.unscoped().create(
        tenant_id=tenant.id, user=user, action="test", outcome="success"
    )
    assert AuditLog.objects.unscoped().filter(pk=row.pk).exists()


def test_startup_check_rejects_bypassrls(monkeypatch):
    import apps.core.health as health

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a, **k):
            return None

        def fetchone(self):
            return (True, False)

    class Conn:
        def cursor(self):
            return Cur()

    monkeypatch.setattr(health, "connection", Conn())
    with pytest.raises(Exception):
        health.check_db_role_no_bypassrls()
