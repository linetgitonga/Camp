"""Compliance gates: can_send_sms, can_contact, opt-out, breach, human review."""

from __future__ import annotations

from datetime import time as dtime
from datetime import timedelta
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

OPT_OUT_KEYWORDS = ("STOP", "ONDOKA", "ACHA")
NAIROBI = ZoneInfo("Africa/Nairobi")


def _now_nairobi(now=None):
    now = now or timezone.now()
    return now.astimezone(NAIROBI)


def can_send_sms(tenant, contact, campaign, now=None):
    """Return (ok, reason). Enforces ODPC/consent/vetting/window/sender/limit/review."""
    from apps.ai.models import AiAuditLog
    from apps.contacts.models import ConsentRecord
    from apps.sms.models import SmsMessage

    now = now or timezone.now()
    if getattr(settings, "ODPC_GATE_ENABLED", True) and tenant.odpc_status != "registered":
        return False, "odpc_not_registered"
    ok_consent = ConsentRecord.objects.filter(
        tenant_id=tenant.id,
        contact_id=contact.id,
        channel="sms",
        state="granted",
        opt_out_at__isnull=True,
    ).exists()
    if not ok_consent:
        return False, "no_consent"
    if not campaign.pre_vetting_submitted_at or (
        now - campaign.pre_vetting_submitted_at
    ) < timedelta(hours=48):
        return False, "pre_vetting_pending"
    local = _now_nairobi(now)
    if not (dtime(8, 0) <= local.time() <= dtime(18, 0)):
        return False, "outside_hours"
    if not campaign.sender_id:
        return False, "no_sender_id"
    body = (campaign.message_body or "").upper()
    if not any(k in body for k in OPT_OUT_KEYWORDS):
        return False, "missing_opt_out_keyword"
    day_start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(dt_timezone.utc)
    sent_today = SmsMessage.objects.filter(
        tenant_id=tenant.id,
        contact_id=contact.id,
        created_at__gte=day_start,
        status__in=("queued", "sent", "delivered"),
    ).count()
    if sent_today >= 2:
        return False, "daily_limit"
    if campaign.is_ai_generated:
        reviewed = AiAuditLog.objects.filter(
            tenant_id=tenant.id, correlation_id=campaign.id, human_reviewed=True
        ).exists()
        if not reviewed:
            return False, "ai_review_pending"
    return True, "ok"


def can_contact(contact):
    from apps.contacts.models import ConsentRecord

    return ConsentRecord.objects.filter(
        tenant_id=contact.tenant_id,
        contact_id=contact.id,
        state="granted",
        opt_out_at__isnull=True,
    ).exists()


def record_opt_out(tenant, phone, keyword):
    from django.utils import timezone as tz

    from apps.contacts.models import ConsentRecord, Contact

    try:
        contact = Contact.objects.get(tenant_id=tenant.id, phone_e164=phone)
    except Contact.DoesNotExist:
        return 0
    updated = ConsentRecord.objects.filter(
        tenant_id=tenant.id, contact_id=contact.id, state="granted"
    ).update(state="withdrawn", opt_out_at=tz.now(), opt_out_keyword=keyword)
    from apps.core.bus import publish

    publish("contact.opted_out", tenant.id, {"contact_id": str(contact.id), "keyword": keyword})
    return updated


def create_breach_incident(tenant, description, affected=0, severity="high"):
    from apps.compliance.models import BreachIncident

    incident = BreachIncident.objects.create(
        tenant_id=tenant.id,
        detected_at=timezone.now(),
        severity=severity,
        affected_records_count=affected,
        description=description,
        status="open",
    )
    deadline = incident.detected_at + timedelta(hours=72)
    return incident, (
        f"ODPC notification due by {deadline.isoformat()} (72h). "
        f"Incident {incident.id}: {description}"
    )


def require_human_review(ai_audit_id, reviewer):
    from django.utils import timezone as tz

    from apps.ai.models import AiAuditLog

    row = AiAuditLog.objects.get(pk=ai_audit_id)
    row.human_reviewed = True
    row.human_reviewer = reviewer
    row.human_reviewed_at = tz.now()
    row.save(update_fields=["human_reviewed", "human_reviewer", "human_reviewed_at"])
    return row
