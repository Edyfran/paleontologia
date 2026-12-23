"""Mudança add-modelos-3d, issue #9: cadastro pelo painel, permissões e log.

Requisitos "Modelos cadastráveis", "Quem cadastra" e "Autor e licença", e as
regras do design sobre campos, telas e log. Os arquivos estão em
test_modelos3d_arquivos.py, e as telas públicas em test_modelos3d_publico.py.
"""

import html
import re

import pytest
from conftest import (
    BIBLIOTECA,
    LIVRE_PARA_MODELOS,
    NOVO_MODELO,
    PAINEL_MODELOS,
    PERSONAGENS,
    VARIAS_CONEXOES,
    arquivos_no_disco,
    cadastrar_modelo,
    consertar_o_log,
    cubo,
    dados_do_modelo,
    enviar_modelo,
    excluir_modelo,
    itens_do_log,
    modelo_pronto,
    modelos,
    pede_login,
    personagem,
    quebrar_o_log,
    stl_binario,
    tem_erro,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

LICENCAS = ("cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa")
NEGADOS = sorted(set(PERSONAGENS) - set(LIVRE_PARA_MODELOS))
SECAO = "biblioteca-3d"


def entrar(client, quem="com_modelos_3d"):
    usuario = personagem(quem)
    client.force_login(usuario)
    return usuario


def gravado():
    return list(modelos().values())


def enderecos(modelo):
    tela = f"{PAINEL_MODELOS}{modelo.pk}/"
    return PAINEL_MODELOS, NOVO_MODELO, tela, tela + "excluir/"


def tentar_alterar(client, modelo):
    """Os três POSTs do painel, com dados que dariam certo para quem pode."""
    return (
        enviar_modelo(client, nome="Invasor"),
        enviar_modelo(client, modelo, nome="Invasor", arquivo=stl_binario()),
        excluir_modelo(client, modelo),
    )


# Permissões.


@pytest.mark.parametrize("quem", NEGADOS)
def test_quem_nao_cadastra(client, midia, quem):
    """Quem cadastra, "Pessoa sem a permissão": GET e POST diretos recusados."""
    modelo = modelo_pronto(midia)
    antes = gravado(), arquivos_no_disco(midia)
    entrar(client, quem)

    *telas, excluir = enderecos(modelo)
    for endereco in telas:
        assert client.get(endereco).status_code == 403, endereco
    assert client.get(excluir).status_code in (403, 405)
    for resposta in tentar_alterar(client, modelo):
        assert resposta.status_code == 403

    assert (gravado(), arquivos_no_disco(midia)) == antes
    assert itens_do_log() == []


def test_sem_login(client, midia):
    """Quem cadastra, "Pessoa sem a permissão": visitante vai para a entrada."""
    modelo = modelo_pronto(midia)
    antes = gravado(), arquivos_no_disco(midia)

    *telas, excluir = enderecos(modelo)
    for endereco in telas:
        pede_login(client.get(endereco), endereco)
    assert client.get(excluir).status_code in (302, 405)
    for resposta, endereco in zip(
        tentar_alterar(client, modelo), (NOVO_MODELO, telas[2], excluir), strict=True
    ):
        pede_login(resposta, endereco)

    assert (gravado(), arquivos_no_disco(midia)) == antes


@pytest.mark.parametrize("quem", LIVRE_PARA_MODELOS)
def test_quem_cadastra_altera_e_exclui(client, quem):
    """Quem cadastra, "Pessoa com a permissão" (e administradores): publica."""
    entrar(client, quem)
    for endereco in (PAINEL_MODELOS, NOVO_MODELO):
        assert client.get(endereco).status_code == 200, endereco

    modelo = cadastrar_modelo(client)

    assert Client().get(f"{BIBLIOTECA}{modelo.slug}/").status_code == 200
    assert client.get(f"{PAINEL_MODELOS}{modelo.pk}/").status_code == 200
    assert enviar_modelo(client, modelo, nome="Outro nome").status_code == 302
    assert modelos().get().nome == "Outro nome"
    assert excluir_modelo(client, modelo).status_code == 302
    assert not modelos().exists()


def test_excluir_por_get_nao_exclui(client, midia):
    """Quem cadastra, "Exclusão" (design: só por POST)."""
    modelo = modelo_pronto(midia)
    entrar(client)
    antes = gravado(), arquivos_no_disco(midia)

    resposta = client.get(f"{PAINEL_MODELOS}{modelo.pk}/excluir/")

    assert resposta.status_code in (302, 405)
    assert (gravado(), arquivos_no_disco(midia)) == antes
    assert itens_do_log() == []


def test_post_sem_csrf(midia):
    """Quem cadastra (CLAUDE.md: alteração só com o token)."""
    client = Client(enforce_csrf_checks=True)
    entrar(client)
    modelo = modelo_pronto(midia)
    antes = gravado()

    for resposta in tentar_alterar(client, modelo):
        assert resposta.status_code == 403

    assert gravado() == antes


def test_modelo_que_nao_existe(client):
    """Quem cadastra (design: telas por id)."""
    entrar(client)

    assert client.get(f"{PAINEL_MODELOS}999999/").status_code == 404
    assert client.post(f"{PAINEL_MODELOS}999999/excluir/").status_code == 404


@pytest.mark.parametrize("quem", sorted(PERSONAGENS))
def test_menu(client, quem):
    """Quem cadastra (design: "Modelos 3D" no menu para quem pode)."""
    entrar(client, quem)

    pagina = client.get("/painel/").content.decode()
    nav = re.search(r"<nav\b.*?</nav>", pagina, re.DOTALL).group(0)

    pode = quem in LIVRE_PARA_MODELOS
    assert (f'href="{PAINEL_MODELOS}"' in nav) is pode
    assert ("Modelos 3D" in nav) is pode


def test_telas_do_painel(client, midia):
    """Modelos cadastráveis (design: campos, licenças e exclusão pela lista)."""
    modelo = modelo_pronto(midia, "Crânio de exemplo")
    entrar(client)

    lista = client.get(PAINEL_MODELOS).content.decode()
    novo = client.get(NOVO_MODELO).content.decode()
    edicao = client.get(f"{PAINEL_MODELOS}{modelo.pk}/").content.decode()

    assert "Crânio de exemplo" in lista
    assert f'href="{PAINEL_MODELOS}{modelo.pk}/"' in lista
    formulario = re.search(
        rf'<form\b[^>]*action="{PAINEL_MODELOS}{modelo.pk}/excluir/"[^>]*>.*?</form>',
        lista,
        re.DOTALL,
    )
    assert formulario, "a lista não tem o formulário de exclusão"
    assert re.search(r'method="post"', formulario[0], re.IGNORECASE)
    assert "csrfmiddlewaretoken" in formulario[0]
    for pagina in (novo, edicao):
        assert 'enctype="multipart/form-data"' in pagina
        for nome in ("nome", "descricao", "autor", "licenca", "arquivo"):
            assert f'name="{nome}"' in pagina, nome
        opcoes = re.search(r'name="licenca".*?</select>', pagina, re.DOTALL)[0]
        assert [v for v in re.findall(r'value="([^"]*)"', opcoes) if v] == list(
            LICENCAS
        )
    assert "Crânio de exemplo" in edicao
    campo = re.search(r'<input\b[^>]*name="arquivo"[^>]*>', edicao)[0]
    assert not re.search(r"\brequired\b", campo), "na edição o arquivo é opcional"


# Campos.


def test_modelo_novo(client):
    """Modelos cadastráveis, "Modelo novo": gravado e público, sem login."""
    entrar(client)

    modelo = cadastrar_modelo(client)

    dados = dados_do_modelo()
    assert {c: getattr(modelo, c) for c in dados} == dados
    assert modelo.slug and modelo.triangulos == len(cubo()) and modelo.criado_em
    visitante = Client()
    lista = visitante.get(BIBLIOTECA).content.decode()
    assert f'href="{BIBLIOTECA}{modelo.slug}/"' in lista
    assert dados["nome"] in html.unescape(lista)
    assert visitante.get(f"{BIBLIOTECA}{modelo.slug}/").status_code == 200


@pytest.mark.parametrize(
    "campos",
    [
        {"nome": "n" * 120},
        {"descricao": "d" * 3000},
        {"descricao": ""},
        {"autor": "a" * 200},
        *({"licenca": valor} for valor in LICENCAS),
    ],
    ids=lambda c: f"{next(iter(c))}-{len(next(iter(c.values())))}",
)
def test_campos_aceitos(client, campos):
    """Modelos cadastráveis e Autor e licença (design: limites e lista)."""
    entrar(client)

    modelo = cadastrar_modelo(client, **campos)

    for campo, valor in campos.items():
        assert getattr(modelo, campo) == valor
    assert client.get(f"{BIBLIOTECA}{modelo.slug}/").status_code == 200


ERRADOS = [
    {"nome": ""},
    {"nome": "   "},
    {"nome": "n" * 121},
    {"descricao": "d" * 3001},
    {"autor": ""},
    {"autor": "   "},
    {"autor": "a" * 201},
    {"licenca": ""},
    {"licenca": "cc-by-nd"},
    {"licenca": "todos os direitos reservados"},
]


@pytest.mark.parametrize(
    "campos", ERRADOS, ids=lambda c: f"{next(iter(c))}-{next(iter(c.values()))[:12]!r}"
)
def test_campos_recusados(client, midia, campos):
    """Autor e licença (design: obrigatórios, limites e licença da lista)."""
    entrar(client)

    resposta = enviar_modelo(client, **campos)

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not modelos().exists()
    assert arquivos_no_disco(midia) == set()
    assert itens_do_log() == []


def test_arquivo_obrigatorio_no_cadastro(client):
    """Modelos cadastráveis (design: cadastro com arquivo)."""
    entrar(client)

    resposta = enviar_modelo(client, arquivo=None)

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not modelos().exists()


def test_edicao_com_campo_errado_nao_muda_nada(client, midia):
    """Modelos cadastráveis (design: edição confere os mesmos campos)."""
    entrar(client)
    modelo = cadastrar_modelo(client)
    antes = gravado(), arquivos_no_disco(midia)

    resposta = enviar_modelo(client, modelo, autor="", arquivo=stl_binario(cubo(1)))

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert (gravado(), arquivos_no_disco(midia)) == antes


@pytest.mark.parametrize("nome", ["Pegada", "n" * 120, "???"])
def test_nomes_repetidos(client, nome):
    """Modelos cadastráveis (design: slug único, mesmo com o mesmo nome)."""
    entrar(client)

    tres = [cadastrar_modelo(client, nome=nome) for _ in range(3)]

    slugs = [m.slug for m in tres]
    assert len(set(slugs)) == 3 and all(slugs), slugs
    for slug in slugs:
        assert re.fullmatch(r"[-\w]+", slug), slug
        assert client.get(f"{BIBLIOTECA}{slug}/").status_code == 200, slug


def test_slug_nao_muda_ao_renomear(client):
    """Modelos cadastráveis (design: o slug não muda)."""
    entrar(client)
    modelo = cadastrar_modelo(client)
    slug = modelo.slug

    assert enviar_modelo(client, modelo, nome="Nome novo").status_code == 302

    modelo.refresh_from_db()
    assert (modelo.nome, modelo.slug) == ("Nome novo", slug)
    pagina = client.get(f"{BIBLIOTECA}{slug}/").content.decode()
    assert "Nome novo" in pagina


def test_html_escrito_nao_e_executado(client):
    """Autor e licença (CLAUDE.md: o que foi digitado sai escapado)."""
    entrar(client)
    mal = '"><script>alert(1)</script>'
    modelo = cadastrar_modelo(
        client, nome=f"N{mal}", descricao=f"D{mal}", autor=f"A{mal}"
    )

    for endereco in (
        BIBLIOTECA,
        f"{BIBLIOTECA}{modelo.slug}/",
        PAINEL_MODELOS,
        f"{PAINEL_MODELOS}{modelo.pk}/",
    ):
        resposta = client.get(endereco)
        assert resposta.status_code == 200, endereco
        pagina = resposta.content.decode()
        assert "<script>alert" not in pagina, endereco
        assert "&lt;script&gt;alert" in pagina, endereco


# Log.


def test_log_de_criar_e_excluir(client):
    """Quem cadastra (design: `criou` e `excluiu`, na seção biblioteca-3d)."""
    usuario = entrar(client)
    modelo = cadastrar_modelo(client)
    excluir_modelo(client, modelo)

    item = "Modelo 3D Pegada de terópode"
    criou, excluiu = itens_do_log()
    assert (criou[0], criou[1], criou[3]) == ("criou", item, SECAO)
    assert (excluiu[0], excluiu[1], excluiu[3]) == ("excluiu", item, SECAO)

    from registro.models import Registro

    assert {r.autor for r in Registro.objects.all()} == {usuario}


@pytest.mark.parametrize(
    "campos, citados",
    [
        ({"nome": "Outro nome"}, ["nome"]),
        ({"descricao": "Texto reservado"}, ["descri"]),
        ({"autor": "Outro laboratório"}, ["autor"]),
        ({"licenca": "cc0"}, ["licen"]),
        ({"arquivo": True}, ["arquivo|original"]),
        ({"autor": "Outro laboratório", "licenca": "cc0"}, ["autor", "licen"]),
    ],
    ids=["nome", "descricao", "autor", "licenca", "arquivo", "dois"],
)
def test_log_de_alterar(client, campos, citados):
    """Quem cadastra (design: `alterou` com os nomes dos campos que mudaram)."""
    entrar(client)
    modelo = cadastrar_modelo(client)
    antes = len(itens_do_log())
    if campos.get("arquivo"):
        campos = {"arquivo": stl_binario(cubo(1, 2, 3))}

    assert enviar_modelo(client, modelo, **campos).status_code == 302

    ((acao, item, detalhe, secao),) = itens_do_log(antes)
    nomes = {modelo.nome, campos.get("nome", modelo.nome)}
    assert (acao, secao) == ("alterou", SECAO)
    assert item in {f"Modelo 3D {nome}" for nome in nomes}
    for citado in citados:
        assert re.search(citado, detalhe), detalhe
    assert len(detalhe.split(",")) == len(citados), detalhe
    assert "reservado" not in detalhe and "laboratório" not in detalhe


def test_sem_mudanca_nao_registra(client, midia):
    """Quem cadastra (design: sem mudança, não registra)."""
    entrar(client)
    modelo = cadastrar_modelo(client)
    antes = itens_do_log(), arquivos_no_disco(midia)

    assert enviar_modelo(client, modelo).status_code == 302

    assert (itens_do_log(), arquivos_no_disco(midia)) == antes


@VARIAS_CONEXOES
@pytest.mark.parametrize("no_commit", [False, True], ids=["gravacao", "commit"])
@pytest.mark.parametrize("acao", ["criar", "editar", "trocar", "excluir"])
def test_falha_do_log_desfaz(midia, acao, no_commit):
    """Quem cadastra, "Exclusão" (design: apaga só depois da transação).

    Se a gravação falha, nada muda, os arquivos em uso ficam e os novos somem.
    """
    client = Client(raise_request_exception=False)
    entrar(client)
    modelo = cadastrar_modelo(client)
    antes = gravado(), arquivos_no_disco(midia)
    quebrar_o_log(no_commit)
    try:
        resposta = {
            "criar": lambda: enviar_modelo(client),
            "editar": lambda: enviar_modelo(client, modelo, nome="Outro"),
            "trocar": lambda: enviar_modelo(client, modelo, arquivo=stl_binario()),
            "excluir": lambda: excluir_modelo(client, modelo),
        }[acao]()
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert (gravado(), arquivos_no_disco(midia)) == antes
