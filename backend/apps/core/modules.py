"""Pluggable module registry + event bus outbox (part 1)."""


class ModuleNotDisableable(Exception):
    pass


class CampaignModule:
    name = ""
    version = "1.0.0"

    def enable(self, tenant_id):
        from apps.core.models import TenantModuleState

        TenantModuleState.objects.update_or_create(
            tenant_id=tenant_id, module_name=self.name, defaults={"enabled": True}
        )

    def disable(self, tenant_id):
        from apps.core.models import TenantModuleState

        TenantModuleState.objects.update_or_create(
            tenant_id=tenant_id, module_name=self.name, defaults={"enabled": False}
        )

    def status(self, tenant_id):
        from apps.core.models import TenantModuleState

        row = TenantModuleState.objects.filter(tenant_id=tenant_id, module_name=self.name).first()
        return row.enabled if row else True

    def health_check(self):
        return {"module": self.name, "ok": True}

    def on_event(self, event):
        return None


class ContactModule(CampaignModule):
    name = "contacts"

    def disable(self, tenant_id):
        raise ModuleNotDisableable("ContactModule cannot be disabled.")


class ConsentModule(CampaignModule):
    name = "consent"

    def disable(self, tenant_id):
        raise ModuleNotDisableable("ConsentModule cannot be disabled.")


class SmsModule(CampaignModule):
    name = "sms"


class WhatsappModule(CampaignModule):
    name = "whatsapp"


class AiSentimentModule(CampaignModule):
    name = "ai_sentiment"


class AiContentModule(CampaignModule):
    name = "ai_content"


class VolunteerModule(CampaignModule):
    name = "volunteers"


class EventModule(CampaignModule):
    name = "events"


class DonationModule(CampaignModule):
    name = "donations"


class ComplianceModule(CampaignModule):
    name = "compliance"

    def disable(self, tenant_id):
        raise ModuleNotDisableable("ComplianceModule cannot be disabled.")
