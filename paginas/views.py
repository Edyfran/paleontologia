import logging

from django.db import Error, connection
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from acoes import areas

log = logging.getLogger(__name__)

# Enquanto o portal não é traduzido. Não prometem data.
SEM_TRADUCAO = {
    "en": {
        "titulo": "The English version is not ready yet",
        "texto": "For now, all content on this website is available in Portuguese.",
        "voltar": "Go to the Portuguese version",
    },
    "es": {
        "titulo": "La versión en español aún no está lista",
        "texto": "Por ahora, todo el contenido del sitio está disponible en portugués.",
        "voltar": "Ir a la versión en portugués",
    },
}


@require_safe
def inicio(request):
    return render(request, "paginas/inicio.html", {"areas": areas.secoes()})


@require_safe
def sem_traducao(request, idioma):
    contexto = {"idioma": idioma, **SEM_TRADUCAO[idioma]}
    return render(request, "paginas/idioma.html", contexto)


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
