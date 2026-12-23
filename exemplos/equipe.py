"""Quem desenvolveu o catálogo, com cinco pessoas inventadas."""

from django.core.files.base import ContentFile

from catalogo import imagens
from catalogo.models import Credito

from . import desenhos

# (nome, cor da figura)
PESSOAS = (
    ("Lia Exemplo Mulungu", "terracota"),
    ("Nico Exemplo Baraúna", "ocre"),
    ("Olga Exemplo Marmeleiro", "verde"),
    ("Pedro Exemplo Facheiro", "azul"),
    ("Rita Exemplo Quixabeira", "roxo"),
)


def carregar(arquivos):
    """Só em uma equipe vazia, para não misturar com pessoas de verdade."""
    if Credito.objects.filter(grupo=Credito.Grupo.EQUIPE).exists():
        return 0
    for ordem, (nome, cor) in enumerate(PESSOAS, 1):
        credito = Credito(grupo=Credito.Grupo.EQUIPE, nome=nome, ordem=ordem)
        campo = Credito._meta.get_field("imagem")
        credito.imagem = arquivos.gravar(
            campo,
            campo.generate_filename(credito, ""),
            ContentFile(imagens.processar(desenhos.avatar(cor))),
        )
        credito.save()
    return len(PESSOAS)


def apagar():
    """Os arquivos saem pelos sinais, depois do commit."""
    nomes = [nome for nome, _ in PESSOAS]
    apagadas, _ = Credito.objects.filter(
        grupo=Credito.Grupo.EQUIPE, nome__in=nomes
    ).delete()
    return apagadas
