"""Mudança add-dinotour, issue #32: mapa como tela inicial do Dinotour.

Requisitos "Mapa como tela inicial", "Marcador por situação" e "Cartão no mapa".
O servidor decide os dados de cada marcador e cartão; o desenho deles, em
JavaScript, é conferido no navegador.
"""

import html
import json
import re
from urllib.parse import urlsplit

import pytest
from conftest import (
    DINOTOUR,
    RAIZ,
    VAZAMENTO,
    criar_local,
    criar_sitio,
    criar_video,
    foto_do_sitio,
    pagina_do_sitio,
    texto_visivel,
    url_da_foto,
    versao_pronta,
)
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

CHAVES = {
    "nome",
    "descricao",
    "latitude",
    "longitude",
    "foto",
    "pagina",
    "rota",
    "foto360",
    "video",
}
VISIVEL = {"latitude": "-7.101010", "longitude": "-37.202020"}


def ler(endereco):
    resposta = Client().get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return resposta.content.decode()


def bloco_do_mapa(fonte):
    return re.search(
        r'(?s)<script\b[^>]*\bid="sitios-do-mapa"[^>]*>(.*?)</script>', fonte
    )


def dados_do_mapa(endereco=DINOTOUR):
    fonte = ler(endereco)
    achado = bloco_do_mapa(fonte)
    assert achado, "a página não traz o json_script sitios-do-mapa"
    assert 'type="application/json"' in achado[0]
    return json.loads(achado[1])


def por_nome(dados):
    nomes = [item["nome"] for item in dados]
    assert len(nomes) == len(set(nomes)), "sítio repetido"
    return {item["nome"]: item for item in dados}


def arquivos_da_pagina(fonte):
    """Endereços que o navegador baixa: script, link e img."""
    achados = re.findall(r'<script\b[^>]*?\bsrc="([^"]*)"', fonte)
    achados += re.findall(r'<link\b[^>]*?\bhref="([^"]*)"', fonte)
    achados += re.findall(r'<img\b[^>]*?\bsrc(?:set)?="([^"]*)"', fonte)
    return [html.unescape(a) for a in achados]


# Os dados.


def test_campos_e_formatos(midia):
    """Mapa como tela inicial, "Abrir o Dinotour"; Cartão no mapa, "Abrir o cartão"."""
    sitio = criar_sitio("Serra Inventada", descricao="Pegadas na laje.", **VISIVEL)
    foto360 = foto_do_sitio(midia, sitio, tipo="foto360")
    foto = foto_do_sitio(midia, sitio)
    foto_do_sitio(midia, sitio)
    foto_do_sitio(midia, sitio, tipo="foto360")
    video = criar_video(sitio)
    versao_pronta(midia, video)
    versao_pronta(midia, criar_video(sitio, "Segundo"))

    (item,) = dados_do_mapa()

    assert set(item) == CHAVES
    assert item["nome"] == "Serra Inventada"
    assert item["descricao"] == "Pegadas na laje."
    assert type(item["latitude"]) is float and type(item["longitude"]) is float
    assert (item["latitude"], item["longitude"]) == (-7.10101, -37.20202)
    assert item["foto"] == url_da_foto(foto)
    assert item["pagina"] == pagina_do_sitio(sitio)
    assert item["foto360"] == f"{pagina_do_sitio(sitio)}#midia-{foto360.pk.hex}"
    assert item["video"] == f"{pagina_do_sitio(sitio)}#midia-{video.pk.hex}"
    (rota,) = re.findall(
        r'href="(https://www\.google\.com/maps/dir/[^"]*)"', ler(pagina_do_sitio(sitio))
    )
    assert item["rota"] == html.unescape(rota)


def test_sitio_sem_midia_360(midia):
    """Marcador por situação, "Sítio sem mídia 360"; Cartão: botões só se houver."""
    criar_sitio("Sem nada")
    so_foto = criar_sitio("Só foto")
    foto_do_sitio(midia, so_foto)
    criar_video(criar_sitio("Vídeo sem arquivo"))
    so_360 = criar_sitio("Só 360")
    foto_do_sitio(midia, so_360, tipo="foto360")

    dados = por_nome(dados_do_mapa())

    for nome in ("Sem nada", "Só foto", "Vídeo sem arquivo"):
        assert (dados[nome]["foto360"], dados[nome]["video"]) == ("", ""), nome
    assert dados["Sem nada"]["foto"] == dados["Só 360"]["foto"] == ""
    assert dados["Só foto"]["foto"] != ""
    assert dados["Só 360"]["foto360"] and dados["Só 360"]["video"] == ""


def test_video_sem_versao_pronta_nao_conta(midia):
    """Cartão no mapa: o do vídeo aponta o primeiro com versão pronta."""
    sitio = criar_sitio()
    criar_video(sitio, "Sem arquivo")
    pronto = criar_video(sitio, "Pronto")
    versao_pronta(midia, pronto, "leve")

    (item,) = dados_do_mapa()

    assert item["video"] == f"{pagina_do_sitio(sitio)}#midia-{pronto.pk.hex}"


def test_ancoras_existem_na_pagina_do_sitio(midia):
    """Cartão no mapa (design: `#midia-<hex>` leva à mídia na página do sítio)."""
    sitio = criar_sitio()
    foto360 = foto_do_sitio(midia, sitio, tipo="foto360")
    video = criar_video(sitio)
    versao_pronta(midia, video)

    fonte = ler(pagina_do_sitio(sitio))

    for uma in (foto360, video):
        assert len(re.findall(rf'\bid="midia-{uma.pk.hex}"', fonte)) == 1, uma.tipo


def test_todos_os_sitios_e_nao_so_os_da_pagina():
    """Mapa como tela inicial: um marcador para cada sítio, em qualquer página."""
    nomes = {f"Lugar {n:02}" for n in range(30)}
    for nome in nomes:
        criar_sitio(nome)

    for endereco in (DINOTOUR, f"{DINOTOUR}?page=2"):
        assert set(por_nome(dados_do_mapa(endereco))) == nomes, endereco


@pytest.mark.parametrize("como", ["opcao", "local"])
def test_sitio_oculto(midia, como):
    """Mapa como tela inicial, "Sítio oculto"."""
    escondido = criar_sitio(
        "Gruta Escondida", ocultar_coordenadas=como == "opcao"
    )  # nas coordenadas de sempre
    foto_do_sitio(midia, escondido)
    foto_do_sitio(midia, escondido, tipo="foto360")
    if como == "local":
        criar_local(sitio=escondido, ocultar_coordenadas=True)
    criar_sitio("Laje Aberta", **VISIVEL)

    fonte = ler(DINOTOUR)

    assert set(por_nome(dados_do_mapa())) == {"Laje Aberta"}
    assert "Gruta Escondida" not in bloco_do_mapa(fonte)[1]
    assert "Gruta Escondida" in texto_visivel(Client().get(DINOTOUR))
    assert pagina_do_sitio(escondido) in fonte
    assert not VAZAMENTO.search(fonte)


@pytest.mark.parametrize("ha_oculto", [False, True])
def test_sem_sitio_a_mostra_nao_ha_mapa(ha_oculto):
    """Mapa como tela inicial (design: sem nenhum à mostra, o mapa não aparece)."""
    # Com um sítio à mostra há mapa; depois que ele some, não há.
    sitio = criar_sitio("Só este")
    assert any(a.endswith("js/mapa.js") for a in arquivos_da_pagina(ler(DINOTOUR)))
    if ha_oculto:
        sitio.ocultar_coordenadas = True
        sitio.save()
    else:
        sitio.delete()

    fonte = ler(DINOTOUR)

    achado = bloco_do_mapa(fonte)
    assert not achado or json.loads(achado[1]) == []
    for arquivo in arquivos_da_pagina(fonte):
        assert not arquivo.endswith(("js/mapa.js", "css/leaflet.css")), arquivo


def test_texto_malicioso_nao_fecha_o_script():
    """Cartão no mapa (design: nada do cadastro vira HTML)."""
    mau = "</script><script>alert(1)</script><!--\"'&"
    criar_sitio(f"Sítio {mau}", descricao=mau)

    fonte = ler(DINOTOUR)

    assert "<script>alert" not in fonte
    (item,) = dados_do_mapa()
    assert (item["nome"], item["descricao"]) == (f"Sítio {mau}", mau)


def test_consultas_nao_crescem(midia):
    """Mapa como tela inicial (design: nenhuma consulta a mais por sítio)."""
    numero = iter(range(100))

    def semear():
        n = next(numero)
        sitio = criar_sitio(f"Ponto {n:02}")
        foto_do_sitio(midia, sitio)
        foto_do_sitio(midia, sitio, tipo="foto360")
        versao_pronta(midia, criar_video(sitio))
        criar_local(sitio=sitio)
        oculto = criar_sitio(f"Oculto {n:02}", ocultar_coordenadas=True)
        foto_do_sitio(midia, oculto)

    def contar():
        with CaptureQueriesContext(connection) as capturadas:
            assert len(dados_do_mapa()) >= 1
        return len(capturadas)

    semear()
    antes = contar()
    for _ in range(14):
        semear()
    assert contar() == antes


# A biblioteca e o desenho do mapa.


def test_nada_de_outro_site_na_pagina(midia):
    """Mapa como tela inicial (design: biblioteca, estilos e marcadores do portal)."""
    foto_do_sitio(midia, criar_sitio())

    arquivos = arquivos_da_pagina(ler(DINOTOUR))

    assert any(a.endswith("js/mapa.js") for a in arquivos)
    assert any(a.endswith("css/leaflet.css") for a in arquivos)
    assert [a for a in arquivos if urlsplit(a).netloc] == []


def test_mapa_lido_do_ambiente(iniciar_portal, settings):
    """Mapa como tela inicial (design: `PORTAL_MAPA_URL` e `PORTAL_MAPA_CREDITO`)."""
    endereco = "https://desenho.exemplo.invalid/{z}/{x}/{y}.png"
    credito = "Desenho de teste do ambiente"
    # O design não diz os nomes em settings: acha os que receberam os valores.
    codigo = (
        "from django.conf import settings\n"
        f"for valor in ({endereco!r}, {credito!r}):\n"
        "    print([n for n in dir(settings)\n"
        "           if n.isupper() and getattr(settings, n) == valor][0])\n"
    )
    feito = iniciar_portal(
        codigo, PORTAL_MAPA_URL=endereco, PORTAL_MAPA_CREDITO=credito
    )
    assert feito.returncode == 0, feito.stderr
    nome_do_endereco, nome_do_credito = feito.stdout.split()

    # Sem as variáveis, há um endereço do OpenTopoMap e um crédito.
    assert "opentopomap.org" in getattr(settings, nome_do_endereco)
    assert "{z}" in getattr(settings, nome_do_endereco)
    padrao = getattr(settings, nome_do_credito)
    assert padrao
    criar_sitio()
    assert padrao in html.unescape(ler(DINOTOUR))
    # A página usa o que está em settings.
    setattr(settings, nome_do_endereco, endereco)
    setattr(settings, nome_do_credito, credito)
    fonte = html.unescape(ler(DINOTOUR))
    assert endereco in fonte and credito in fonte
    assert [a for a in arquivos_da_pagina(fonte) if urlsplit(a).netloc] == []


def test_mapa_entra_no_build():
    """Mapa como tela inicial (design: Leaflet 1.9.4 do npm, montado no portal)."""
    frente = RAIZ / "frontend"
    pacote = json.loads((frente / "package.json").read_text())
    build = pacote["scripts"]["build"]

    assert pacote["dependencies"].get("leaflet") == "1.9.4"
    assert "src/mapa.js" in build and "dist/js/mapa.js" in build
    assert "leaflet.css" in build + (frente / "copiar.mjs").read_text()
    assert (frente / "src" / "mapa.js").is_file()


@pytest.mark.parametrize("arquivo", ["frontend/src/mapa.js", "docs/desenvolvimento.md"])
def test_origem_do_codigo(arquivo):
    """Mapa como tela inicial (design: a origem fica escrita)."""
    texto = (RAIZ / arquivo).read_text()
    assert "github.com/IntegraMaker/dinotour" in texto
    assert "924e4b9" in texto


# Páginas internas.


@pytest.mark.parametrize("pagina", ["lista", "sitio"])
def test_paginas_publicas_com_o_titulo_das_internas(pagina):
    """Mapa como tela inicial (design: as páginas usam `interna.html`)."""
    sitio = criar_sitio("Serra Inventada")
    endereco = DINOTOUR if pagina == "lista" else pagina_do_sitio(sitio)

    fonte = ler(endereco)

    caminho = re.search(
        r'(?s)<nav\b[^>]*aria-label="Você está em"[^>]*>(.*?)</nav>', fonte
    )
    assert caminho, "a página não tem as migalhas"
    links = re.findall(r'<a\b[^>]*href="([^"]*)"', caminho[1])
    assert links == (["/"] if pagina == "lista" else ["/", DINOTOUR])
    titulos = re.findall(r"(?s)<h1\b[^>]*>(.*?)</h1>", fonte)
    assert [t.strip() for t in titulos] == [
        "Dinotour" if pagina == "lista" else "Serra Inventada"
    ]
