"""Unit tests for can_send_sms gates + opt-out + RBAC anti-escalation + review gate."""

from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core.exceptions import PermissionDenied
from django.utils import timezone


def _noon_nairobi():
    return (
        timezone.now()
        .astimezone(ZoneInfo("Africa/Nairobi"))
        .replace(hour=12, minute=0, second=0, microsecond=0)
    )


@pytest.mark.django_db
def test_send_ok(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms

    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (True, "ok")


@pytest.mark.django_db
def test_odpc_pending_blocks(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms

    tenant.odpc_status = "pending"
    tenant.save()
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "odpc_not_registered")


@pytest.mark.django_db
def test_no_consent_blocks(tenant, contact, campaign):
    from apps.compliance.services import can_send_sms

    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert reason == "no_consent" and not ok


@pytest.mark.django_db
def test_opt_out_blocks_and_record_opt_out(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms, record_opt_out

    assert record_opt_out(tenant, "+254700000001", "STOP") >= 1
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "no_consent")


@pytest.mark.django_db
def test_outside_hours_blocks(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms

    night = _noon_nairobi().replace(hour=22)
    ok, reason = can_send_sms(tenant, contact, campaign, now=night)
    assert (ok, reason) == (False, "outside_hours")


@pytest.mark.django_db
def test_pre_vetting_blocks(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms

    campaign.pre_vetting_submitted_at = timezone.now() - timedelta(hours=1)
    campaign.save()
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "pre_vetting_pending")


@pytest.mark.django_db
def test_missing_sender_blocks(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms

    campaign.sender_id = ""
    campaign.save()
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "no_sender_id")


@pytest.mark.django_db
def test_missing_optout_keyword_blocks(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms

    campaign.message_body = "Vote JANE tomorrow"
    campaign.save()
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "missing_opt_out_keyword")


@pytest.mark.django_db
def test_daily_limit_blocks(tenant, contact, granted_consent, campaign):
    from apps.compliance.services import can_send_sms
    from apps.sms.models import SmsMessage

    for _ in range(2):
        SmsMessage.objects.create(
            tenant_id=tenant.id,
            campaign=campaign,
            contact=contact,
            phone_e164=contact.phone_e164,
            status="sent",
        )
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "daily_limit")


@pytest.mark.django_db
def test_ai_review_gate(tenant, contact, granted_consent, campaign, user):
    from apps.ai.models import AiAuditLog
    from apps.compliance.services import can_send_sms, require_human_review

    campaign.is_ai_generated = True
    campaign.save()
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (False, "ai_review_pending")
    audit = AiAuditLog.objects.create(
        tenant_id=tenant.id,
        user=user,
        module="content_gen",
        action_type="generate_draft",
        input_hash="a" * 64,
        output_hash="b" * 64,
        model_version="llama3.1:8b",
        correlation_id=campaign.id,
    )
    require_human_review(audit.id, user)
    ok, reason = can_send_sms(tenant, contact, campaign, now=_noon_nairobi())
    assert (ok, reason) == (True, "ok")


@pytest.mark.django_db
def test_whatsapp_api_rejected():
    from apps.compliance.validators import validate_whatsapp_mode

    with pytest.raises(Exception):
        validate_whatsapp_mode("api")
    assert validate_whatsapp_mode("manual_assist") == "manual_assist"


@pytest.mark.django_db
def test_rbac_anti_escalation(tenant, user):
    from apps.accounts.models import Permission, Role
    from apps.accounts.rbac import assign_role

    p = Permission.objects.create(action="sms.send")
    role = Role.objects.create(tenant_id=tenant.id, name="Sender")
    role.permissions.add(p)
    with pytest.raises(PermissionDenied):
        assign_role(user, user, role)


@pytest.mark.django_db
def test_cannot_remove_final_super_admin(tenant, user):
    from apps.accounts.models import Role, UserRole
    from apps.accounts.rbac import remove_role

    sa = Role.objects.create(tenant_id=tenant.id, name="Super Admin", is_protected=True)
    assert UserRole.objects.count() >= 0
    UserRole.objects.create(user=user, role=sa)
    with pytest.raises(PermissionDenied):
        remove_role(user, user, sa)
