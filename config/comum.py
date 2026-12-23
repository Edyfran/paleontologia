"""O que mais de um app usa."""

import re
import uuid
from decimal import ROUND_HALF_UP, Decimal

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404, HttpResponse
from django.utils.http import content_disposition_header
from django.utils.text import slugify
from django.views.decorators.cache import cache_control

# O que é retirado do ar ou ocultado precisa sumir no pedido seguinte.
sem_copia_velha = cache_control(no_cache=True)

_NUMERO = r"(-?[0-9]+(?:\.[0-9]+)?)"
_COORDENADAS = re.compile(rf"{_NUMERO}\s*,\s*{_NUMERO}")
_CASAS = Decimal("0.000001")
_EXEMPLO = "-6.123456, -38.654321"


class CampoDeCoordenadas(forms.CharField):
    """ "latitude, longitude" em um campo só. Vale como par de `Decimal`."""

    def __init__(self, **kwargs):
        ajuda = f"Latitude e longitude, como o Google Maps copia. Exemplo: {_EXEMPLO}"
        kwargs = {
            "label": "Coordenadas",
            "max_length": 80,
            "help_text": ajuda,
        } | kwargs
        super().__init__(**kwargs)

    def clean(self, value):
        texto = super().clean(value)
        erro = forms.ValidationError(
            "Escreva a latitude (de -90 a 90) e a longitude (de -180 a 180), "
            f"com ponto nas casas decimais. Exemplo: {_EXEMPLO}"
        )
        achado = _COORDENADAS.fullmatch(texto)
        if not achado:
            raise erro
        latitude, longitude = Decimal(achado[1]), Decimal(achado[2])
        if abs(latitude) > 90 or abs(longitude) > 180:
            raise erro
        return tuple(v.quantize(_CASAS, ROUND_HALF_UP) for v in (latitude, longitude))


def e_id(valor):
    """Um UUID escrito do jeito que o portal grava."""
    try:
        return isinstance(valor, str) and str(uuid.UUID(valor)) == valor
    except ValueError:
        return False


def apagar_depois(*campos):
    """Tira os arquivos do disco quando a transação terminar."""
    for campo in campos:
        if campo:
            armazenamento, nome = campo.storage, campo.name
            transaction.on_commit(
                lambda a=armazenamento, n=nome: a.delete(n), robust=True
            )


def pagina(request, itens, por_pagina, parametro="page"):
    """A página pedida no endereço. Número inválido cai na primeira ou na última."""
    return Paginator(itens, por_pagina).get_page(request.GET.get(parametro))


def mudancas_para_o_log(item, campos):
    """Nomes dos campos, nunca os valores. Só a opção de ocultar diz sim ou não."""
    mudancas = []
    for campo in campos:
        if campo == "ocultar_coordenadas":
            valor = "sim" if item.ocultar_coordenadas else "não"
            mudancas.append(f"ocultar coordenadas: {valor}")
        elif campo in ("latitude", "longitude"):
            mudancas.append("coordenadas")
        else:
            mudancas.append(str(item._meta.get_field(campo).verbose_name))
    return ", ".join(dict.fromkeys(mudancas))


def avisar_escondidos(request, nomes):
    """Depois de desfazer a ligação entre um local e um sítio do Dinotour."""
    if nomes:
        messages.warning(
            request,
            "A ligação escondia as coordenadas, e elas continuam ocultas em: "
            f"{', '.join(nomes)}. Para mostrá-las, desligue a opção de ocultar no "
            "cadastro.",
        )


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
