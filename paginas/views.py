import logging

from django.db import Error, connection
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from acoes import areas

log = logging.getLogger(__name__)


@require_safe
def inicio(request):
    return render(request, "paginas/inicio.html", {"areas": areas.secoes()})


@never_cache
@require_safe
def saude(request):
    """Responde 200 se o banco atende e 503 se não. Nunca diz o motivo."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Error as erro:
        # Só o tipo do erro: a mensagem traz endereço e usuário do banco.
        log.warning("Banco indisponível (%s).", type(erro).__name__)
        return HttpResponse(
            "indisponível", status=503, content_type="text/plain; charset=utf-8"
        )
    return HttpResponse("ok", content_type="text/plain; charset=utf-8")
