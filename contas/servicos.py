"""Cadastro de pessoas e papéis. Quem chama confere a permissão antes."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.views.decorators.debug import sensitive_variables

from aprovacao import servicos as aprovacao

from . import permissoes
from .models import Perfil, Secao, Usuario, Vinculo


@sensitive_variables("senha", "password")
def cadastrar(*, username, first_name, last_name, senha, papel, secao):
    """Pessoa nova, com senha provisória e um papel."""
    # Sem o decorador do `atomic`: ele deixaria a senha à vista no relatório de erro.
    with transaction.atomic():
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
    # Trava antes de listar os pendentes: um envio feito ao mesmo tempo ou já
    # aparece na lista, ou encontra o perfil apagado e falha.
    # `of`: a ordenação junta a seção, que não pode ser travada aqui.
    Vinculo.objects.select_for_update(of=("self",)).filter(pk=vinculo.pk).first()
    Perfil.objects.select_for_update().filter(vinculo_id=vinculo.pk).first()
    if vinculo.tem_perfil:
        aprovacao.recusar_pendentes(vinculo.usuario, vinculo.secao, quem)
    vinculo.delete()


@transaction.atomic
def salvar_permissoes(autor, pessoa, *, pode_modelos_3d, pode_infografico, is_active):
    """Grava as permissões avulsas e se a conta está ativa.

    Trava os administradores do portal e confere o autor de novo: sem isso, dois
    deles poderiam se desativar ao mesmo tempo e o portal ficaria sem nenhum.
    """
    travados = {
        u.pk: u
        for u in Usuario.objects.select_for_update()
        .filter(Q(is_superuser=True) | Q(pk=pessoa.pk))
        .order_by("pk")
    }
    atual = travados.get(autor.pk)
    if atual is None or not permissoes.administra_portal(atual):
        raise PermissionDenied
    alvo = travados[pessoa.pk]
    if alvo.is_active and not is_active:
        alvo.versao_sessao += 1
    alvo.pode_modelos_3d = pode_modelos_3d
    alvo.pode_infografico = pode_infografico
    alvo.is_active = is_active
    alvo.save(
        update_fields=[
            "pode_modelos_3d",
            "pode_infografico",
            "is_active",
            "versao_sessao",
        ]
    )
