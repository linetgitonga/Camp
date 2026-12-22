"""Coverage: module registry, RBAC helpers, Ollama guards, validators, bus gate."""

import uuid

import pytest


def test_validators_and_whatsapp_modes():
    from django.core.exceptions import ValidationError

    from apps.compliance.validators import validate_whatsapp_mode

    assert validate_whatsapp_mode("manual_assist") == "manual_assist"
    with pytest.raises(ValidationError):
        validate_whatsapp_mode("api")
    with pytest.raises(ValidationError):
        validate_whatsapp_mode("broadcast")


def test_ollama_external_blocked_and_redaction():
    from apps.ai.ollama import OllamaClient, redact, sha256

    assert "+2547*******" in redact("call +254712345678 now")
    assert len(sha256("x")) == 64
    client = OllamaClient(base_url="https://api.external.ai")
    with pytest.raises(RuntimeError):
        client.generate_content("hi", tenant_id=uuid.uuid4(), user=None)


@pytest.mark.django_db
def test_ollama_generate_writes_audit(tenant, user):
    from apps.ai.models import AiAuditLog
    from apps.ai.ollama import OllamaClient

    out = OllamaClient().generate_content("Hello", tenant_id=tenant.id, user=user)
    assert out["audit_id"] is not None
    assert AiAuditLog.objects.filter(pk=out["audit_id"], human_reviewed=False).exists()


@pytest.mark.django_db
def test_module_registry_enable_disable(tenant):
    from apps.core.bus import REGISTRY, publish, pump
    from apps.core.modules import ModuleNotDisableable

    assert "contacts" in REGISTRY and "compliance" in REGISTRY
    for name in ("contacts", "consent", "compliance"):
        with pytest.raises(ModuleNotDisableable):
            REGISTRY[name].disable(tenant.id)
    REGISTRY["sms"].disable(tenant.id)
    assert REGISTRY["sms"].status(tenant.id) is False
    REGISTRY["sms"].enable(tenant.id)
    assert REGISTRY["sms"].status(tenant.id) is True
    assert REGISTRY["sms"].health_check()["ok"] is True
    publish("contact.created", tenant.id, {"x": 1})
    assert pump() >= 1


@pytest.mark.django_db
def test_rbac_assign_and_remove(tenant, user):
    from django.core.exceptions import PermissionDenied

    from apps.accounts.models import Permission, Role, UserRole
    from apps.accounts.rbac import assign_role, remove_role

    p = Permission.objects.create(action="contact.read")
    role = Role.objects.create(tenant_id=tenant.id, name="Reader")
    role.permissions.add(p)
    with pytest.raises(PermissionDenied):
        assign_role(user, user, role)
    holder = Role.objects.create(tenant_id=tenant.id, name="Holder")
    holder.permissions.add(p)
    UserRole.objects.create(user=user, role=holder)
    assert assign_role(user, user, role) is True
    assert user.has_perm_action("contact.read") is True
    role.is_protected = True
    role.name = "Super Admin"
    role.save()
    with pytest.raises(PermissionDenied):
        remove_role(user, user, role)


def test_health_check_rejects_bad_config(monkeypatch):
    import apps.core.health as health
    from django.test import override_settings

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a, **k):
            return None

        def fetchone(self):
            return (False, False)

    class Conn:
        def cursor(self):
            return Cur()

    monkeypatch.setattr(health, "connection", Conn())
    with override_settings(WHATSAPP_MODE="api"):
        with pytest.raises(Exception):
            health.check_db_role_no_bypassrls()
    with override_settings(WHATSAPP_MODE="manual_assist", BOUNDARY_SET_DB_SESSION_VAR=False):
        with pytest.raises(Exception):
            health.check_db_role_no_bypassrls()


@pytest.mark.django_db
def test_bus_requires_module_decorator(tenant):
    from django.core.exceptions import PermissionDenied as _PD

    from apps.core.bus import REGISTRY, requires_module
    from apps.core.tenant_context import set_current_tenant

    REGISTRY["sms"].disable(tenant.id)
    set_current_tenant(tenant.id)

    @requires_module("sms")
    def _view(request):
        return "ok"

    with pytest.raises(_PD):
        _view(object())
    REGISTRY["sms"].enable(tenant.id)
    assert _view(object()) == "ok"
