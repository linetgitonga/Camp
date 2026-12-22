"""Config validators: WhatsApp mode lock."""

from django.core.exceptions import ValidationError


def validate_whatsapp_mode(mode):
    if mode == "api":
        raise ValidationError('whatsapp.mode="api" is prohibited for political campaigns.')
    if mode != "manual_assist":
        raise ValidationError('whatsapp.mode must be "manual_assist".')
    return mode
