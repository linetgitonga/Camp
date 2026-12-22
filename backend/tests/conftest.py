"""Fixtures: tenant, users/roles, region hierarchy, contacts, SMS campaign."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.tenant_context import set_current_tenant


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def tenant(db):
    from apps.core.models import Tenant

    t = Tenant.objects.unscoped().create(
        slug=f"t-{uuid.uuid4().hex[:8]}",
        name="Test Tenant",
        campaign_level="county",
        odpc_status="registered",
    )
    set_current_tenant(t.id)
    return t


@pytest.fixture
def region(tenant):
    from apps.core.models import Region

    return Region.objects.create(
        tenant_id=tenant.id, region_type="county", name="Nairobi", iebc_code="047"
    )


@pytest.fixture
def user(tenant):
    from apps.accounts.models import User

    return User.objects.create_user(
        username=f"u-{uuid.uuid4().hex[:6]}",
        email=f"{uuid.uuid4().hex[:8]}@example.com",
        password="pass",
        tenant=tenant,
    )


@pytest.fixture
def contact(tenant, region):
    from apps.contacts.models import Contact

    return Contact.objects.create(
        tenant_id=tenant.id,
        region=region,
        full_name="Jane Doe",
        phone_e164="+254700000001",
        phone_hash="hash1",
        support_score=0,
    )


@pytest.fixture
def granted_consent(tenant, contact):
    from apps.contacts.models import ConsentRecord

    return ConsentRecord.objects.create(
        tenant_id=tenant.id,
        contact=contact,
        channel="sms",
        keyword="GOTV",
        state="granted",
        consent_source="party_hq_csv",
        consent_date=timezone.now() - timedelta(days=30),
        opt_in_method="import",
    )


@pytest.fixture
def campaign(tenant, user):
    from apps.sms.models import SmsCampaign

    return SmsCampaign.objects.create(
        tenant_id=tenant.id,
        name="GOTV",
        message_body="Vote JANE. STOP to opt out.",
        sender_id="TESTKE",
        pre_vetting_submitted_at=timezone.now() - timedelta(hours=72),
        created_by=user,
    )
