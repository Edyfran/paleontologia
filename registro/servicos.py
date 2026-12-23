"""Gravação do log. Chame na mesma transação da ação registrada."""

from .models import Registro


def _cortar(campo, texto):
    return texto[: Registro._meta.get_field(campo).max_length]


def registrar(autor, acao, item, *, secao=None, detalhe=""):
    """Grava quem fez o quê. Nunca passe senha nem o texto de um conteúdo."""
    return Registro.objects.create(
        autor=autor,
        acao=acao,
        item=_cortar("item", item),
        detalhe=_cortar("detalhe", detalhe),
        secao=secao,
    )
