"""Audit middleware: log mutating requests; mask phone numbers."""

import logging
import re


logger = logging.getLogger(__name__)
PHONE_RE = re.compile(r"(\+2547)\d{4}(\d{4})")


def mask_phone(text):
    return PHONE_RE.sub(r"\1****\2", str(text))


class AuditLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            try:
                from apps.core.models import AuditLog
                from apps.core.tenant_context import get_current_tenant

                tenant_id = get_current_tenant()
                if tenant_id is not None:
                    AuditLog.objects.unscoped().create(
                        tenant_id=tenant_id,
                        user=request.user
                        if getattr(request.user, "is_authenticated", False)
                        else None,
                        action=f"{request.method} {mask_phone(request.path)}",
                        object_type="http_request",
                        outcome="blocked"
                        if response.status_code == 403
                        else ("failure" if response.status_code >= 400 else "success"),
                        metadata={"status": response.status_code},
                    )
            except Exception:
                logger.debug("audit log write failed", exc_info=True)
        return response
