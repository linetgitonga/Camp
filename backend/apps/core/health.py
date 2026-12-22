"""Startup/CI health checks: DB role must not have BYPASSRLS/SUPERUSER."""

from django.core.exceptions import ImproperlyConfigured
from django.db import connection


def check_db_role_no_bypassrls():
    from django.conf import settings

    with connection.cursor() as cur:
        cur.execute("SELECT rolbypassrls, rolsuper FROM pg_roles WHERE rolname = current_user")
        row = cur.fetchone()
        if row and (row[0] or row[1]):
            raise ImproperlyConfigured("DB role has BYPASSRLS/SUPERUSER; RLS void.")
    if not getattr(settings, "BOUNDARY_SET_DB_SESSION_VAR", True):
        raise ImproperlyConfigured("BOUNDARY_SET_DB_SESSION_VAR must be True.")
    if getattr(settings, "WHATSAPP_MODE", "manual_assist") == "api":
        raise ImproperlyConfigured("whatsapp.mode='api' is prohibited.")
