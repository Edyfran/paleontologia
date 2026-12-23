"""O que é público no catálogo. Vale para as páginas, as imagens e os PDFs.

Nada de `Envio` é lido aqui: só o que já foi aprovado.
"""

from django.db.models.functions import Lower

from contas import contato
from contas.models import Vinculo

from .models import Portfolio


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
    return "https://wa.me/" + contato.ligacao(numero).removeprefix("tel:+")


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
