"""JWT authentication that resolves tenant context + RLS session var post-auth."""

import uuid

from django.db import connection
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.core.tenant_context import get_current_tenant, set_current_tenant


class TenantJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        tid = get_current_tenant()
        if tid is None:
            raw = None
            try:
                raw = token.get("tenant_id") or token.get("tenant")
            except Exception:
                raw = None
            if raw is None:
                try:
                    raw = token["tenant_id"]
                except Exception:
                    raw = None
            if raw is None:
                raw = getattr(getattr(user, "tenant", None), "id", None) or getattr(
                    user, "tenant_id", None
                )
            if raw is not None:
                try:
                    tid = uuid.UUID(str(raw))
                except (ValueError, AttributeError):
                    tid = None
        if tid is not None:
            set_current_tenant(tid)
            try:
                with connection.cursor() as cur:
                    cur.execute("SELECT set_config('app.current_tenant', %s, true)", [str(tid)])
                    if getattr(user, "id", None) is not None:
                        cur.execute(
                            "SELECT set_config('app.current_user_id', %s, true)",
                            [str(user.id)],
                        )
            except Exception:
                pass
        return (user, token)
