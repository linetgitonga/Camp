"""Event bus: publish to outbox, pump to subscribers (part 2)."""

from django.utils import timezone

from apps.core.modules import (
    AiContentModule,
    AiSentimentModule,
    ComplianceModule,
    ConsentModule,
    ContactModule,
    DonationModule,
    EventModule,
    SmsModule,
    VolunteerModule,
    WhatsappModule,
)

REGISTRY = {
    m.name: m
    for m in [
        ContactModule(),
        ConsentModule(),
        SmsModule(),
        WhatsappModule(),
        AiSentimentModule(),
        AiContentModule(),
        VolunteerModule(),
        EventModule(),
        DonationModule(),
        ComplianceModule(),
    ]
}


def publish(event_type, tenant_id, payload=None):
    from apps.core.models import EventBusOutbox

    return EventBusOutbox.objects.create(
        tenant_id=tenant_id, event_type=event_type, payload=payload or {}
    )


def pump(limit=100):
    from apps.core.models import EventBusOutbox

    pending = list(
        EventBusOutbox.objects.unscoped()
        .filter(processed_at__isnull=True)
        .order_by("created_at")[:limit]
    )
    for row in pending:
        for module in REGISTRY.values():
            try:
                module.on_event(
                    {
                        "type": row.event_type,
                        "tenant_id": str(row.tenant_id),
                        "payload": row.payload,
                    }
                )
            except Exception:
                continue
        row.processed_at = timezone.now()
        row.save(update_fields=["processed_at"])
    return len(pending)


def requires_module(name):
    from functools import wraps

    from django.core.exceptions import PermissionDenied

    from apps.core.tenant_context import get_current_tenant

    def deco(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            tenant_id = get_current_tenant()
            if tenant_id and not REGISTRY[name].status(tenant_id):
                raise PermissionDenied(f"Module '{name}' is disabled for this tenant.")
            return view(request, *args, **kwargs)

        return inner

    return deco
