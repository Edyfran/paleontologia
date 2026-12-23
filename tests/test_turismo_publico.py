"""Mudança add-turismo, issues #7 e #11: telas públicas do turismo.

Requisitos "Coordenadas públicas com rota", "Opção de ocultar as coordenadas" e
"Lista de guias", mais as listas e as páginas de locais e roteiros.
"""

import re

import pytest
from conftest import (
    LOCAIS,
    NOVO_ROTEIRO,
    ROTEIROS,
    VAZAMENTO,
    criar_local,
    criar_roteiro,
    enviar_perfil,
    enviar_roteiro,
    novo_guia,
    perfil_de,
    personagem,
    texto_visivel,
    vinculo_de,
)
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

LISTA = "/turismo/"
LISTA_DE_ROTEIROS = "/turismo/roteiros/"
GUIAS = "/turismo/guias/"


def ler(endereco, client=None):
    resposta = (client or Client()).get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return resposta


def texto(endereco):
    return texto_visivel(ler(endereco))


def pagina_do_local(local):
    return f"/turismo/locais/{local.slug}/"


def pagina_do_roteiro(roteiro):
    return f"/turismo/roteiros/{roteiro.slug}/"


@pytest.fixture
def cenario():
    """Um local, um roteiro publicado que passa por ele e um guia com perfil."""
    usuario, vinculo = novo_guia("Maria Guia", "Guia há dez anos.")
    local = criar_local("Vale dos Dinossauros", descricao="Pegadas no leito.")
    outro = criar_local("Praça", "ponto")
    roteiro = criar_roteiro(vinculo, [local, outro])
    return usuario, vinculo, local, roteiro


def publicas(local, roteiro):
    return [
        "/",
        LISTA,
        f"{LISTA}?tipo={local.tipo}",
        pagina_do_local(local),
        LISTA_DE_ROTEIROS,
        pagina_do_roteiro(roteiro),
        GUIAS,
    ]


# Locais.


def test_pagina_do_local(cenario):
    """Coordenadas com rota: nome, descrição, coordenadas e botão de rota."""
    local = cenario[2]
    resposta = ler(pagina_do_local(local))
    visivel = texto_visivel(resposta)
    assert "Vale dos Dinossauros" in visivel and "Pegadas no leito." in visivel
    assert re.search(r"-6[.,]759123", visivel)
    assert re.search(r"-38[.,]231456", visivel)
    assert "https://www.google.com/maps/dir/" in resposta.content.decode()


def test_coordenadas_ocultas_nao_saem_em_resposta_nenhuma(cenario):
    """Opção de ocultar, "Coordenadas ocultas": nem na página nem em outra."""
    usuario, _, local, roteiro = cenario
    local.ocultar_coordenadas = True
    local.save()
    type(local).objects.exclude(pk=local.pk).update(ocultar_coordenadas=True)
    for endereco in publicas(local, roteiro):
        corpo = ler(endereco).content.decode()
        assert not VAZAMENTO.search(corpo), endereco
        assert "google.com/maps" not in corpo, endereco

    guia = Client()
    guia.force_login(usuario)
    for endereco in (ROTEIROS, NOVO_ROTEIRO, f"{ROTEIROS}{roteiro.pk}/"):
        assert not VAZAMENTO.search(ler(endereco, guia).content.decode()), endereco


def test_coordenadas_ocultas_no_formulario_devolvido_e_na_fila(cenario):
    """Opção de ocultar (design: formulário do roteiro e fila)."""
    usuario, _, local, roteiro = cenario
    local.ocultar_coordenadas = True
    local.save()
    guia = Client()
    guia.force_login(usuario)
    linhas = [(local, "", "Ver"), (local, "1", "Voltar")]
    for acao in ("adicionar", ""):
        resposta = enviar_roteiro(guia, linhas, roteiro, acao=acao)
        assert not VAZAMENTO.search(resposta.content.decode())
    for quem in ("adm_artesaos", "guia"):
        client = Client()
        client.force_login(personagem(quem))
        for endereco in ("/painel/aprovacoes/", "/painel/registros/", LOCAIS):
            assert not VAZAMENTO.search(client.get(endereco).content.decode())


def test_ocultar_vale_no_pedido_seguinte(cenario):
    """Opção de ocultar (design: vale no pedido seguinte, `no-cache`)."""
    _, _, local, roteiro = cenario
    client = Client()
    assert VAZAMENTO.search(texto_visivel(ler(pagina_do_local(local), client)))
    type(local).objects.update(ocultar_coordenadas=True)
    for endereco in publicas(local, roteiro)[1:]:
        resposta = ler(endereco, client)
        assert "no-cache" in resposta.get("Cache-Control", ""), endereco
        assert not VAZAMENTO.search(resposta.content.decode()), endereco


def test_lista_em_ordem_alfabetica_com_filtro():
    """Cadastro de locais (design: ordem alfabética e `?tipo=`)."""
    criar_local("Cachoeira", "ponto")
    criar_local("Açude", "sitio")
    criar_local("Bodega", "restaurante")
    nomes = ["Açude", "Bodega", "Cachoeira"]

    def presentes(endereco):
        pagina = texto(endereco)
        return sorted((n for n in nomes if n in pagina), key=pagina.index)

    assert presentes(LISTA) == nomes
    assert presentes(f"{LISTA}?tipo=restaurante") == ["Bodega"]
    assert presentes(f"{LISTA}?tipo=ponto") == ["Cachoeira"]
    assert presentes(f"{LISTA}?tipo=sitio") == ["Açude"]
    for desconhecido in ("museu", "", "'%22<x>"):
        assert presentes(f"{LISTA}?tipo={desconhecido}") == nomes


def paginas(endereco, marca):
    """Os itens `marca N` achados na primeira e na segunda página."""
    juncao = "&" if "?" in endereco else "?"

    def achar(onde):
        return list(dict.fromkeys(re.findall(rf"{marca} \d\d", texto(onde))))

    return achar(endereco), achar(f"{endereco}{juncao}page=2")


def conferir_paginacao(endereco, marca):
    primeira, segunda = paginas(endereco, marca)
    assert (len(primeira), len(segunda)) == (24, 1)
    assert not set(primeira) & set(segunda)
    assert "page=2" in ler(endereco).content.decode()
    return primeira + segunda


def test_locais_24_por_pagina():
    """Cadastro de locais (design: 24 por página, em ordem alfabética)."""
    todos = [f"Lugar {n:02}" for n in range(25)]
    for nome in reversed(todos):
        criar_local(nome)
    assert conferir_paginacao(LISTA, "Lugar") == todos
    assert conferir_paginacao(f"{LISTA}?tipo=sitio", "Lugar") == todos
    assert Client().get(f"{LISTA}?page=abc").status_code in (200, 404)


def test_roteiros_24_por_pagina():
    """Roteiros (design: 24 publicados por página)."""
    vinculo = novo_guia()[1]
    local = criar_local()
    for n in range(25):
        criar_roteiro(vinculo, [local, local], nome=f"Trilha {n:02}")
    conferir_paginacao(LISTA_DE_ROTEIROS, "Trilha")


def test_guias_24_por_pagina():
    """Lista de guias (design: 24 por página)."""
    for n in range(25):
        novo_guia(f"Condutor {n:02}")
    conferir_paginacao(GUIAS, "Condutor")


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_telas_publicas_so_aceitam_get_e_head(cenario, metodo):
    """Roteiros (design: telas públicas só aceitam GET e HEAD)."""
    _, _, local, roteiro = cenario
    for endereco in publicas(local, roteiro)[1:]:
        resposta = getattr(Client(), metodo)(endereco)
        assert resposta.status_code == 405, endereco
        assert Client().head(endereco).status_code == 200, endereco


# Roteiros.


def test_roteiro_nao_publicado_nao_aparece():
    """Roteiros (design: não publicado responde 404 e não entra nas listas)."""
    vinculo = novo_guia("Maria Guia")[1]
    local = criar_local()
    rascunho = criar_roteiro(vinculo, [], nome="", slug="trilha-secreta", descricao="")
    assert Client().get(pagina_do_roteiro(rascunho)).status_code == 404
    assert Client().get(f"{LISTA_DE_ROTEIROS}nao-existe/").status_code == 404
    assert Client().get(f"{LISTA}locais/nao-existe/").status_code == 404
    for endereco in (LISTA_DE_ROTEIROS, GUIAS, pagina_do_local(local)):
        assert "trilha-secreta" not in ler(endereco).content.decode(), endereco


def test_lista_de_roteiros(cenario):
    """Roteiros: os publicados aparecem na lista, com ligação para a página."""
    roteiro = cenario[3]
    resposta = ler(LISTA_DE_ROTEIROS)
    assert "Roteiro das pegadas" in texto_visivel(resposta)
    assert pagina_do_roteiro(roteiro) in resposta.content.decode()


# Guias.


def test_guia_com_perfil_aprovado(cenario):
    """Lista de guias, "Guia com perfil aprovado": nome, apresentação, roteiros."""
    vinculo, local, roteiro = cenario[1:]
    criar_roteiro(novo_guia()[1], [local, local], nome="Roteiro que ela não faz")
    resposta = ler(GUIAS)
    visivel = texto_visivel(resposta)
    for trecho in ("Maria Guia", "Guia há dez anos.", "Roteiro das pegadas"):
        assert trecho in visivel
    assert "Roteiro que ela não faz" not in visivel
    assert pagina_do_roteiro(roteiro) in resposta.content.decode()
    assert vinculo.usuario.username not in resposta.content.decode()


def conferir_escondido(vinculo, roteiro, *trechos):
    for endereco in (GUIAS, pagina_do_roteiro(roteiro), LISTA_DE_ROTEIROS):
        corpo = ler(endereco).content.decode()
        for trecho in (*trechos, vinculo.usuario.username):
            assert trecho not in corpo, (endereco, trecho)


def test_guia_sem_perfil_aprovado(client):
    """Lista de guias, "Guia sem perfil aprovado": não aparece no site."""
    usuario, vinculo = novo_guia()
    enviar_perfil(usuario, "turismo")
    local = criar_local()
    roteiro = criar_roteiro(vinculo, [local, local])
    conferir_escondido(vinculo, roteiro, "Nome proposto", "Texto proposto")
    assert "Nome proposto" not in texto(GUIAS)


def test_perfil_pendente_nao_substitui_o_aprovado():
    """Lista de guias: vale o perfil aprovado, não o que espera aprovação."""
    usuario = novo_guia()[0]
    enviar_perfil(usuario, "turismo")
    visivel = texto(GUIAS)
    assert "Nome aprovado" in visivel and "Nome proposto" not in visivel


def test_conta_desativada_some_do_site(cenario):
    """Lista de guias (design: só aparece com a conta ativa)."""
    usuario, vinculo, _, roteiro = cenario
    usuario.is_active = False
    usuario.save()
    conferir_escondido(vinculo, roteiro, "Maria Guia", "Guia há dez anos.")


def test_quem_perde_o_papel_some_do_site(cenario):
    """Lista de guias (design: só aparece com o papel de guia)."""
    _, vinculo, _, roteiro = cenario
    client = Client()
    client.force_login(personagem("adm_turismo"))
    client.post(f"/painel/vinculos/{vinculo.pk}/remover/")
    conferir_escondido(vinculo, roteiro, "Maria Guia")


def test_artesao_nao_entra_na_lista_de_guias():
    """Lista de guias: o perfil de artesão da mesma pessoa não é o de guia."""

    usuario, _ = novo_guia("Nome de guia", quem="artesao_guia")
    artesao = vinculo_de(usuario, "artesaos", papel="artesao")
    perfil_de(artesao, nome_publico="Nome de artesã")
    visivel = texto(GUIAS)
    assert "Nome de guia" in visivel and "Nome de artesã" not in visivel


# Escape, menu e consultas.


def test_texto_digitado_nao_vira_html():
    """Roteiros e guias: nada do que foi cadastrado é interpretado como HTML."""
    mau = "<script>alert(1)</script>"
    vinculo = novo_guia(f"Guia {mau}", f"Texto {mau}")[1]
    local = criar_local(f"Local {mau}", descricao=f"Sobre {mau}")
    roteiro = criar_roteiro(
        vinculo,
        [local, local],
        nome=f"Roteiro {mau}",
        descricao=mau,
        pontos=[{"local": local.pk, "km": "0.0", "fazer": mau}] * 2,
    )
    adm = Client()
    adm.force_login(personagem("adm_turismo"))
    enderecos = [(e, None) for e in publicas(local, roteiro)[1:]]
    enderecos += [(LOCAIS, adm), (ROTEIROS, adm), (f"{LOCAIS}{local.pk}/", adm)]
    for endereco, client in enderecos:
        corpo = ler(endereco, client).content.decode()
        assert "<script>alert" not in corpo, endereco


@pytest.mark.parametrize("endereco", ["/", "/modelos-3d/"])
def test_menu_publico_leva_ao_turismo(endereco):
    """Cadastro de locais (design: "Turismo" no menu público e no início)."""
    assert f'href="{LISTA}"' in ler(endereco).content.decode()


def semear(inicio, fim, guia):
    """Locais, roteiros (dois pontos) e um guia a mais para cada número."""
    for n in range(inicio, fim):
        locais = [criar_local(f"Lugar {n} {lado}") for lado in "ab"]
        vinculo = novo_guia(f"Condutor {n}")[1]
        criar_roteiro(vinculo, locais, nome=f"Trilha {n}")
        criar_roteiro(guia, locais, nome=f"Volta {n}")


def consultas(endereco, client):
    with CaptureQueriesContext(connection) as capturadas:
        ler(endereco, client)
    return len(capturadas)


@pytest.mark.parametrize(
    "endereco, quem",
    [
        (LISTA, None),
        (LISTA_DE_ROTEIROS, None),
        (GUIAS, None),
        (LOCAIS, "adm_turismo"),
        (ROTEIROS, "adm_turismo"),
        (ROTEIROS, "guia"),
    ],
)
def test_consultas_das_listas_nao_crescem(endereco, quem):
    """Lista de guias e listas do turismo: consultas não dependem da quantidade."""
    usuario, guia = novo_guia("Maria Guia")
    client = Client()
    if quem:
        client.force_login(usuario if quem == "guia" else personagem(quem))
    semear(0, 2, guia)
    antes = consultas(endereco, client)
    semear(2, 8, guia)
    assert consultas(endereco, client) == antes
