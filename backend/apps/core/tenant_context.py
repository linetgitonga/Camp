"""Tenant context + manager (django-boundary equivalent, part 1)."""

from __future__ import annotations

import contextvars
import uuid

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

_current_tenant: contextvars.ContextVar = contextvars.ContextVar("current_tenant", default=None)
_current_user: contextvars.ContextVar = contextvars.ContextVar("current_user", default=None)
_bypass_depth: contextvars.ContextVar = contextvars.ContextVar("bypass_depth", default=0)


class TenantNotSetError(ImproperlyConfigured):
    pass


def set_current_tenant(tenant_id):
    if tenant_id is not None and not isinstance(tenant_id, uuid.UUID):
        tenant_id = uuid.UUID(str(tenant_id))
    _current_tenant.set(tenant_id)
    return tenant_id


def get_current_tenant():
    return _current_tenant.get()


def set_current_user_id(user_id):
    _current_user.set(user_id)


def get_current_user_id():
    return _current_user.get()


class TenantManager(models.Manager):
    def get_queryset(self):
        qs = super().get_queryset()
        tenant_id = get_current_tenant()
        strict = getattr(settings, "BOUNDARY_STRICT_MODE", True)
        if tenant_id is None:
            if strict and _bypass_depth.get() == 0:
                raise TenantNotSetError("Tenant context is not set (strict mode).")
            return qs
        return qs.filter(tenant_id=tenant_id)

    def unscoped(self):
        return super().get_queryset()

    def create(self, **kwargs):
        if kwargs.get("tenant_id") is None:
            tenant_id = get_current_tenant()
            if tenant_id is None:
                raise TenantNotSetError("Cannot create tenant-scoped object without tenant.")
            kwargs["tenant_id"] = tenant_id
        return super().create(**kwargs)

    def bulk_create(self, objs, **kwargs):
        tenant_id = get_current_tenant()
        for obj in objs:
            if getattr(obj, "tenant_id", None) is None:
                if tenant_id is None:
                    raise TenantNotSetError("bulk_create without tenant in strict mode.")
                obj.tenant_id = tenant_id
        return super().bulk_create(objs, **kwargs)


class UnscopedManager(models.Manager):
    def unscoped(self):
        return super().get_queryset()


class TenantModel(models.Model):
    tenant_id = models.UUIDField(db_index=True)

    objects = TenantManager()

    class Meta:
        abstract = True
