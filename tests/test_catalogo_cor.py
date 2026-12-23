"""Mudança add-catalogo-artesaos, issue #6: a cor de cada categoria.

Requisito "Cor da categoria".
"""

import pytest
from conftest import (
    CORES,
    VARIAS_CONEXOES,
    artesao_no_site,
    atualizar_pdfs,
    categoria_com_cor,
    formulario_com,
    itens_do_log,
    pdfs_guardados,
    personagem,
    texto_visivel,
)
from django.db import connection
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

NOVA = "/painel/categorias/nova/"


def tela(cat):
    return f"/painel/categorias/{cat.pk}/"


@pytest.fixture
def adm(client):
    client.force_login(personagem("adm_artesaos"))
    return client


def cor_de(nome):
    from catalogo.models import Categoria

    return Categoria.objects.get(nome=nome).cor


@pytest.mark.parametrize("cor", CORES)
def test_criar_com_cada_cor(adm, cor):
    """Cor da categoria (design: uma das cinco, escolhida ao criar)."""
    assert adm.post(NOVA, {"nome": "Barro", "cor": cor}).status_code == 302
    assert cor_de("Barro") == cor


@pytest.mark.parametrize("cor", ["rosa", "#ff0000", "Terracota", "azul;x"])
@pytest.mark.parametrize("onde", ["nova", "renomear"])
def test_cor_invalida(adm, onde, cor):
    """Cor da categoria (design: só as cinco do modelo)."""
    from catalogo.models import Categoria

    cat = categoria_com_cor("Tecido", "verde")

    resposta = adm.post(
        NOVA if onde == "nova" else tela(cat), {"nome": "Barro", "cor": cor}
    )

    assert resposta.status_code == 200
    assert list(Categoria.objects.values_list("nome", "cor")) == [("Tecido", "verde")]
    assert itens_do_log() == []


def test_formulario_sugere_a_cor_menos_usada(adm):
    """Cor da categoria (design: a nova sugere a menos usada)."""
    for n, cor in enumerate(["terracota", "ocre", "verde", "roxo", "terracota"]):
        categoria_com_cor(f"Categoria {n}", cor)

    assert formulario_com(adm.get(NOVA), "cor")["campos"]["cor"] == "azul"


def test_formulario_de_renomear_abre_com_a_cor(adm):
    """Cor da categoria (design: a cor é escolhida também ao renomear)."""
    cat = categoria_com_cor("Tecido", "roxo")

    assert formulario_com(adm.get(tela(cat)), "cor")["campos"]["cor"] == "roxo"


@pytest.mark.parametrize(
    "nome, cor, detalhe",
    [
        ("Tecido", "azul", "cor: azul"),
        ("Panos", "azul", "antes: Tecido; cor: azul"),
        ("Panos", "verde", "antes: Tecido"),
    ],
)
def test_troca_de_cor_fica_no_log(adm, nome, cor, detalhe):
    """Cor da categoria, "Troca de cor": a troca fica no log."""
    cat = categoria_com_cor("Tecido", "verde")

    assert adm.post(tela(cat), {"nome": nome, "cor": cor}).status_code == 302

    cat.refresh_from_db()
    assert (cat.nome, cat.cor) == (nome, cor)
    assert itens_do_log() == [("alterou", f"Categoria {nome}", detalhe, "artesaos")]


def test_sem_mudanca_nao_registra(adm):
    """Cor da categoria (design: log só quando muda)."""
    cat = categoria_com_cor("Tecido", "verde")
    adm.post(tela(cat), {"nome": "Tecido", "cor": "verde"})
    assert itens_do_log() == []


def test_troca_de_cor_na_pagina_e_nos_pdfs(adm):
    """Cor da categoria, "Troca de cor": página e PDFs passam a usar a nova."""
    from catalogo import pdf

    cat = categoria_com_cor("Tecido", "verde")
    artesao_no_site(cat)
    atualizar_pdfs()
    antes = pdfs_guardados()
    pagina_antes = Client().get(f"/artesanato/{cat.slug}/").content
    lista_antes = Client().get("/artesanato/").content
    dados_antes = pdf.dados(cat)

    adm.post(tela(cat), {"nome": "Tecido", "cor": "azul"})
    cat.refresh_from_db()
    atualizar_pdfs()

    pagina = Client().get(f"/artesanato/{cat.slug}/")
    assert pagina.content != pagina_antes
    assert Client().get("/artesanato/").content != lista_antes
    assert "Tecido" in texto_visivel(pagina), "o nome aparece junto da cor"
    assert pdf.dados(cat) != dados_antes
    depois = pdfs_guardados()
    assert set(depois) == set(antes) == {cat.pk, None}
    assert all(depois[k][0] != antes[k][0] for k in antes)


@VARIAS_CONEXOES
def test_migracao_distribui_as_cores_em_ordem_alfabetica():
    """Cor da categoria (design: a migração distribui entre as que já existem)."""
    from django.db.migrations.executor import MigrationExecutor

    nomes = ["Fibra", "Barro", "Madeira", "Couro", "Pedra", "Tecido"]
    executor = MigrationExecutor(connection)
    finais = executor.loader.graph.leaf_nodes()
    try:
        antigo = [("catalogo", "0001_initial")]
        executor.migrate(antigo)
        Categoria = executor.loader.project_state(antigo).apps.get_model(
            "catalogo", "Categoria"
        )
        for nome in nomes:
            Categoria.objects.create(nome=nome, slug=nome.lower())
    finally:
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(finais)

    cores = [cor_de(nome) for nome in sorted(nomes)]
    assert set(cores[:5]) == set(CORES)
    assert cores[5] == cores[0]
