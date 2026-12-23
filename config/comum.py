"""O que mais de um app usa."""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404, HttpResponse
from django.utils.http import content_disposition_header
from django.utils.text import slugify


def entregar(arquivo, tipo, *, nome=None, anexo=False):
    """Entrega um arquivo de `media/`. O caminho vem do banco, nunca do visitante."""
    if settings.NGINX_ENTREGA:
        # O Nginx acrescenta o nosniff e responde 404 se o arquivo sumiu.
        resposta = HttpResponse(content_type=tipo)
        resposta["X-Accel-Redirect"] = f"/_enviados/{arquivo.name}"
    else:
        try:
            conteudo = arquivo.open("rb")
        except FileNotFoundError:
            raise Http404 from None
        resposta = FileResponse(conteudo, content_type=tipo)
        resposta["X-Content-Type-Options"] = "nosniff"
    if nome:
        resposta["Content-Disposition"] = content_disposition_header(anexo, nome)
    return resposta


def gravar_com_slug(item, titulo, reserva):
    """Grava o item, novo ou não, com um slug livre feito do título."""
    base = slugify(titulo)[:60] or reserva
    outros = type(item).objects.exclude(pk=item.pk)
    # Outro pedido pode pegar o mesmo slug: tenta de novo.
    for restam in reversed(range(5)):
        item.slug, n = base, 1
        while outros.filter(slug=item.slug).exists():
            n += 1
            item.slug = f"{base}-{n}"
        try:
            with transaction.atomic():
                item.save()
            return item
        except IntegrityError:
            if not restam:
                raise
