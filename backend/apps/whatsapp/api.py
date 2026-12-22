from rest_framework import serializers, viewsets

from apps.accounts.permissions import HasAction
from apps.whatsapp.models import WhatsappGroup


class WhatsappGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = WhatsappGroup
        fields = ["id", "name", "purpose", "member_count", "admin_contact", "status"]


class WhatsappGroupViewSet(viewsets.ModelViewSet):
    queryset = WhatsappGroup.objects.unscoped().all()
    serializer_class = WhatsappGroupSerializer
    permission_classes = [HasAction]
    required_action = "contact.read"

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        serializer.save(tenant_id=get_current_tenant())
