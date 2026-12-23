"""O que é público no catálogo. Vale para as páginas, as imagens e os PDFs.

Nada de `Envio` é lido aqui: só o que já foi aprovado.
"""

import re
from urllib.parse import quote, urlsplit

from django.db.models.functions import Lower

from contas.contato import ligacao
from contas.models import Vinculo

from .models import Portfolio

ICONES = {
    "WhatsApp": "whatsapp",
    "Telefone": "telefone",
    "E-mail": "email",
    "Redes e site": "rede",
    "Cidade": "alfinete",
    "Endereço": "alfinete",
}


def publicados():
    """Portfólios que estão no site, por nome do artesão."""
    return (
        Portfolio.objects.filter(
            descricao__gt="",
            vinculo__papel=Vinculo.Papel.ARTESAO,
            vinculo__usuario__is_active=True,
            vinculo__perfil__nome_publico__gt="",
        )
        .select_related("categoria", "vinculo__perfil")
        .order_by(Lower("vinculo__perfil__nome_publico"), "pk")
    )


def whatsapp(numero):
    """O endereço do WhatsApp de um número já no padrão."""
    return "https://wa.me/" + ligacao(numero).removeprefix("tel:+")


def contato(rotulo, valor):
    """Um item do contato, com o ícone, o que se lê e para onde leva."""
    item = {"rotulo": rotulo, "texto": valor, "icone": ICONES[rotulo], "link": ""}
    if rotulo == "WhatsApp":
        item["link"] = whatsapp(valor)
    elif rotulo == "E-mail":
        item["link"] = "mailto:" + quote(valor, safe="@")
    elif rotulo == "Redes e site":
        item["link"] = valor
        partes = urlsplit(valor)
        site = partes.netloc.removeprefix("www.")
        usuario = partes.path.strip("/")
        if site == "instagram.com" and re.fullmatch(r"[\w.]+", usuario):
            item |= {"icone": "instagram", "texto": f"@{usuario}"}
        else:
            item["texto"] = valor.split("://", 1)[-1].removeprefix("www.").rstrip("/")
    return item


def colunas_do_contato(perfil):
    """O contato público nas três colunas da ficha, sem as que estão vazias."""
    colunas = (
        [("WhatsApp", perfil.whatsapp), *(("Redes e site", r) for r in perfil.redes)],
        [("Telefone", perfil.telefone), ("E-mail", perfil.email_publico)],
        [("Cidade", perfil.cidade), ("Endereço", perfil.endereco_publico)],
    )
    prontas = []
    for coluna in colunas:
        itens = [contato(rotulo, valor) for rotulo, valor in coluna if valor]
        for item in itens:
            if item["rotulo"] == "Telefone":
                item["link"] = perfil.ligacao
        prontas.append(itens)
    return [itens for itens in prontas if itens]


def imagens_de(portfolio):
    """As fotos de produtos aprovadas, com o texto alternativo."""
    nome = portfolio.vinculo.perfil.nome_publico
    return [
        item | {"alt": item["descricao"] or f"Trabalho de {nome}"}
        for item in portfolio.itens()
    ]


def foto_de(portfolio):
    """A foto aprovada do artesão, como um item de `imagens_de`, ou None."""
    if not portfolio.foto:
        return None
    nome = portfolio.vinculo.perfil.nome_publico
    return {"id": portfolio.foto, "descricao": "", "alt": f"Foto de {nome}"}
