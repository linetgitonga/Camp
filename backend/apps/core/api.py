from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasAction
from apps.core.bus import REGISTRY
from apps.core.models import Tenant


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["id", "slug", "name", "campaign_level", "odpc_status", "status"]


class TenantViewSet(viewsets.ModelViewSet):
    queryset = Tenant.objects.unscoped().all()
    serializer_class = TenantSerializer
    permission_classes = [HasAction]
    required_action = "tenant.manage"


class ModuleViewSet(viewsets.ViewSet):
    permission_classes = [HasAction]
    required_action = "module.configure"

    def list(self, request, tenant_pk=None):
        from apps.core.tenant_context import get_current_tenant

        tid = get_current_tenant()
        return Response(
            [{"name": m.name, "enabled": m.status(tid) if tid else True} for m in REGISTRY.values()]
        )

    @action(detail=False, methods=["post"])
    def toggle(self, request, tenant_pk=None):
        from apps.core.tenant_context import get_current_tenant

        tid = get_current_tenant()
        mod = REGISTRY.get(request.data.get("module"))
        if not mod:
            return Response({"error": "unknown module"}, status=400)
        try:
            if request.data.get("enabled"):
                mod.enable(tid)
            else:
                mod.disable(tid)
        except Exception as exc:
            return Response({"error": str(exc)}, status=400)
        return Response({"name": mod.name, "enabled": mod.status(tid)})
