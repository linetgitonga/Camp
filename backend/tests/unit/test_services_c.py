"""Coverage top-ups: tenant auth context, contact search/consent-state, pump no-op."""

import uuid

import pytest


@pytest.mark.django_db
def test_tenant_auth_sets_context_from_token(tenant, user, monkeypatch):
    from apps.core import tenant_auth as ta
    from apps.core.tenant_context import get_current_tenant, set_current_tenant

    set_current_tenant(None)

    class Req:
        pass

    token = {"tenant_id": str(tenant.id)}
    monkeypatch.setattr(ta.JWTAuthentication, "authenticate", lambda self, req: (user, token))
    out = ta.TenantJWTAuthentication().authenticate(Req())
    assert out == (user, token)
    assert get_current_tenant() == tenant.id

    # anonymous / no-token path returns None
    monkeypatch.setattr(ta.JWTAuthentication, "authenticate", lambda self, req: None)
    set_current_tenant(None)
    assert ta.TenantJWTAuthentication().authenticate(Req()) is None


@pytest.mark.django_db
def test_contact_search_and_consent_state(
    api_client, tenant, region, user, contact, granted_consent
):
    from apps.accounts.models import Permission, Role, UserRole

    p, _ = Permission.objects.get_or_create(action="contact.read")
    role = Role.objects.create(tenant_id=tenant.id, name=f"SR-{uuid.uuid4().hex[:6]}")
    role.permissions.add(p)
    UserRole.objects.create(user=user, role=role)
    api_client.force_authenticate(user=user)
    from apps.core.tenant_context import set_current_tenant

    set_current_tenant(tenant.id)
    resp = api_client.get("/api/contacts/?search=Jane")
    assert resp.status_code == 200
    assert any(r["consent_state"] == "granted" for r in resp.data)
    resp2 = api_client.get("/api/contacts/?search=nomatchxyz")
    assert resp2.status_code == 200


@pytest.mark.django_db
def test_pump_no_pending(tenant):
    from apps.core.bus import pump

    assert pump() == 0
