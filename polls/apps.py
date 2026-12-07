from django.apps import AppConfig
from django.db.models.signals import post_migrate


class PollsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "polls"
    verbose_name = "Anketler"

    def ready(self):
        from .security import enable_row_level_security

        post_migrate.connect(enable_row_level_security, sender=self)
