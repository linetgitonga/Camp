import hashlib
import uuid

from django.db import transaction
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasAction, TenantScopedMixin
from apps.contacts.models import ConsentRecord, Contact


class ContactSerializer(serializers.ModelSerializer):
    consent_state = serializers.SerializerMethodField()

    class Meta:
        model = Contact
        fields = ["id", "region", "full_name", "phone_e164", "support_score", "consent_state"]

    def get_consent_state(self, obj):
        rec = (
            ConsentRecord.objects.filter(contact_id=obj.id, channel="sms")
            .order_by("-created_at")
            .first()
        )
        return rec.state if rec else "unknown"


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsentRecord
        fields = ["id", "contact", "channel", "keyword", "state", "consent_source", "consent_date"]


class ContactViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Contact.objects.unscoped().all()
    serializer_class = ContactSerializer
    permission_classes = [HasAction]
    required_action = "contact.read"
    action_permission_map = {
        "create": "contact.write",
        "update": "contact.write",
        "partial_update": "contact.write",
        "destroy": "contact.write",
        "import_csv": "contact.write",
        "consent": "contact.write",
    }

    def get_queryset(self):
        qs = self.scoped_queryset(Contact)
        q = self.request.query_params.get("search")
        if q:
            qs = qs.filter(full_name__icontains=q) | qs.filter(phone_e164__icontains=q)
        region = self.request.query_params.get("region_id")
        if region:
            qs = qs.filter(region_id=region)
        user = self.request.user
        if user.is_superuser or user.has_perm_action("contact.read_all"):
            return qs
        from apps.accounts.models import UserRole

        region_ids = list(
            UserRole.objects.filter(user=user, region__isnull=False).values_list(
                "region_id", flat=True
            )
        )
        if region_ids:
            qs = qs.filter(region_id__in=region_ids)
        elif not user.has_perm_action("contact.read"):
            return qs.none()
        return qs

    def perform_create(self, serializer):
        from apps.core.tenant_context import get_current_tenant

        tid = get_current_tenant()
        phone = serializer.validated_data.get("phone_e164", "")
        serializer.save(
            tenant_id=tid,
            phone_hash=hashlib.sha256(phone.encode()).hexdigest()[:64] or uuid.uuid4().hex,
        )

    @action(detail=False, methods=["post"])
    def import_csv(self, request):
        from apps.core.tenant_context import get_current_tenant

        tid = get_current_tenant()
        if tid is None:
            return Response(
                {"error": "Tenant context required (X-Tenant-ID or tenant login)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        rows = request.data.get("rows", [])
        invalid = []
        for i, r in enumerate(rows):
            if not r.get("consent_source") or not r.get("consent_date"):
                invalid.append({"row": i, "reason": "consent_source and consent_date mandatory"})
            elif not r.get("phone") and not r.get("phone_e164"):
                invalid.append({"row": i, "reason": "phone mandatory"})
        if invalid:
            return Response(
                {
                    "error": "Consent source and date are mandatory for all contacts",
                    "invalid": invalid,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        region_id = request.data.get("region_id")
        created = 0
        with transaction.atomic():
            for r in rows:
                phone = r.get("phone_e164") or r.get("phone")
                dt = parse_datetime(str(r.get("consent_date"))) or timezone.now()
                region = region_id or r.get("region_id")
                contact = (
                    Contact.objects.unscoped()
                    .filter(tenant_id=tid, phone_hash=hashlib.sha256(phone.encode()).hexdigest())
                    .first()
                )
                if contact is None:
                    contact = Contact(
                        tenant_id=tid,
                        region_id=region,
                        full_name=r.get("name") or r.get("full_name") or "",
                        phone_e164=phone,
                        phone_hash=hashlib.sha256(phone.encode()).hexdigest(),
                    )
                    contact.full_clean()
                    contact.save()
                    created += 1
                ConsentRecord.objects.get_or_create(
                    tenant_id=tid,
                    contact=contact,
                    channel=r.get("channel", "sms"),
                    keyword=r.get("keyword") or "IMPORT",
                    defaults={
                        "state": "granted",
                        "consent_source": r["consent_source"],
                        "consent_date": dt,
                        "opt_in_method": r.get("opt_in_method", "import"),
                        "captured_by": request.user if request.user.is_authenticated else None,
                    },
                )
        return Response(
            {"imported": created, "received": len(rows)}, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"])
    def consent(self, request, pk=None):
        contact = self.get_object()
        ser = ConsentSerializer(data={**request.data, "contact": str(contact.id)})
        ser.is_valid(raise_exception=True)
        from apps.core.tenant_context import get_current_tenant

        ser.save(tenant_id=get_current_tenant())
        return Response(ser.data, status=status.HTTP_201_CREATED)
