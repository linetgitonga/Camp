"""Service-layer coverage: consent, breach, opt-out, review gate."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone


@pytest.mark.django_db
def test_can_contact_true_and_false(tenant, region):
    from apps.compliance.services import can_contact
    from apps.contacts.models import Contact, ConsentRecord

    c = Contact.objects.create(
        tenant_id=tenant.id,
        region=region,
        full_name="No Consent",
        phone_e164="+254711111111",
        phone_hash="nc1",
    )
    assert can_contact(c) is False
    ConsentRecord.objects.create(
        tenant_id=tenant.id,
        contact=c,
        channel="sms",
        keyword="GOTV",
        state="granted",
        consent_source="src",
        consent_date=timezone.now() - timedelta(days=1),
    )
    assert can_contact(c) is True


@pytest.mark.django_db
def test_create_breach_incident_template(tenant):
    from apps.compliance.services import create_breach_incident

    incident, text = create_breach_incident(tenant, "bulk export anomaly", affected=120)
    assert incident.affected_records_count == 120
    assert "72h" in text and str(incident.id) in text


@pytest.mark.django_db
def test_record_opt_out_unknown_phone(tenant):
    from apps.compliance.services import record_opt_out

    assert record_opt_out(tenant, "+254799999999", "STOP") == 0


@pytest.mark.django_db
def test_require_human_review_sets_fields(tenant, user):
    from apps.ai.models import AiAuditLog
    from apps.compliance.services import require_human_review

    row = AiAuditLog.objects.create(
        tenant_id=tenant.id,
        user=user,
        module="content_gen",
        action_type="generate_draft",
        input_hash="a" * 64,
        output_hash="b" * 64,
        model_version="llama3.1:8b",
        correlation_id=uuid.uuid4(),
    )
    out = require_human_review(row.id, user)
    assert out.human_reviewed is True and out.human_reviewer_id == user.id
