"""Cadastro de pessoas e papéis. Quem chama confere a permissão antes."""

from django.db import transaction

from aprovacao import servicos as aprovacao

from .models import Secao, Usuario, Vinculo


@transaction.atomic
def cadastrar(*, username, first_name, last_name, senha, papel, secao):
    """Pessoa nova, com senha provisória e um papel."""
    usuario = Usuario.objects.create_user(
        username=username,
        password=senha,
        first_name=first_name,
        last_name=last_name,
        deve_trocar_senha=True,
    )
    dar_papel(usuario, papel, secao)
    return usuario


def dar_papel(usuario, papel, secao):
    return Vinculo.objects.create(
        usuario=usuario, papel=papel, secao=Secao.objects.get(slug=secao)
    )


@transaction.atomic
def remover_papel(vinculo, quem):
    """Tira o papel e recusa o que ainda esperava aprovação por causa dele."""
    if vinculo.tem_perfil:
        aprovacao.recusar_pendentes(vinculo.usuario, vinculo.secao, quem)
    vinculo.delete()
