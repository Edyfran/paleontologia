"""As áreas que têm ações. Outra área entra com a seção e um item nesta lista."""

from contas import permissoes
from contas.models import Secao

AREAS = ("reflorestamento", "educacao")


def secoes():
    """As seções das áreas, na ordem de `AREAS`."""
    return sorted(
        Secao.objects.filter(slug__in=AREAS), key=lambda s: AREAS.index(s.slug)
    )


def em_que_publica(usuario):
    return [s for s in secoes() if permissoes.pode_publicar(usuario, s.slug)]
