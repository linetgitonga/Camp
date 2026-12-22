from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class TenantTokenSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["tenant_id"] = str(getattr(user, "tenant_id", "") or "")
        return token
