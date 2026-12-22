from rest_framework.permissions import BasePermission


class HasAction(BasePermission):
    action = ""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        perm = self._required(request, view)
        return request.user.has_perm_action(perm)

    def _required(self, request, view):
        method_map = getattr(view, "action_permission_map", None)
        if method_map:
            key = getattr(view, "action", None) or request.method
            if key in method_map:
                return method_map[key]
        return getattr(view, "required_action", self.action) or ""


class TenantScopedMixin:
    def scoped_queryset(self, model):
        from apps.core.tenant_context import get_current_tenant

        tid = get_current_tenant()
        qs = model.objects.unscoped().all()
        if tid is not None:
            qs = qs.filter(tenant_id=tid)
        return qs
