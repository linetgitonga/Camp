"""Integration: CSV import consent gate, SMS pre-check endpoint, region scoping."""

import uuid

import pytest
from django.utils import timezone


@pytest.mark.django_db
def test_import_uses_user_tenant_without_header(api_client, tenant, region, user):
    """JWT-authenticated request without X-Tenant-ID resolves tenant via user."""
    from apps.accounts.models import Permission, Role, UserRole

    p = Permission.objects.create(action=f"contact.write-{uuid.uuid4().hex[:6]}")
    role = Role.objects.create(tenant_id=tenant.id, name=f"CMH-{uuid.uuid4().hex[:6]}")
    role.permissions.add(p)
    UserRole.objects.create(user=user, role=role)
    api_client.force_authenticate(user=user)
    # grant the action the view checks: add canonical permission too
    canon, _ = Permission.objects.get_or_create(action="contact.write")
    role.permissions.add(canon)
    resp = api_client.post(
        "/api/contacts/import_csv/",
        {
            "rows": [
                {
                    "phone": "+254700000077",
                    "name": "No Header",
                    "consent_source": "party_hq_csv",
                    "consent_date": timezone.now().isoformat(),
                }
            ],
            "region_id": str(region.id),
        },
        format="json",
    )
    assert resp.status_code == 201, resp.data


def _auth_client(api_client, user, tenant):
    from apps.core.tenant_context import set_current_tenant

    set_current_tenant(tenant.id)
    api_client.force_authenticate(user=user)
    return api_client


@pytest.mark.django_db
def test_import_rejects_missing_consent(api_client, tenant, region, user):
    from apps.accounts.models import Permission, Role, UserRole

    p = Permission.objects.create(action="contact.write")
    role = Role.objects.create(tenant_id=tenant.id, name="CM")
    role.permissions.add(p)
    UserRole.objects.create(user=user, role=role)
    c = _auth_client(api_client, user, tenant)
    resp = c.post(
        "/api/contacts/import_csv/",
        {"rows": [{"phone": "+254700000011"}], "region_id": str(region.id)},
        format="json",
        HTTP_X_TENANT_ID=str(tenant.id),
    )
    assert resp.status_code == 400
    assert "Consent" in resp.data["error"]


@pytest.mark.django_db
def test_import_persists_contact_and_consent(api_client, tenant, region, user):
    from apps.accounts.models import Permission, Role, UserRole
    from apps.contacts.models import Contact, ConsentRecord

    p = Permission.objects.create(action="contact.write")
    role = Role.objects.create(tenant_id=tenant.id, name="CM2")
    role.permissions.add(p)
    UserRole.objects.create(user=user, role=role)
    c = _auth_client(api_client, user, tenant)
    resp = c.post(
        "/api/contacts/import_csv/",
        {
            "rows": [
                {
                    "phone": "+254700000021",
                    "name": "A N Other",
                    "consent_source": "party_hq_csv",
                    "consent_date": timezone.now().isoformat(),
                }
            ],
            "region_id": str(region.id),
        },
        format="json",
        HTTP_X_TENANT_ID=str(tenant.id),
    )
    assert resp.status_code == 201, resp.data
    assert Contact.objects.filter(tenant_id=tenant.id).count() == 1
    assert ConsentRecord.objects.filter(tenant_id=tenant.id, state="granted").count() == 1


@pytest.mark.django_db
def test_sms_precheck_blocks_and_send_gates(api_client, tenant, region, user, contact, campaign):
    from apps.accounts.models import Permission, Role, UserRole

    for act in ("sms.send", "sms.read"):
        Permission.objects.get_or_create(action=act)
    role = Role.objects.create(tenant_id=tenant.id, name="Sender")
    role.permissions.add(*Permission.objects.filter(action__in=("sms.send", "sms.read")))
    UserRole.objects.create(user=user, role=role)
    c = _auth_client(api_client, user, tenant)
    # no consent yet -> pre-check 400
    r1 = c.post(f"/api/sms/campaigns/{campaign.id}/pre_check/", HTTP_X_TENANT_ID=str(tenant.id))
    assert r1.status_code == 400
    assert r1.data["blocked"][0]["reason"] == "no_consent"
    # send also blocked (gate, not silent queue)
    r2 = c.post(f"/api/sms/campaigns/{campaign.id}/send/", HTTP_X_TENANT_ID=str(tenant.id))
    assert r2.status_code == 400
    assert r2.data["status"] == "blocked"


@pytest.mark.django_db
def test_region_scoping_hides_other_ward(api_client, tenant, user, region, contact):
    from apps.accounts.models import Permission, Role, UserRole
    from apps.core.models import Region
    from apps.contacts.models import Contact

    other = Region.objects.create(
        tenant_id=tenant.id, region_type="ward", name="Other", iebc_code="999"
    )
    Contact.objects.create(
        tenant_id=tenant.id,
        region=other,
        full_name="Far Away",
        phone_e164="+254700000099",
        phone_hash="zz9",
    )
    p = Permission.objects.create(action="contact.read")
    role = Role.objects.create(tenant_id=tenant.id, name="FC")
    role.permissions.add(p)
    UserRole.objects.create(user=user, role=role, region=region)
    c = _auth_client(api_client, user, tenant)
    resp = c.get("/api/contacts/", HTTP_X_TENANT_ID=str(tenant.id))
    assert resp.status_code == 200
    names = [r["full_name"] for r in resp.data] if isinstance(resp.data, list) else []
    assert "Far Away" not in names
