from rest_framework import serializers, viewsets

from apps.accounts.permissions import HasAction, TenantScopedMixin
from apps.field.models import CanvassingRecord, WalkList


class WalkListSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalkList
        fields = ["id", "region", "name", "assigned_to"]


class CanvassingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CanvassingRecord
        fields = ["id", "contact", "volunteer", "result", "notes"]


class WalkListViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = WalkList.objects.unscoped().all()
    serializer_class = WalkListSerializer
    permission_classes = [HasAction]
    required_action = "contact.write"

    def get_queryset(self):
        qs = self.scoped_queryset(WalkList)
        user = self.request.user
        if user.is_superuser:
            return qs
        from apps.accounts.models import UserRole

        region_ids = list(
            UserRole.objects.filter(user=user, region__isnull=False).values_list(
                "region_id", flat=True
            )
        )
        if region_ids:
            return qs.filter(region_id__in=region_ids)
        return qs

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        serializer.save(tenant_id=get_current_tenant(), created_by=self.request.user)


class CanvassingViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CanvassingRecord.objects.unscoped().all()
    serializer_class = CanvassingSerializer
    permission_classes = [HasAction]
    required_action = "contact.write"

    def get_queryset(self):
        return self.scoped_queryset(CanvassingRecord)

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        serializer.save(tenant_id=get_current_tenant())
