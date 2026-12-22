from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasAction
from apps.events.models import Event


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = ["id", "region", "name", "event_date", "location_text", "capacity"]


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.unscoped().all()
    serializer_class = EventSerializer
    permission_classes = [HasAction]
    required_action = "contact.read"

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        serializer.save(tenant_id=get_current_tenant(), created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def rsvp(self, request, pk=None):
        from apps.events.models import EventRsvp

        event = self.get_object()
        contact_id = request.data.get("contact_id")
        status = request.data.get("rsvp_status", "yes")
        if not contact_id:
            return Response({"error": "contact_id required"}, status=400)
        rsvp, _ = EventRsvp.objects.update_or_create(
            tenant_id=event.tenant_id,
            event=event,
            contact_id=contact_id,
            defaults={"rsvp_status": status},
        )
        return Response({"id": str(rsvp.id), "rsvp_status": rsvp.rsvp_status})
