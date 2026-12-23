"""Mudança add-modelos-3d, issue #9: biblioteca pública.

Requisitos "Visualização no navegador", "Download", "Versão leve automática" e
"Autor e licença". Girar o modelo depende do navegador e é conferido à parte.
"""

import html
import re
from urllib.parse import urlsplit

import pytest
from conftest import (
    BIBLIOTECA,
    RAIZ,
    cadastrar_modelo,
    cubo,
    enviar_modelo,
    excluir_modelo,
    modelo_pronto,
    personagem,
    stl_binario,
    stl_texto,
    toro,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

TAMANHO = r"\d+(?:[.,]\d+)?\s*(?:bytes?|KB|kB|KiB|MB|MiB)"


@pytest.fixture
def cadastro(client):
    """Alguém que pode cadastrar já entrou. O visitante usa outro `Client`."""
    client.force_login(personagem("com_modelos_3d"))
    return client


def ler(endereco):
    resposta = Client().get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return html.unescape(resposta.content.decode()).replace("\xa0", " ")


def corpo(resposta):
    assert resposta.status_code == 200, resposta.status_code
    if resposta.streaming:
        return b"".join(resposta.streaming_content)
    return resposta.content


def pagina(modelo):
    return f"{BIBLIOTECA}{modelo.slug}/"


def scripts(texto):
    return re.findall(r"""<script\b[^>]*\bsrc=["']([^"']+)""", texto)


def test_biblioteca_vazia():
    """Modelos cadastráveis: a lista abre sem nenhum modelo."""
    ler(BIBLIOTECA)


def test_lista_em_ordem_alfabetica_com_24_por_pagina(midia):
    """Modelos cadastráveis, "Modelo novo" (design: ordem e `?page=`)."""
    for n in [*range(13, 26), *range(1, 13)]:
        modelo_pronto(midia, f"Modelo {n:02}")

    def nomes(endereco):
        return re.findall(r'href="/modelos-3d/modelo-(\d\d)/"', ler(endereco))

    def sem_repetir(lista):
        return list(dict.fromkeys(lista))

    todos = [f"{n:02}" for n in range(1, 26)]
    assert sem_repetir(nomes(BIBLIOTECA)) == todos[:24]
    assert sem_repetir(nomes(BIBLIOTECA + "?page=2")) == todos[24:]
    assert "?page=2" in ler(BIBLIOTECA), "falta a ligação para a página seguinte"


@pytest.mark.parametrize("valor", ["abc", "0", "999"])
def test_pagina_que_nao_existe(midia, valor):
    """Modelos cadastráveis (design: `?page=` digitado à mão não quebra)."""
    modelo_pronto(midia)

    assert Client().get(f"{BIBLIOTECA}?page={valor}").status_code in (200, 404)


@pytest.mark.parametrize(
    "licenca, caminho",
    [
        ("cc0", "publicdomain/zero/1.0"),
        ("cc-by", "licenses/by/4.0"),
        ("cc-by-sa", "licenses/by-sa/4.0"),
        ("cc-by-nc", "licenses/by-nc/4.0"),
        ("cc-by-nc-sa", "licenses/by-nc-sa/4.0"),
    ],
)
def test_autor_e_licenca(midia, licenca, caminho):
    """Autor e licença, "Página do modelo": nome e ligação para o texto."""
    modelo = modelo_pronto(midia, licenca=licenca, autor="Museu de exemplo")

    texto = ler(pagina(modelo))

    assert "Museu de exemplo" in texto
    ligacao = re.search(
        rf'<a\b[^>]*href="https://creativecommons\.org/{caminho}[^"]*"[^>]*>(.*?)</a>',
        texto,
        re.DOTALL,
    )
    assert ligacao, "falta a ligação para o texto da licença"
    assert re.search(r"CC|Creative Commons", ligacao[1]), ligacao[1]


def test_pagina_do_modelo(cadastro):
    """Visualização no navegador e Download (design: o que a página mostra)."""
    modelo = cadastrar_modelo(cadastro, arquivo=stl_binario(toro(37, 23)))

    texto = ler(pagina(modelo))

    for esperado in (modelo.nome, modelo.descricao, modelo.autor):
        assert esperado in texto
    assert re.search(r"\b1[.\s]?702\b", texto), "falta o número de triângulos"
    botao = re.search(
        rf'<a\b[^>]*href="{pagina(modelo)}original\.stl"[^>]*>(.*?)</a>',
        texto,
        re.DOTALL,
    )
    assert botao, "falta o botão de download"
    assert "Baixar STL" in botao[1]
    assert re.search(TAMANHO, botao[1]), botao[1]


@pytest.mark.parametrize(
    "conteudo",
    [
        lambda: stl_binario(cabecalho=b"texto no cabecalho"),
        lambda: stl_texto(fim="\r\n"),
    ],
    ids=["binario", "texto"],
)
def test_baixar_o_original(cadastro, conteudo):
    """Download, "Baixar": os bytes cadastrados, como anexo `<slug>.stl`."""
    original = conteudo()
    modelo = cadastrar_modelo(cadastro, arquivo=original, nome_do_arquivo="meu.stl")

    resposta = Client().get(pagina(modelo) + "original.stl")

    assert corpo(resposta) == original
    assert resposta["Content-Type"] == "model/stl"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    anexo = resposta["Content-Disposition"]
    assert anexo.startswith("attachment")
    assert f'filename="{modelo.slug}.stl"' in anexo


def test_versao_leve_entregue(cadastro):
    """Versão leve automática, "Envio de STL": a leve sai como `model/stl`."""
    modelo = cadastrar_modelo(cadastro)

    resposta = Client().get(pagina(modelo) + "leve.stl?v=qualquer")

    with modelo.leve.open("rb") as leve:
        assert corpo(resposta) == leve.read()
    assert resposta["Content-Type"] == "model/stl"
    assert resposta["X-Content-Type-Options"] == "nosniff"


def test_pagina_usa_a_leve_e_o_endereco_muda_na_troca(cadastro):
    """Versão leve automática, "Envio de STL" (design: cache com `?v=`)."""
    modelo = cadastrar_modelo(cadastro)

    def versao():
        texto = ler(pagina(modelo))
        achado = re.findall(rf"{pagina(modelo)}leve\.stl\?v=([\w-]+)", texto)
        assert achado, "a página não aponta para a versão leve"
        modelo.refresh_from_db()
        nomes = {
            arquivo.name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            for arquivo in (modelo.original, modelo.leve)
        }
        assert set(achado) <= nomes, "`v` é o nome no disco, sem extensão"
        return set(achado)

    antes = versao()
    assert versao() == antes
    enviar_modelo(cadastro, modelo, arquivo=stl_binario(cubo(1, 2, 3)))

    assert versao().isdisjoint(antes)


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
@pytest.mark.parametrize("sufixo", [None, "", "leve.stl", "original.stl"])
def test_so_get_e_head(midia, metodo, sufixo):
    """Download (design: as telas públicas só aceitam GET e HEAD)."""
    modelo = modelo_pronto(midia)
    endereco = BIBLIOTECA if sufixo is None else pagina(modelo) + sufixo

    assert getattr(Client(), metodo)(endereco).status_code == 405


@pytest.mark.parametrize("sufixo", [None, "", "leve.stl", "original.stl"])
def test_head(midia, sufixo):
    """Download (design: HEAD é aceito)."""
    modelo = modelo_pronto(midia)
    endereco = BIBLIOTECA if sufixo is None else pagina(modelo) + sufixo

    assert Client().head(endereco).status_code == 200


@pytest.mark.parametrize("sufixo", ["", "leve.stl", "original.stl"])
def test_modelo_excluido_ou_inexistente(cadastro, sufixo):
    """Quem cadastra, "Exclusão": some da biblioteca."""
    modelo = cadastrar_modelo(cadastro)
    excluir_modelo(cadastro, modelo)

    for slug in (modelo.slug, "nao-existe"):
        assert Client().get(f"{BIBLIOTECA}{slug}/{sufixo}").status_code == 404
    assert f"{pagina(modelo)}" not in ler(BIBLIOTECA)


def test_media_nao_e_publicada(midia):
    """Download (design: o arquivo só sai pelo endereço do modelo)."""
    modelo = modelo_pronto(midia)

    assert Client().get(f"/media/{modelo.original.name}").status_code == 404


def test_pagina_inicial_leva_a_biblioteca():
    """Modelos cadastráveis (design: ligação na página inicial)."""
    assert f'href="{BIBLIOTECA}"' in ler("/")


def test_so_a_pagina_do_modelo_carrega_o_visualizador(cadastro, midia):
    """Visualização no navegador, "Girar o modelo" (design: um arquivo só)."""
    modelo = modelo_pronto(midia)

    do_modelo = scripts(ler(pagina(modelo)))

    assert any(s.endswith("js/visualizador.js") for s in do_modelo), do_modelo
    assert [s for s in do_modelo if urlsplit(s).netloc] == []
    outras = [ler(BIBLIOTECA), ler("/")]
    for endereco in ("/painel/", "/painel/modelos/", f"/painel/modelos/{modelo.pk}/"):
        outras.append(cadastro.get(endereco).content.decode())
    for texto in outras:
        assert "visualizador" not in " ".join(scripts(texto))


def test_aviso_sem_javascript(midia):
    """Visualização no navegador (design: sem JavaScript, aviso e download)."""
    modelo = modelo_pronto(midia)

    texto = ler(pagina(modelo))

    avisos = re.findall(r"<noscript\b[^>]*>(.*?)</noscript>", texto, re.DOTALL)
    assert any(re.sub(r"<[^>]*>", "", aviso).strip() for aviso in avisos)
    assert f'href="{pagina(modelo)}original.stl"' in texto


@pytest.mark.parametrize(
    "rotulo",
    [
        "Girar para a esquerda",
        "Girar para a direita",
        "Aproximar",
        "Afastar",
        "Voltar ao início",
        "Carregando",
        "WebGL",
    ],
)
def test_textos_do_visualizador(midia, rotulo):
    """Visualização no navegador, "Girar o modelo" (design: botões e avisos).

    Podem vir do servidor ou ser criados pelo próprio visualizador.
    """
    modelo = modelo_pronto(midia)
    fontes = (RAIZ / "frontend" / "src").rglob("*.js")
    texto = ler(pagina(modelo))
    texto += "".join(f.read_text(encoding="utf-8") for f in fontes)

    assert rotulo.lower() in texto.lower()
