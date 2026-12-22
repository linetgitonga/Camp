"""Tenant middleware + admin bypass + startup RLS checks (part 2)."""

from __future__ import annotations

import logging
import uuid

from django.conf import settings
from django.db import connection

from apps.core.tenant_context import (
    _bypass_depth,
    get_current_tenant,
    set_current_tenant,
    set_current_user_id,
)

logger = logging.getLogger(__name__)


class TenantMiddleware:
    """Resolve tenant: Subdomain -> JWT claim -> X-Tenant-ID header."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tenant_id = self.resolve(request)
        if tenant_id is not None:
            set_current_tenant(tenant_id)
            user_id = getattr(getattr(request, "user", None), "id", None)
            set_current_user_id(user_id)
            try:
                with connection.cursor() as cur:
                    cur.execute(
                        "SELECT set_config('app.current_tenant', %s, true)", [str(tenant_id)]
                    )
                    if user_id is not None:
                        cur.execute(
                            "SELECT set_config('app.current_user_id', %s, true)", [str(user_id)]
                        )
            except Exception:
                logger.debug("could not SET LOCAL tenant var", exc_info=True)
        return self.get_response(request)

    def resolve(self, request):
        host = request.get_host().split(":")[0] if hasattr(request, "get_host") else ""
        root = getattr(settings, "ROOT_DOMAIN", None)
        if root and host.endswith("." + root):
            slug = host[: -len(root) - 1]
            if slug and slug != "www":
                from apps.core.models import Tenant

                try:
                    return (
                        Tenant.objects.unscoped()
                        .filter(slug=slug)
                        .values_list("id", flat=True)
                        .first()
                    )
                except Exception:
                    pass
        auth = getattr(request, "auth", None)
        for getter in (
            lambda: auth.get("tenant_id") if isinstance(auth, dict) else None,
            lambda: getattr(getattr(auth, "payload", None), "get", lambda *a: None)("tenant_id"),
            lambda: auth["tenant_id"] if hasattr(auth, "__getitem__") else None,
        ):
            try:
                tid = getter()
            except Exception:
                tid = None
            if tid:
                try:
                    return uuid.UUID(str(tid))
                except ValueError:
                    pass
        header = request.META.get("HTTP_X_TENANT_ID") if hasattr(request, "META") else None
        if header:
            try:
                return uuid.UUID(str(header))
            except ValueError:
                pass
        user = getattr(request, "user", None)
        user_tenant = getattr(user, "tenant_id", None)
        if user_tenant and getattr(user, "is_authenticated", False):
            try:
                return uuid.UUID(str(user_tenant))
            except ValueError:
                pass
        return get_current_tenant()


class AdminBypass:
    def __enter__(self):
        _bypass_depth.set(_bypass_depth.get() + 1)
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT set_config('app.bypass_rls', 'on', true)")
        except Exception:
            pass
        return self

    def __exit__(self, *exc):
        _bypass_depth.set(max(0, _bypass_depth.get() - 1))
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT set_config('app.bypass_rls', 'off', true)")
        except Exception:
            pass
        return False


def admin_bypass():
    return AdminBypass()


def check_db_role_no_bypassrls():
    from apps.core.health import check_db_role_no_bypassrls as _check

    return _check()
