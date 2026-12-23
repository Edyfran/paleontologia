"""Mudança add-modelos-3d, issue #9: achados da revisão de segurança.

Requisitos "Download" e "Arquivo conferido": quem entrega os arquivos no servidor
é o Nginx, e visitante sem login não faz o portal gravar arquivo.
"""

import re

import pytest
import yaml
from conftest import (
    RAIZ,
    arquivos_do_modelo,
    cadastrar_modelo,
    personagem,
    stl_binario,
    toro,
)
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]


@pytest.fixture
def cadastro(client):
    client.force_login(personagem("com_modelos_3d"))
    return client


@pytest.mark.parametrize(("qual", "indice"), [("original", 0), ("leve", 1)])
@pytest.mark.parametrize("metodo", ["get", "head"])
def test_nginx_entrega_o_arquivo(client, cadastro, settings, qual, indice, metodo):
    """Download, "Baixar" (design: X-Accel-Redirect)."""
    modelo = cadastrar_modelo(cadastro)
    settings.NGINX_ENTREGA = True

    resposta = getattr(client, metodo)(f"/modelos-3d/{modelo.slug}/{qual}.stl")

    assert resposta.status_code == 200
    nome = arquivos_do_modelo(modelo)[indice].name
    assert resposta["X-Accel-Redirect"] == f"/_enviados/modelos/{nome}"
    assert resposta["Content-Type"] == "model/stl"
    assert not resposta.streaming
    assert resposta.content == b""
    anexo = resposta.get("Content-Disposition", "")
    assert anexo.startswith("attachment") == (qual == "original")
    assert f"{modelo.slug}.stl" in anexo


def test_sem_nginx_o_django_entrega(client, cadastro):
    """Download, "Baixar" (design: na máquina de quem desenvolve)."""
    modelo = cadastrar_modelo(cadastro)
    resposta = client.get(f"/modelos-3d/{modelo.slug}/original.stl")
    assert "X-Accel-Redirect" not in resposta
    assert (
        b"".join(resposta.streaming_content)
        == arquivos_do_modelo(modelo)[0].read_bytes()
    )


def test_compose_e_nginx_da_entrega():
    """Download (design: endereço interno, só leitura e limite por endereço)."""
    servicos = yaml.safe_load((RAIZ / "compose.yaml").read_text())["services"]
    assert str(servicos["web"]["environment"]["PORTAL_NGINX_ENTREGA"]) == "1"
    assert "enviados:/vol/enviados:ro" in servicos["nginx"]["volumes"]
    nginx = re.sub(r"#.*", "", (RAIZ / "docker" / "nginx.conf").read_text())
    # Só os modelos, as fotos prontas das ações, as mídias do Dinotour, as imagens,
    # PDFs e créditos do catálogo e as fotos dos guias (que o Django confere antes):
    # foto por confirmar e envio pela metade não passam por aqui.
    (bloco,) = re.findall(r"location /_enviados/modelos/ \{([^{}]*)\}", nginx)
    pastas = re.findall(r"/vol/enviados[^;\s]*", nginx)
    assert len(pastas) == len(set(pastas))
    assert set(pastas) <= {
        "/vol/enviados/modelos/",
        "/vol/enviados/acoes/",
        "/vol/enviados/dinotour/",
        "/vol/enviados/portfolios/",
        "/vol/enviados/catalogo/",
        "/vol/enviados/catalogo-creditos/",
        "/vol/enviados/guias/",
    }
    assert "internal;" in bloco
    assert "alias /vol/enviados/modelos/;" in bloco
    assert re.search(r"limit_conn \w+ 40;", bloco)
    assert "nosniff" in bloco


@pytest.mark.parametrize("endereco", ["/painel/modelos/novo/", "/painel/portfolio/1/"])
def test_visitante_sem_login_nao_envia_arquivo(monkeypatch, endereco):
    """Arquivo conferido (design: vai para o login antes de ler o corpo)."""
    from django.http import HttpRequest

    lidos = []
    original = HttpRequest._load_post_and_files
    monkeypatch.setattr(
        HttpRequest,
        "_load_post_and_files",
        lambda pedido: lidos.append(1) or original(pedido),
    )
    cliente = Client(enforce_csrf_checks=True)
    ficha = "a" * 32
    cliente.cookies["csrftoken"] = ficha

    resposta = cliente.post(
        endereco,
        {
            "csrfmiddlewaretoken": ficha,
            "arquivo": SimpleUploadedFile("m.stl", stl_binario(toro(5, 5))),
        },
    )

    assert resposta.status_code == 302
    assert resposta["Location"].startswith("/entrar/")
    assert lidos == []
