from django.apps import AppConfig
from django.db.models.signals import post_delete, post_save


class CatalogoConfig(AppConfig):
    name = "catalogo"
    verbose_name = "Catálogo"

    def ready(self):
        """Tudo o que pode mudar um PDF pede a atualização.

        `pedir` confere depois se algo público mudou mesmo.
        """
        from contas.models import Perfil, Usuario, Vinculo

        from .models import Categoria, Credito, Portfolio

        for modelo in (Perfil, Portfolio, Categoria, Credito, Vinculo, Usuario):
            post_save.connect(_mudou, sender=modelo)
            post_delete.connect(_mudou, sender=modelo)


def _mudou(sender, update_fields=None, raw=False, **kwargs):
    # Cada entrada no painel grava `last_login`.
    if raw or (update_fields and set(update_fields) == {"last_login"}):
        return
    from . import pdf

    pdf.pedir()
