from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.accounts.jwt import TenantTokenSerializer


class TenantTokenView(TokenObtainPairView):
    serializer_class = TenantTokenSerializer


class MeView(APIView):
    def get(self, request):
        perms = []
        if request.user.is_authenticated:
            from apps.accounts.models import UserRole

            perms = list(
                UserRole.objects.filter(user=request.user).values_list(
                    "role__permissions__action", flat=True
                )
            )
        return Response(
            {
                "id": str(getattr(request.user, "id", None)),
                "tenant_id": str(getattr(request.user, "tenant_id", None)),
                "permissions": sorted(set(filter(None, perms))),
            }
        )


class UserSerializer(serializers.Serializer):
    pass
