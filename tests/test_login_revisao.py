"""Mudança add-login-permissoes: casos achados na revisão de segurança."""

import pytest
from conftest import (
    enviar_perfil,
    perfil_de,
    personagem,
    retrato,
    senha_nova,
    vinculo_de,
)
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

AVULSAS = ("pode_modelos_3d", "pode_infografico")


def permissoes(pessoa):
    return f"/painel/pessoas/{pessoa.pk}/permissoes/"


def test_trocar_senha_nao_desfaz_a_desativacao():
    """Entrada no painel: a troca grava só a senha, mesmo com dados velhos."""
    from contas.forms import TrocaDeSenha

    antiga, nova = senha_nova(), senha_nova()
    pessoa = personagem("com_infografico", senha=antiga, deve_trocar_senha=True)
    get_user_model().objects.filter(pk=pessoa.pk).update(
        is_active=False, pode_infografico=False
    )
    form = TrocaDeSenha(
        pessoa,
        {"old_password": antiga, "new_password1": nova, "new_password2": nova},
    )
    assert form.is_valid(), form.errors

    form.save()

    pessoa.refresh_from_db()
    assert not pessoa.is_active
    assert not pessoa.pode_infografico
    assert not pessoa.deve_trocar_senha
    assert pessoa.check_password(nova)


def test_senha_provisoria_nao_recebe_papel_de_administrador(client):
    """Cadastro (design: senha provisória não acumula poder)."""
    pessoa = personagem("artesao", deve_trocar_senha=True)
    client.force_login(personagem("portal"))
    antes = retrato()

    resposta = client.post(
        "/painel/pessoas/papel/",
        {"username": pessoa.username, "papel": "administrador", "secao": "turismo"},
    )

    assert resposta.status_code == 200
    assert retrato() == antes


@pytest.mark.parametrize("campo", AVULSAS)
def test_senha_provisoria_nao_recebe_permissao_avulsa(client, campo):
    """Cadastro (design: senha provisória não acumula poder)."""
    pessoa = personagem("artesao", deve_trocar_senha=True)
    client.force_login(personagem("portal"))
    antes = retrato()

    resposta = client.post(permissoes(pessoa), {campo: "on", "is_active": "on"})

    assert resposta.status_code == 200
    assert retrato() == antes


def test_senha_provisoria_ainda_pode_ser_desativada(client):
    """Cadastro (design: desativação)."""
    pessoa = personagem("artesao", deve_trocar_senha=True)
    client.force_login(personagem("portal"))

    client.post(permissoes(pessoa), {})

    pessoa.refresh_from_db()
    assert not pessoa.is_active


def test_administrador_ja_desativado_nao_desativa_outro():
    """Administrador do portal controla tudo (design: desativação)."""
    from contas import servicos

    autor, outro = personagem("portal"), personagem("portal")
    get_user_model().objects.filter(pk=autor.pk).update(is_active=False)

    with pytest.raises(PermissionDenied):
        servicos.salvar_permissoes(
            autor,
            outro,
            is_active=False,
            pode_modelos_3d=False,
            pode_infografico=False,
        )

    outro.refresh_from_db()
    assert outro.is_active


def test_reativar_nao_traz_a_sessao_de_volta(client):
    """Entrada no painel (design: desativar encerra as sessões)."""
    from django.test import Client

    pessoa = personagem("artesao")
    dela = Client()
    dela.force_login(pessoa)
    client.force_login(personagem("portal"))

    client.post(permissoes(pessoa), {})
    client.post(permissoes(pessoa), {"is_active": "on"})

    pessoa.refresh_from_db()
    assert pessoa.is_active
    assert dela.get("/painel/").status_code == 302


def test_enviar_para_alvo_apagado_nao_cria_envio():
    """Aprovação antes de publicar (design: alvo apagado)."""
    from aprovacao import servicos
    from aprovacao.models import Envio

    pessoa = personagem("artesao")
    vinculo = vinculo_de(pessoa, "artesaos")
    perfil = perfil_de(vinculo)
    type(perfil).objects.filter(pk=perfil.pk).delete()

    with pytest.raises(servicos.AlvoInexistente):
        servicos.enviar(pessoa, perfil, vinculo.secao, {"nome_publico": "x"})

    assert not Envio.objects.exists()


def test_envio_sem_alvo_pode_ser_recusado(client):
    """Aprovação antes de publicar: nada fica preso na fila."""
    envio = enviar_perfil(personagem("artesao"))
    envio.alvo.delete()
    client.force_login(personagem("adm_artesaos"))

    client.post(f"/painel/aprovacoes/{envio.pk}/recusar/")

    envio.refresh_from_db()
    assert envio.situacao == "recusado"


def test_lista_da_secao_nao_revela_administrador_do_portal(client):
    """Cadastro: o administrador da seção não vê quem administra o portal."""
    from conftest import vincular

    vincular(personagem("portal"), "artesao", "artesaos")
    client.force_login(personagem("adm_artesaos"))

    assert (
        "Administrador do portal" not in client.get("/painel/pessoas/").content.decode()
    )


def test_retirar_papel_nao_trava_a_secao():
    """Aprovação antes de publicar: a retirada não segura os envios da seção.

    Outra conexão precisa conseguir a mesma trava que a chave estrangeira de um
    envio novo pede. Se a retirada segurar a seção, os dois podem se bloquear.
    """
    from django.db import connection

    from contas import servicos

    pessoa = personagem("artesao")
    vinculo = vinculo_de(pessoa, "artesaos")
    perfil_de(vinculo)
    outra = connection.copy()

    servicos.remover_papel(vinculo, personagem("portal"))

    try:
        with outra.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM contas_secao WHERE slug = 'artesaos' "
                "FOR KEY SHARE NOWAIT"
            )
            assert cursor.fetchone()
    finally:
        outra.close()
