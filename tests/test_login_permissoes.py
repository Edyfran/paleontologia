"""Mudança add-login-permissoes: modelos e regras de `contas/permissoes.py`.

Portfólios, roteiros, ações, infográfico, Dinotour e modelos 3D ainda não
existem. Conforme o design, os cenários deles são testados aqui pela regra de
permissão, e pela tela na issue de cada área.
"""

import pytest
from conftest import (
    PERSONAGENS,
    SECOES,
    criar_pessoa,
    perfil_de,
    personagem,
    secao,
    vinculo_de,
)
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, transaction

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]


def regras():
    from contas import permissoes

    return permissoes


def test_secoes_criadas_por_migracao():
    """Administrador de seção publica direto (design: as seis seções)."""
    from contas.models import Secao

    assert set(Secao.objects.values_list("slug", flat=True)) == set(SECOES)
    assert not Secao.objects.filter(nome="").exists()


def test_vinculo_unico_por_conjunto():
    """Artesão e guia com um login só (design: vínculo único por conjunto)."""
    from contas.models import Vinculo

    usuario = personagem("artesao")

    with pytest.raises(IntegrityError), transaction.atomic():
        Vinculo.objects.create(
            usuario=usuario, papel="artesao", secao=secao("artesaos")
        )


def test_perfil_um_por_vinculo():
    """Artesão edita só o que é dele (design: um perfil por vínculo)."""
    from contas.models import Perfil

    vinculo = vinculo_de(personagem("artesao"), "artesaos")
    perfil_de(vinculo)

    with pytest.raises(IntegrityError), transaction.atomic():
        Perfil.objects.create(vinculo=vinculo)


def quem(nome, inativo=False):
    if nome == "anonimo":
        return AnonymousUser()
    return personagem(nome, is_active=not inativo)


NOMES = ["anonimo", *PERSONAGENS]


@pytest.mark.parametrize("nome", NOMES)
def test_permissoes_administrador_do_portal(nome):
    """Administrador do portal controla tudo: só `is_superuser` é do portal."""
    assert regras().administra_portal(quem(nome)) is (nome == "portal")


@pytest.mark.parametrize("slug", SECOES)
@pytest.mark.parametrize("nome", NOMES)
@pytest.mark.parametrize(
    "funcao", ["administra_secao", "pode_aprovar", "pode_publicar"]
)
def test_permissoes_por_secao(funcao, nome, slug):
    """Cenários da regra de permissão por seção.

    Quem aprova ("Administrador do portal aprova", "Administrador da seção
    aprova", "Administrador de outra seção"); "Publica em qualquer seção";
    "Publica na própria seção"; "Tenta publicar em outra seção";
    Administração do Dinotour ("Mesmo login", "Outro papel").
    """
    esperado = nome in ("portal", f"adm_{slug}")

    assert getattr(regras(), funcao)(quem(nome), slug) is esperado


@pytest.mark.parametrize("nome", NOMES)
@pytest.mark.parametrize(
    "papel, slug",
    [
        ("artesao", "artesaos"),
        ("guia", "turismo"),
        *[("administrador", slug) for slug in SECOES],
    ],
)
def test_permissoes_quem_pode_cadastrar(nome, papel, slug):
    """Cadastro de artesão e guia: "Administrador cadastra" e "Outro papel"."""
    esperado = nome == "portal" or (papel != "administrador" and nome == f"adm_{slug}")

    assert regras().pode_cadastrar(quem(nome), papel, slug) is esperado


@pytest.mark.parametrize("nome", NOMES)
def test_permissoes_numeros_do_infografico(nome):
    """Permissão dos números: cenários "Com permissão" e "Sem permissão"."""
    esperado = nome in ("portal", "com_infografico")

    assert regras().pode_editar_infografico(quem(nome)) is esperado


@pytest.mark.parametrize("nome", NOMES)
def test_permissoes_biblioteca_3d(nome):
    """Biblioteca 3D: cenários "Pessoa autorizada" e "Pessoa sem permissão"."""
    esperado = nome in ("portal", "adm_biblioteca-3d", "com_modelos_3d")

    assert regras().pode_cadastrar_modelo(quem(nome)) is esperado


@pytest.mark.parametrize(
    "funcao, argumentos",
    [
        ("administra_portal", ()),
        ("administra_secao", ("turismo",)),
        ("pode_aprovar", ("turismo",)),
        ("pode_publicar", ("turismo",)),
        ("pode_cadastrar", ("guia", "turismo")),
        ("pode_editar_infografico", ()),
        ("pode_cadastrar_modelo", ()),
    ],
)
def test_permissoes_usuario_inativo_nao_pode_nada(funcao, argumentos):
    """Entrada no painel (design: toda regra nega a quem está inativo)."""
    usuario = criar_pessoa(
        "desligado",
        ("administrador", "turismo"),
        ("administrador", "biblioteca-3d"),
        portal=True,
        is_active=False,
        pode_modelos_3d=True,
        pode_infografico=True,
    )

    assert getattr(regras(), funcao)(usuario, *argumentos) is False
