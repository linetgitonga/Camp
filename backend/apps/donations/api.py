from rest_framework import serializers, viewsets

from apps.accounts.permissions import HasAction
from apps.donations.models import Donation


class DonationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Donation
        fields = ["id", "donor_name", "amount_kes", "mpesa_reference", "received_at"]


class DonationViewSet(viewsets.ModelViewSet):
    queryset = Donation.objects.unscoped().all()
    serializer_class = DonationSerializer
    permission_classes = [HasAction]
    required_action = "contact.read"

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        serializer.save(tenant_id=get_current_tenant(), recorded_by=self.request.user)
