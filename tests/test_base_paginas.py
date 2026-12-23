"""Mudança add-base-django: requisitos "Página inicial" e "Verificação de saúde"."""

import re
import secrets
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest
from django.db import InterfaceError, OperationalError

RAIZ = Path(__file__).resolve().parent.parent

# A especificação não fixa o texto do nome. Vale o nome do site atual
# (src/i18n/ui.ts, 'site.nome') ou "Portal paleontológico" (CLAUDE.md).
NOMES_DO_PORTAL = ("bacia do rio do peixe", "portal paleontol")

# Em um <link>, só estes valores de rel trazem estilo, script ou fonte.
REL_DE_ARQUIVO = {
    "stylesheet",
    "preload",
    "modulepreload",
    "prefetch",
    "preconnect",
    "dns-prefetch",
}

URL_NO_CSS = re.compile(
    r"""(?:url\(\s*|@import\s+)['"]?\s*((?:https?:)?//[^'")\s;]+)""", re.IGNORECASE
)


class Pagina(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.idioma = None
        self.enderecos = []  # estilos, scripts e fontes pedidos pela página
        self.css = []
        self.texto = []
        self._dentro = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = {nome: valor or "" for nome, valor in attrs}
        if tag == "html":
            self.idioma = attrs.get("lang")
        if tag == "script" and attrs.get("src"):
            self.enderecos.append(attrs["src"])
        if tag == "link" and REL_DE_ARQUIVO & set(attrs.get("rel", "").lower().split()):
            self.enderecos.append(attrs.get("href", ""))
        if attrs.get("style"):
            self.css.append(attrs["style"])
        if tag in ("style", "script"):
            self._dentro = tag

    def handle_endtag(self, tag):
        if tag == self._dentro:
            self._dentro = None

    def handle_data(self, dados):
        if self._dentro == "style":
            self.css.append(dados)
        elif self._dentro is None:
            self.texto.append(dados)


def abrir_raiz(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    return Pagina(resposta.content.decode())


@pytest.mark.django_db
def test_pagina_inicial_visita_a_raiz(client):
    """Requisito "Página inicial", cenário "Visita à raiz"."""
    pagina = abrir_raiz(client)

    assert pagina.idioma == "pt-BR"
    texto = " ".join(" ".join(pagina.texto).split()).lower()
    assert any(nome in texto for nome in NOMES_DO_PORTAL), (
        "a página não mostra o nome do portal"
    )


@pytest.mark.django_db
def test_pagina_inicial_sem_arquivos_de_terceiros(client):
    """Requisito "Página inicial", cenário "Sem arquivos de terceiros"."""
    pagina = abrir_raiz(client)

    de_fora = [e for e in pagina.enderecos if urlsplit(e.strip()).netloc]
    de_fora += [url for css in pagina.css for url in URL_NO_CSS.findall(css)]
    # Os estilos próprios também não podem buscar fontes ou folhas em outro domínio.
    for pasta in ("frontend", "static", "templates"):
        for arquivo in (RAIZ / pasta).rglob("*.css"):
            if "node_modules" not in arquivo.parts and "dist" not in arquivo.parts:
                de_fora += URL_NO_CSS.findall(arquivo.read_text(encoding="utf-8"))

    assert de_fora == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    "endereco",
    ["/", "/turismo/", "/modelos-3d/", "/acoes/", "/artesanato/", "/entrar/"],
)
def test_htmx_nao_vem_em_pagina_que_nao_o_usa(client, endereco):
    """Requisito "HTMX só onde é usado", cenário "Página sem HTMX"."""
    html = client.get(endereco).content.decode()

    assert ("htmx" in html) is bool(re.search(r"\shx-[a-z]", html))


def test_htmx_carregado_so_pelo_molde_que_o_usa():
    """Requisito "HTMX só onde é usado": vale também para as telas do painel."""
    for molde in (RAIZ / "templates").rglob("*.html"):
        texto = molde.read_text(encoding="utf-8")
        if "htmx.min.js" in texto:
            assert re.search(r"\shx-[a-z]", texto), molde.name


@pytest.mark.django_db
def test_verificacao_de_saude_banco_no_ar(client):
    """Requisito "Verificação de saúde", cenário "Banco no ar"."""
    assert client.get("/saude/").status_code == 200


ABRIR_SAUDE = """
from django.test import Client
resposta = Client(raise_request_exception=False).get("/saude/")
print(resposta.status_code)
print(dict(resposta.headers))
print(resposta.content.decode())
"""


@pytest.mark.parametrize("falha", ["porta_sem_servidor", "host_inexistente"])
def test_verificacao_de_saude_banco_fora_do_ar(iniciar_portal, porta_fechada, falha):
    """Requisito "Verificação de saúde", cenário "Banco fora do ar"."""
    # Valores marcados, para reconhecer qualquer vazamento na resposta.
    banco = {
        "POSTGRES_DB": "base_sentinela_q7",
        "POSTGRES_USER": "usuario_sentinela_q7",
        "POSTGRES_PASSWORD": secrets.token_hex(16),
        "POSTGRES_HOST": "127.0.0.1"
        if falha == "porta_sem_servidor"
        else "host-sentinela-q7.invalid",
        "POSTGRES_PORT": porta_fechada,
    }

    processo = iniciar_portal(ABRIR_SAUDE, **banco)

    assert processo.returncode == 0, processo.stderr
    codigo, resto = processo.stdout.split("\n", 1)
    assert codigo == "503"
    resto = resto.lower()
    proibidos = [valor.lower() for valor in banco.values()] + [
        "psycopg",
        "operationalerror",
        "traceback",
        "connection refused",
        "connection failed",
        "failed to resolve",
    ]
    assert [p for p in proibidos if p in resto] == []


@pytest.mark.parametrize("erro", [OperationalError, InterfaceError])
def test_verificacao_de_saude_conexao_que_cai(client, erro):
    """Requisito "Verificação de saúde", cenário "Banco fora do ar": queda no pedido."""
    with patch("django.db.connection.cursor", side_effect=erro("segredo-do-banco")):
        resposta = client.get("/saude/")

    assert resposta.status_code == 503
    assert "segredo-do-banco" not in resposta.content.decode()
