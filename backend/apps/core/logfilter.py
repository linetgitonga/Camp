"""Logging filter injecting tenant_id/user_id (defaults) so the JSON formatter never KeyErrors."""

import logging


class RequestContextFilter(logging.Filter):
    def filter(self, record):
        # Lazy imports: this module loads during logging-config evaluation,
        # before the app registry is ready (models cannot be imported yet).
        try:
            from apps.core.tenant_context import get_current_tenant, get_current_user_id

            tid = get_current_tenant()
        except Exception:
            tid = None
        try:
            uid = get_current_user_id()
        except Exception:
            uid = None
        record.tenant_id = str(tid) if tid else "-"
        record.user_id = str(uid) if uid else "-"
        return True
