from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasAction
from apps.sms.models import SmsCampaign


class SmsCampaignSerializer(serializers.ModelSerializer):
    class Meta:
        model = SmsCampaign
        fields = ["id", "name", "message_body", "sender_id", "status", "pre_vetting_submitted_at"]


class SmsCampaignViewSet(viewsets.ModelViewSet):
    queryset = SmsCampaign.objects.unscoped().all()
    serializer_class = SmsCampaignSerializer
    permission_classes = [HasAction]
    required_action = "sms.send"
    action_permission_map = {
        "list": "sms.read",
        "retrieve": "sms.read",
        "pre_check": "sms.send",
        "send": "sms.send",
        "create": "sms.send",
    }

    def get_queryset(self):
        from apps.core.tenant_context import get_current_tenant

        tid = get_current_tenant()
        qs = SmsCampaign.objects.unscoped().all()
        return qs.filter(tenant_id=tid) if tid is not None else qs

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        serializer.save(tenant_id=get_current_tenant(), created_by=self.request.user)

    def _evaluate(self, campaign):
        from apps.compliance.services import can_send_sms
        from apps.contacts.models import Contact
        from apps.core.models import Tenant

        tenant = Tenant.objects.unscoped().filter(id=campaign.tenant_id).first()
        results = []
        for contact in Contact.objects.filter(tenant_id=campaign.tenant_id)[:500]:
            ok, reason = can_send_sms(campaign=campaign, contact=contact, tenant=tenant)
            results.append({"contact": str(contact.id), "ok": ok, "reason": reason})
        return results

    @action(detail=True, methods=["post"])
    def pre_check(self, request, pk=None):
        campaign = self.get_object()
        results = self._evaluate(campaign)
        blocked = [r for r in results if not r["ok"]]
        if blocked:
            return Response(
                {"ok": False, "blocked": blocked, "checked": len(results)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"ok": True, "checked": len(results)})

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        from apps.core.bus import publish
        from apps.sms.models import SmsMessage

        campaign = self.get_object()
        results = self._evaluate(campaign)
        blocked = [r for r in results if not r["ok"]]
        queued = 0
        for r in results:
            if r["ok"]:
                SmsMessage.objects.get_or_create(
                    tenant_id=campaign.tenant_id,
                    campaign=campaign,
                    contact_id=r["contact"],
                    defaults={"phone_e164": "", "status": "queued"},
                )
                queued += 1
            else:
                SmsMessage.objects.get_or_create(
                    tenant_id=campaign.tenant_id,
                    campaign=campaign,
                    contact_id=r["contact"],
                    defaults={"phone_e164": "", "status": "blocked", "blocked_reason": r["reason"]},
                )
        if blocked:
            campaign.status = "blocked"
            campaign.save(update_fields=["status"])
            publish("message.blocked", campaign.tenant_id, {"campaign_id": str(campaign.id)})
            return Response(
                {"ok": False, "status": "blocked", "blocked": blocked, "queued": queued},
                status=status.HTTP_400_BAD_REQUEST,
            )
        campaign.status = "sending"
        campaign.save(update_fields=["status"])
        publish("message.sent", campaign.tenant_id, {"campaign_id": str(campaign.id)})
        return Response({"ok": True, "status": "sending", "queued": queued})
