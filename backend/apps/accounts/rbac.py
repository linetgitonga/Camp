"""RBAC service layer with anti-escalation (transaction + SELECT FOR UPDATE)."""

from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.accounts.models import Role, UserRole


def actor_actions(actor):
    if actor.is_superuser:
        return None  # all
    if UserRole.objects.filter(user=actor, role__name="Super Admin").exists():
        return None
    return set(
        UserRole.objects.filter(user=actor).values_list("role__permissions__action", flat=True)
    )


def assign_role(actor, target_user, role):
    """Assign role to user; actor must hold every permission of the role."""
    if role.name == "Super Admin" or role.is_protected:
        if not (
            actor.is_superuser
            or UserRole.objects.filter(user=actor, role__name="Super Admin").exists()
        ):
            raise PermissionDenied("Only Super Admin can assign Super Admin/protected roles.")
    with transaction.atomic():
        locked = Role.objects.select_for_update().get(pk=role.pk)
        if not (
            actor.is_superuser
            or UserRole.objects.filter(user=actor, role__name="Super Admin").exists()
        ):
            held = actor_actions(actor) or set()
            need = set(locked.permissions.values_list("action", flat=True))
            if not need.issubset(held):
                raise PermissionDenied("You cannot grant permissions you do not hold.")
        UserRole.objects.get_or_create(user=target_user, role=locked)
    return True


def remove_role(actor, target_user, role):
    if role.name == "Super Admin":
        remaining = UserRole.objects.filter(role__name="Super Admin").exclude(user=target_user)
        if not remaining.exists():
            raise PermissionDenied("Cannot remove final Super Admin.")
    with transaction.atomic():
        UserRole.objects.filter(user=target_user, role=role).delete()
    return True
