"""Requisito "Equipe e realizadores na página", de catalogo-artesaos.

Os testes olham a estrutura do HTML. A aparência se confere no navegador.
"""

import pytest
from conftest import (
    arquivo_enviado,
    bytes_de_imagem,
    efetivando,
    personagem,
    texto_visivel,
)
from django.test import Client
from test_visual_site import abrir, miolo

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

PAGINA = "/artesanato/"
EQUIPE, REALIZADORES = "Quem desenvolveu este livro", "Realizadores"


def credito(midia, grupo, nome, ordem=1, imagem=True):
    from catalogo.models import Credito

    novo = Credito(grupo=grupo, nome=nome, ordem=ordem)
    if imagem:
        novo.imagem = f"catalogo-creditos/{grupo}-{ordem}.jpg"
        caminho = midia / novo.imagem.name
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(bytes_de_imagem())
    novo.save()
    return novo


def endereco(item):
    return f"/artesanato/creditos/{item.pk}.jpg"


def partes():
    """{título: a parte da página} das que aparecem, na ordem."""
    pagina = miolo(abrir(PAGINA))
    return {
        h2.texto(): parte
        for parte in pagina.todos("section")
        for h2 in parte.todos("h2")
    }


def test_as_duas_partes(midia):
    """ "As duas partes": a equipe com foto e nome; os realizadores com a logo."""
    segunda = credito(midia, "equipe", "Segunda pessoa", ordem=2)
    primeira = credito(midia, "equipe", "Primeira pessoa")
    com_logo = credito(midia, "realizador", "Com logo")
    credito(midia, "realizador", "Sem logo", ordem=2, imagem=False)

    achadas = partes()

    assert list(achadas) == [EQUIPE, REALIZADORES]
    pessoas = list(achadas[EQUIPE].todos("li"))
    assert [p.texto() for p in pessoas] == ["Primeira pessoa", "Segunda pessoa"]
    for pessoa, item in zip(pessoas, (primeira, segunda), strict=True):
        assert [i.attrs["src"] for i in pessoa.todos("img")] == [endereco(item)]
    logo, nome = achadas[REALIZADORES].todos("li")
    (imagem,) = logo.todos("img")
    assert (imagem.attrs["src"], imagem.attrs["alt"]) == (
        endereco(com_logo),
        "Com logo",
    )
    assert logo.texto() == ""
    assert nome.texto() == "Sem logo" and not list(nome.todos("img"))

    resposta = Client().get(endereco(com_logo))
    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "image/jpeg"
    assert "no-cache" in resposta["Cache-Control"]
    assert Client().post(endereco(com_logo)).status_code == 405


@pytest.mark.parametrize(
    "grupo, titulo", [("equipe", EQUIPE), ("realizador", REALIZADORES)]
)
def test_grupo_vazio_na_pagina(midia, grupo, titulo):
    """ "Grupo vazio na página": só aparece a parte de quem tem alguém."""
    assert partes() == {}

    credito(midia, grupo, "Alguém")

    assert list(partes()) == [titulo]


def test_pessoa_excluida(client, midia):
    """ "Pessoa excluída": o nome e a imagem antiga saem no pedido seguinte."""
    pessoa = credito(midia, "equipe", "Vai sair")
    antiga = Client().get(endereco(pessoa))
    antiga = b"".join(antiga.streaming_content)
    client.force_login(personagem("adm_artesaos"))
    painel = f"/painel/catalogo/{pessoa.pk}/"
    dados = {"grupo": "equipe", "nome": "Vai sair", "ordem": "1"}

    nova = arquivo_enviado(bytes_de_imagem(tamanho=(90, 60), cor="green"))
    with efetivando():
        assert client.post(painel, dados | {"imagem": nova}).status_code == 302
    depois = Client().get(endereco(pessoa))
    assert b"".join(depois.streaming_content) != antiga

    with efetivando():
        client.post(f"{painel}excluir/")
    assert "Vai sair" not in texto_visivel(Client().get(PAGINA))
    assert Client().get(endereco(pessoa)).status_code == 404


def test_sem_imagem(midia):
    """ "As duas partes" (design: sem imagem, o endereço responde 404)."""
    pessoa = credito(midia, "equipe", "Sem foto", imagem=False)

    assert Client().get(endereco(pessoa)).status_code == 404
    (item,) = partes()[EQUIPE].todos("li")
    assert item.texto() == "Sem foto" and not list(item.todos("img"))


def test_aviso_no_cadastro(client):
    """ "Aviso no cadastro": no site e no PDF, com autorização."""
    client.force_login(personagem("adm_artesaos"))

    texto = texto_visivel(client.get("/painel/catalogo/novo/"))

    assert "no site" in texto and "PDF" in texto and "autorização" in texto
