from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasAction
from apps.compliance.models import BreachIncident
from apps.core.models import AuditLog


class BreachSerializer(serializers.ModelSerializer):
    class Meta:
        model = BreachIncident
        fields = ["id", "severity", "status", "description"]


class AuditSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "action", "outcome", "created_at"]


class ComplianceViewSet(viewsets.ViewSet):
    permission_classes = [HasAction]
    required_action = "contact.read"

    def list(self, request):
        from apps.core.tenant_context import get_current_tenant
        from apps.core.models import Tenant

        tid = get_current_tenant()
        t = Tenant.objects.unscoped().filter(id=tid).first() if tid else None
        return Response({"odpc_status": getattr(t, "odpc_status", None)})


class BreachViewSet(viewsets.ModelViewSet):
    queryset = BreachIncident.objects.unscoped().all()
    serializer_class = BreachSerializer
    permission_classes = [HasAction]
    required_action = "contact.read"


class AuditViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.unscoped().all()
    serializer_class = AuditSerializer
    permission_classes = [HasAction]
    required_action = "contact.read"

    @action(detail=False, methods=["get"])
    def status(self, request):
        return Response({"ok": True})
