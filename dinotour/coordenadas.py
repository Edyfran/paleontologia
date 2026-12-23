"""Quem pode ver as coordenadas de um sítio ou de um local.

Toda resposta pública que as mostre, ou que entregue um arquivo que possa
trazê-las, pergunta aqui.
"""

from django.db.models import Q

from turismo.models import Local

from .models import Sitio


def sitios_ocultos():
    """A regra: o próprio sítio ou algum local ligado a ele as esconde."""
    return Sitio.objects.filter(
        Q(ocultar_coordenadas=True) | Q(locais__ocultar_coordenadas=True)
    ).values("pk")


def sitio_oculto(pk):
    return sitios_ocultos().filter(pk=pk).exists()


def sitio_oculto_sem(local):
    """O sítio do local continuaria escondido sem ele?"""
    outros = Local.objects.filter(sitio=local.sitio_id, ocultar_coordenadas=True)
    return (
        Sitio.objects.filter(pk=local.sitio_id, ocultar_coordenadas=True).exists()
        or outros.exclude(pk=local.pk).exists()
    )


def locais_a_mostra():
    return Local.objects.filter(ocultar_coordenadas=False).exclude(
        sitio__in=sitios_ocultos()
    )


def sitios_a_mostra():
    return Sitio.objects.exclude(pk__in=sitios_ocultos())


def rota(latitude, longitude):
    """O endereço do Google Maps que traça o caminho até o ponto."""
    return (
        f"https://www.google.com/maps/dir/?api=1&destination={latitude:f},{longitude:f}"
    )


def para_a_pagina(consulta, pk):
    """O que o template `_como_chegar.html` usa, ou vazio.

    `consulta` é `locais_a_mostra()` ou `sitios_a_mostra()`.
    """
    achadas = consulta.filter(pk=pk).values_list("latitude", "longitude").first()
    if not achadas:
        return {}
    latitude, longitude = achadas
    return {
        "coordenadas": f"{latitude:f}, {longitude:f}",
        "rota": rota(latitude, longitude),
    }
