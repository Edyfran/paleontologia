"""Mudança add-catalogo-artesaos, issue #6: equipe e realizadores no painel.

Requisito "Equipe e realizadores".
"""

import io
import re
from pathlib import Path

import pytest
from conftest import (
    arquivo_enviado,
    arquivos_no_disco,
    bytes_de_imagem,
    efetivando,
    itens_do_log,
    pede_login,
    personagem,
    tem_erro,
    texto_visivel,
)
from django.test import Client
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

LISTA = "/painel/catalogo/"
NOVO = "/painel/catalogo/novo/"
ROTULOS = {"equipe": "Equipe do catálogo", "realizador": "Realizador do catálogo"}


def tela(credito):
    return f"{LISTA}{credito.pk}/"


def creditos():
    from catalogo.models import Credito

    return Credito.objects.order_by("pk")


def dados(**campos):
    return {"grupo": "equipe", "nome": "Pessoa de Exemplo", "ordem": "1"} | campos


def enviar(client, endereco, **campos):
    with efetivando():
        return client.post(endereco, dados(**campos))


def cadastrar(client, **campos):
    resposta = enviar(client, NOVO, **campos)
    assert resposta.status_code == 302, resposta.status_code
    return creditos().last()


@pytest.fixture
def adm(client):
    client.force_login(personagem("adm_artesaos"))
    return client


@pytest.mark.parametrize("grupo", ROTULOS)
def test_cadastrar_com_nome_e_imagem(adm, midia, grupo):
    """Equipe e realizadores: o administrador cadastra com nome e imagem."""
    assert adm.get(NOVO).status_code == 200

    credito = cadastrar(
        adm,
        grupo=grupo,
        imagem=arquivo_enviado(bytes_de_imagem("PNG"), "logo.png"),
    )

    assert (credito.grupo, credito.nome, credito.ordem) == (
        grupo,
        "Pessoa de Exemplo",
        1,
    )
    caminho = Path(credito.imagem.path)
    assert caminho.parent == midia / "catalogo-creditos"
    with Image.open(caminho) as imagem:
        assert imagem.format == "JPEG"
    assert "Pessoa de Exemplo" in texto_visivel(adm.get(LISTA))
    assert itens_do_log() == [
        ("criou", f"{ROTULOS[grupo]}: Pessoa de Exemplo", "", "artesaos")
    ]


def test_imagem_sem_metadados_e_no_painel(adm):
    """Equipe e realizadores (design: a imagem passa pelo mesmo `processar`)."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    credito = cadastrar(
        adm, imagem=arquivo_enviado(bytes_de_imagem(exif=exif, tamanho=(30, 20)))
    )

    resposta = adm.get(f"{LISTA}{credito.pk}/imagem.jpg")

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "image/jpeg"
    gravado = b"".join(resposta.streaming_content)
    assert b"secret" not in gravado
    assert dict(Image.open(io.BytesIO(gravado)).getexif()) == {}


def test_imagem_e_opcional(adm):
    """Equipe e realizadores (design: `imagem` opcional)."""
    credito = cadastrar(adm)
    assert not credito.imagem
    assert adm.get(f"{LISTA}{credito.pk}/imagem.jpg").status_code == 404


@pytest.mark.parametrize(
    "campos",
    [
        {"nome": ""},
        {"nome": "x" * 121},
        {"grupo": "outro"},
        {"ordem": "-1"},
        {"ordem": "1000"},
        {"ordem": "abc"},
        {"imagem": "texto"},
        {"imagem": "grande"},
    ],
    ids=repr,
)
def test_dados_recusados(adm, midia, campos):
    """Equipe e realizadores (design: limites dos campos)."""
    conteudos = {
        "texto": b"nao sou imagem",
        "grande": bytes_de_imagem() + bytes(10 * 1024 * 1024),
    }
    if "imagem" in campos:
        campos = {"imagem": arquivo_enviado(conteudos[campos["imagem"]])}

    resposta = enviar(adm, NOVO, **campos)

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not creditos().exists()
    assert arquivos_no_disco(midia) == set()


@pytest.mark.parametrize("grupo", ROTULOS)
def test_no_maximo_30_por_grupo(adm, grupo):
    """Equipe e realizadores (design: no máximo 30 por grupo)."""
    from catalogo.models import Credito

    for n in range(30):
        Credito.objects.create(grupo=grupo, nome=f"Nome {n}", ordem=n)

    resposta = enviar(adm, NOVO, grupo=grupo)

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert creditos().count() == 30
    outro = next(g for g in ROTULOS if g != grupo)
    assert enviar(adm, NOVO, grupo=outro).status_code == 302


@pytest.mark.parametrize("grupo", ROTULOS)
def test_alterar(adm, grupo):
    """Equipe e realizadores (design: alterar e registrar os campos)."""
    credito = cadastrar(adm, grupo=grupo)
    assert adm.get(tela(credito)).status_code == 200

    resposta = enviar(adm, tela(credito), grupo=grupo, ordem="9")

    assert resposta.status_code == 302
    credito.refresh_from_db()
    assert credito.ordem == 9
    acao, item, detalhe, secao = itens_do_log(1)[0]
    assert (acao, item, secao) == (
        "alterou",
        f"{ROTULOS[grupo]}: Pessoa de Exemplo",
        "artesaos",
    )
    assert "ordem" in detalhe


def test_trocar_a_imagem_apaga_o_arquivo_antigo(adm, midia):
    """Equipe e realizadores (design: o arquivo antigo sai do disco ao trocar)."""
    credito = cadastrar(adm, imagem=arquivo_enviado())
    antigo = Path(credito.imagem.path)

    enviar(adm, tela(credito), imagem=arquivo_enviado(bytes_de_imagem(cor="blue")))

    credito.refresh_from_db()
    novo = Path(credito.imagem.path)
    assert novo != antigo
    assert arquivos_no_disco(midia) == {novo}


def test_remover_a_imagem(adm, midia):
    """Equipe e realizadores (design: `remover_imagem`)."""
    credito = cadastrar(adm, imagem=arquivo_enviado())
    assert 'name="remover_imagem"' in adm.get(tela(credito)).content.decode()

    assert enviar(adm, tela(credito), remover_imagem="on").status_code == 302

    credito.refresh_from_db()
    assert not credito.imagem
    assert arquivos_no_disco(midia) == set()


@pytest.mark.parametrize("grupo", ROTULOS)
def test_excluir(adm, midia, grupo):
    """Equipe e realizadores (design: excluir por POST, depois de confirmar)."""
    credito = cadastrar(adm, grupo=grupo, imagem=arquivo_enviado())
    excluir = f"{tela(credito)}excluir/"

    adm.get(excluir)
    assert creditos().count() == 1, "GET não exclui"
    assert len(arquivos_no_disco(midia)) == 1

    with efetivando():
        assert adm.post(excluir).status_code == 302

    assert not creditos().exists()
    assert arquivos_no_disco(midia) == set()
    assert itens_do_log(1) == [
        ("excluiu", f"{ROTULOS[grupo]}: Pessoa de Exemplo", "", "artesaos")
    ]


@pytest.mark.parametrize(
    "quem", ["artesao", "guia", "sem_papel", "adm_turismo", "com_modelos_3d"]
)
def test_quem_nao_administra_artesaos(client, midia, quem):
    """Equipe e realizadores: só o administrador cadastra."""
    from catalogo.models import Credito

    credito = Credito.objects.create(grupo="equipe", nome="Fica", ordem=1)
    client.force_login(personagem(quem))
    enderecos = [
        LISTA,
        NOVO,
        tela(credito),
        f"{tela(credito)}excluir/",
        f"{tela(credito)}imagem.jpg",
    ]

    for endereco in enderecos:
        assert client.get(endereco).status_code == 403, endereco
    for endereco in enderecos[1:4]:
        assert client.post(endereco, dados()).status_code == 403, endereco

    assert list(creditos().values_list("nome", "ordem")) == [("Fica", 1)]
    assert itens_do_log() == []


def test_sem_login():
    """Equipe e realizadores: sem login, vai para a entrada."""
    from catalogo.models import Credito

    credito = Credito.objects.create(grupo="equipe", nome="Fica", ordem=1)
    client = Client()

    for endereco in (LISTA, NOVO, tela(credito), f"{tela(credito)}excluir/"):
        pede_login(client.get(endereco), endereco)
        pede_login(client.post(endereco, dados()), endereco)

    assert creditos().count() == 1


def test_sem_csrf():
    """Equipe e realizadores (CLAUDE.md: alteração só com o token)."""
    from catalogo.models import Credito

    credito = Credito.objects.create(grupo="equipe", nome="Fica", ordem=1)
    client = Client(enforce_csrf_checks=True)
    client.force_login(personagem("portal"))

    for endereco in (NOVO, tela(credito), f"{tela(credito)}excluir/"):
        assert client.post(endereco, dados()).status_code == 403, endereco

    assert list(creditos().values_list("nome", flat=True)) == ["Fica"]


@pytest.mark.parametrize("quem", ["portal", "adm_artesaos", "artesao", "adm_turismo"])
def test_menu(client, quem):
    """Equipe e realizadores (design: link no menu de quem administra)."""
    client.force_login(personagem(quem))

    pagina = client.get("/painel/").content.decode()
    nav = re.search(r"<nav\b.*?</nav>", pagina, re.DOTALL)[0]

    ve = quem in ("portal", "adm_artesaos")
    assert (f'href="{LISTA}"' in nav) is ve
    assert ("Equipe e realizadores" in nav) is ve


def test_aviso_de_autorizacao(adm):
    """Equipe e realizadores (design: o formulário pede autorização)."""
    texto = texto_visivel(adm.get(NOVO))
    assert "PDF" in texto and "autoriza" in texto
