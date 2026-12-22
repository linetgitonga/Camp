from django.apps import AppConfig
from django.core.exceptions import ImproperlyConfigured


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

    def ready(self):
        from django.conf import settings

        if settings.WHATSAPP_MODE == "api":
            raise ImproperlyConfigured("whatsapp.mode='api' is prohibited.")
