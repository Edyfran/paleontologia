"""Mudança add-acoes, issue #8: páginas públicas das ações e das fotos.

Requisitos "Ações separadas por área", "Conteúdo da ação" e "Confirmação em cada
foto".
"""

import html
import re

import pytest
from conftest import (
    NOVA_ACAO,
    PAINEL_ACOES,
    confirmar,
    criar_acao,
    enviar_fotos,
    foto_no_banco,
    foto_publica,
    fotos_de,
    no_painel_das_acoes,
    personagem,
    texto_visivel,
    xadrez,
)
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

ACOES = "/acoes/"
REFLORESTAMENTO = "/acoes/reflorestamento/"
EDUCACAO = "/acoes/educacao/"


def ler(endereco):
    resposta = Client().get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return resposta


def pagina(acao, secao="educacao"):
    return f"/acoes/{secao}/{acao.slug}/"


def corpo(resposta):
    assert resposta.status_code == 200, resposta.status_code
    return b"".join(resposta.streaming_content)


def test_pagina_da_area():
    """Ações separadas por área, "Página da área": só as de reflorestamento."""
    criar_acao("reflorestamento", "Plantio no rio", publicada=True)
    criar_acao("educacao", "Oficina de fósseis", publicada=True)

    reflorestamento = texto_visivel(ler(REFLORESTAMENTO))
    educacao = texto_visivel(ler(EDUCACAO))

    assert "Plantio no rio" in reflorestamento
    assert "Oficina de fósseis" not in reflorestamento
    assert "Oficina de fósseis" in educacao and "Plantio no rio" not in educacao


def test_entrada_so_com_as_areas():
    """Ações separadas por área: nenhuma página mistura todas."""
    acao = criar_acao("educacao", "Oficina de fósseis", publicada=True)

    resposta = ler(ACOES)

    conteudo = resposta.content.decode()
    assert f'href="{REFLORESTAMENTO}"' in conteudo
    assert f'href="{EDUCACAO}"' in conteudo
    assert "Oficina de fósseis" not in conteudo and acao.slug not in conteudo


@pytest.mark.parametrize("secao", ["artesaos", "turismo", "nenhuma"])
def test_secao_que_nao_e_area(secao):
    """Ações separadas por área (design: responde 404)."""
    assert Client().get(f"/acoes/{secao}/").status_code == 404


def test_acao_de_outra_area_ou_nao_publicada():
    """Ações separadas por área (design: responde 404, também para quem publica)."""
    no_ar = criar_acao("educacao", "No ar", publicada=True)
    fora = criar_acao("educacao", "Fora do site")
    adm = Client()
    adm.force_login(personagem("adm_educacao"))

    assert Client().get(pagina(no_ar, "reflorestamento")).status_code == 404
    assert Client().get(pagina(fora)).status_code == 404
    assert adm.get(pagina(fora)).status_code == 404
    assert "Fora do site" not in ler(EDUCACAO).content.decode()


def test_ordem_e_12_por_pagina():
    """Conteúdo da ação (design: da mais nova para a mais antiga, `?page=`)."""
    for dia in [*range(8, 15), *range(1, 8)]:
        criar_acao("educacao", f"Dia{dia:02}", data=f"2026-05-{dia:02}", publicada=True)

    def dias(endereco):
        return list(dict.fromkeys(re.findall(r"Dia\d\d", texto_visivel(ler(endereco)))))

    todos = [f"Dia{dia:02}" for dia in range(14, 0, -1)]
    assert dias(EDUCACAO) == todos[:12]
    assert dias(EDUCACAO + "?page=2") == todos[12:]
    assert "?page=2" in ler(EDUCACAO).content.decode()


def test_acao_publicada(client, achados):
    """Conteúdo da ação, "Ação publicada": duas fotos, relato e local."""
    client.force_login(personagem("adm_educacao"))
    client.post(
        NOVA_ACAO,
        {
            "secao": "educacao",
            "titulo": "Oficina",
            "data": "2026-03-10",
            "local": "Escola da Várzea",
            "relato": "Os alunos fizeram réplicas.",
        },
    )
    from acoes.models import Acao

    acao = Acao.objects.get()
    enviar_fotos(client, acao, xadrez(), xadrez())
    fotos = fotos_de(acao)
    for n, foto in enumerate(fotos, 1):
        assert confirmar(client, foto, descricao=f"Réplica {n}").status_code == 302
    assert no_painel_das_acoes(client, f"{acao.pk}/publicar/").status_code == 302

    resposta = ler(pagina(acao))

    visivel = texto_visivel(resposta)
    assert "Os alunos fizeram réplicas." in visivel and "Escola da Várzea" in visivel
    assert "10/03/2026" in visivel or "10 de março de 2026" in visivel.lower()
    conteudo = resposta.content.decode()
    enderecos = [foto_publica(f) for f in fotos]
    assert all(e in conteudo for e in enderecos)
    assert conteudo.index(enderecos[0]) < conteudo.index(enderecos[1]), "ordem de envio"
    alternativos = re.findall(r'alt="([^"]*)"', html.unescape(conteudo))
    assert {"Réplica 1", "Réplica 2"} <= set(alternativos)


def test_editar_e_foto_nova_em_acao_publicada(client, midia):
    """Conteúdo da ação (design: o texto vale na hora; a foto, ao ser confirmada)."""
    client.force_login(personagem("adm_educacao"))
    acao = criar_acao("educacao", publicada=True)
    foto = foto_no_banco(midia, acao)
    assert foto_publica(foto) not in ler(pagina(acao)).content.decode()

    client.post(
        f"{PAINEL_ACOES}{acao.pk}/",
        {
            "titulo": "Nome novo",
            "data": "2026-03-10",
            "local": "Praça",
            "relato": "Relato novo.",
        },
    )
    assert "Relato novo." in texto_visivel(ler(pagina(acao)))
    confirmar(client, foto)

    assert foto_publica(foto) in ler(pagina(acao)).content.decode()


@pytest.mark.parametrize(
    "publicada, pronta",
    [(True, False), (False, True), (False, False)],
    ids=["por conferir", "ação fora do site", "as duas coisas"],
)
def test_foto_que_nao_sai(midia, publicada, pronta):
    """Confirmação em cada foto: foto não confirmada nunca aparece no site."""
    acao = criar_acao("educacao", publicada=publicada)
    foto = foto_no_banco(midia, acao, pronta=pronta)
    nome = foto.arquivo.name
    clientes = [Client()]
    for quem in ("adm_educacao", "portal"):
        clientes.append(Client())
        clientes[-1].force_login(personagem(quem))

    for client in clientes:
        for endereco in (foto_publica(foto), f"/media/{nome}"):
            assert client.get(endereco).status_code == 404, endereco
    for endereco in ("/", ACOES, EDUCACAO, pagina(acao)):
        conteudo = Client().get(endereco).content.decode()
        assert str(foto.pk) not in conteudo and nome not in conteudo, endereco


@pytest.mark.parametrize("metodo", ["get", "head"])
def test_foto_publica_pelo_django(midia, settings, metodo):
    """Conteúdo da ação (design: `nosniff` e `no-cache`)."""
    settings.NGINX_ENTREGA = False
    foto = foto_no_banco(midia, criar_acao("educacao", publicada=True), pronta=True)

    resposta = getattr(Client(), metodo)(foto_publica(foto))

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "image/jpeg"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    assert "no-cache" in resposta["Cache-Control"]
    assert "X-Accel-Redirect" not in resposta
    if metodo == "get":
        assert corpo(resposta) == (midia / foto.arquivo.name).read_bytes()


@pytest.mark.parametrize("metodo", ["get", "head"])
def test_foto_publica_pelo_nginx(midia, settings, metodo):
    """Conteúdo da ação (design: `X-Accel-Redirect` para `/_enviados/acoes/`)."""
    settings.NGINX_ENTREGA = True
    foto = foto_no_banco(midia, criar_acao("educacao", publicada=True), pronta=True)

    resposta = getattr(Client(), metodo)(foto_publica(foto))

    assert resposta.status_code == 200
    assert resposta["X-Accel-Redirect"] == f"/_enviados/{foto.arquivo.name}"
    assert foto.arquivo.name.startswith("acoes/")
    assert resposta["Content-Type"] == "image/jpeg"
    assert "no-cache" in resposta["Cache-Control"]
    assert resposta.content == b""


def test_nginx_nao_recebe_foto_fora_do_site(midia, settings):
    """Confirmação em cada foto: nem com o Nginx entregando."""
    settings.NGINX_ENTREGA = True
    foto = foto_no_banco(midia, criar_acao("educacao", publicada=True))

    resposta = Client().get(foto_publica(foto))

    assert resposta.status_code == 404 and "X-Accel-Redirect" not in resposta


@pytest.mark.parametrize("metodo", ["post", "put", "delete"])
def test_telas_publicas_so_aceitam_get_e_head(midia, metodo):
    """Ações separadas por área (design: só GET e HEAD)."""
    acao = criar_acao("educacao", publicada=True)
    foto = foto_no_banco(midia, acao, pronta=True)

    for endereco in (ACOES, EDUCACAO, pagina(acao), foto_publica(foto)):
        assert getattr(Client(), metodo)(endereco).status_code == 405, endereco


def test_texto_digitado_nao_vira_html(midia):
    """Conteúdo da ação: nada do que foi cadastrado é interpretado como HTML."""
    mau = '"><script>alert(1)</script>'
    acao = criar_acao("educacao", f"T {mau}", relato=mau, local=mau, publicada=True)
    foto_no_banco(midia, acao, pronta=True, descricao=mau)

    for endereco in (EDUCACAO, pagina(acao)):
        assert "<script>alert" not in ler(endereco).content.decode(), endereco


@pytest.mark.parametrize("endereco", ["/", "/modelos-3d/"])
def test_menu_publico_leva_as_acoes(endereco):
    """Ações separadas por área (design: "Ações" no menu público e no início)."""
    assert f'href="{ACOES}"' in ler(endereco).content.decode()


def test_consultas_nao_crescem(midia):
    """Conteúdo da ação: a lista e a página não consultam por ação nem por foto."""
    acao = criar_acao("educacao", publicada=True)
    foto_no_banco(midia, acao, pronta=True)

    def consultas(endereco):
        with CaptureQueriesContext(connection) as capturadas:
            ler(endereco)
        return len(capturadas)

    antes = consultas(EDUCACAO), consultas(pagina(acao))
    for n in range(5):
        outra = criar_acao("educacao", f"Outra {n}", publicada=True)
        foto_no_banco(midia, outra, pronta=True)
        foto_no_banco(midia, acao, pronta=True)

    assert (consultas(EDUCACAO), consultas(pagina(acao))) == antes
