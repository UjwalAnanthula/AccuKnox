from django.apps import AppConfig


class SignalsDemoConfig(AppConfig):
    name = 'signals_demo'

    def ready(self):
        # Importing the module connects the @receiver functions.
        from . import signals  # noqa: F401
