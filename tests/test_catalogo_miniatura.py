"""Mudança add-catalogo-artesaos, issue #6: a miniatura das imagens.

Requisitos "Imagem enviada com segurança" e "Página pública da categoria"
(design: `Arquivo.miniatura`).
"""

import io
import os
import time
from pathlib import Path

import pytest
from conftest import (
    arquivo_enviado,
    arquivos_no_banco,
    arquivos_no_disco,
    artesao_com_portfolio,
    artesao_no_site,
    bytes_de_imagem,
    categoria_com_cor,
    com_imagens,
    decidir,
    enviar_portfolio,
    imagem_no_ar,
    miniaturas_no_banco,
    perfil_de,
)
from django.core.management import call_command
from django.test import Client
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]


def arquivo_unico():
    from catalogo.models import Arquivo

    return Arquivo.objects.get()


def enviar_uma(client, conteudo):
    _, croche = artesao_com_portfolio(client)
    resposta = enviar_portfolio(client, croche, nova_1=arquivo_enviado(conteudo))
    assert resposta.status_code == 302
    return croche


@pytest.mark.parametrize(
    "antes, depois", [((2000, 1000), (640, 320)), ((1000, 3000), (213, 640))]
)
def test_tamanho_da_miniatura(client, antes, depois):
    """Imagem enviada com segurança (design: miniatura de até 640 px)."""
    enviar_uma(client, bytes_de_imagem(tamanho=antes))

    with Image.open(arquivo_unico().miniatura.path) as imagem:
        assert imagem.format == "JPEG"
        assert abs(imagem.width - depois[0]) <= 1
        assert abs(imagem.height - depois[1]) <= 1


def test_miniatura_sem_metadados(client):
    """Imagem enviada com segurança, "Foto com localização": vale na miniatura."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    exif[0x8825] = {1: "S", 2: (6.0, 45.0, 0.0), 3: "W", 4: (38.0, 13.0, 0.0)}
    enviar_uma(
        client,
        bytes_de_imagem(tamanho=(900, 600), exif=exif, comment=b"comentario-secreto"),
    )

    gravado = Path(arquivo_unico().miniatura.path).read_bytes()

    assert dict(Image.open(io.BytesIO(gravado)).getexif()) == {}
    for trecho in (b"Exif", b"secret"):
        assert trecho not in gravado, trecho


def test_miniatura_apagada_junto(client, midia):
    """Imagem enviada com segurança (design: apagada junto com a imagem)."""
    _, croche = artesao_com_portfolio(client)
    (uma,) = com_imagens(client, croche)
    arquivos = arquivos_no_disco(midia)
    assert len(miniaturas_no_banco()) == 1
    assert arquivos == set(arquivos_no_banco().values()) | miniaturas_no_banco()

    enviar_portfolio(client, croche, **{f"imagem-{uma}-remover": "on"})
    decidir(croche)

    assert arquivos_no_disco(midia) == set()


def test_limpeza_nao_apaga_miniatura_em_uso(client, midia):
    """Imagem enviada com segurança (design: o comando só apaga o que sobrou)."""
    _, croche = artesao_com_portfolio(client)
    com_imagens(client, croche)
    arquivos = arquivos_no_disco(midia)
    assert len(arquivos) == 2
    ontem = time.time() - 25 * 3600
    for caminho in arquivos:
        os.utime(caminho, (ontem, ontem))

    call_command("apagar_arquivos_sobrando")

    assert arquivos_no_disco(midia) == arquivos


def test_miniatura_publica(client):
    """Página pública da categoria (design: endereço da miniatura)."""
    _, croche = artesao_com_portfolio(client)
    perfil_de(croche.vinculo, nome_publico="Ana de Exemplo")
    enviar_portfolio(
        client,
        croche,
        nova_1=arquivo_enviado(bytes_de_imagem(tamanho=(900, 600))),
    )
    decidir(croche)

    resposta = Client().get(f"/artesanato/imagens/{arquivo_unico().pk}/miniatura.jpg")

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "image/jpeg"
    assert (
        b"".join(resposta.streaming_content)
        == Path(arquivo_unico().miniatura.path).read_bytes()
    )


def test_imagem_antiga_sem_miniatura(midia):
    """Página pública da categoria (design: sem miniatura, vale a imagem inteira)."""
    portfolio = artesao_no_site(categoria_com_cor())
    arquivo = imagem_no_ar(midia, portfolio)
    assert not arquivo.miniatura

    resposta = Client().get(f"/artesanato/imagens/{arquivo.pk}/miniatura.jpg")

    assert resposta.status_code == 200
    assert (
        b"".join(resposta.streaming_content) == Path(arquivo.arquivo.path).read_bytes()
    )


def test_miniatura_da_foto(client, midia):
    """Imagem enviada com segurança (design: miniatura também da foto)."""
    _, croche = artesao_com_portfolio(client)
    resposta = enviar_portfolio(
        client, croche, foto=arquivo_enviado(bytes_de_imagem(tamanho=(2000, 1000)))
    )
    assert resposta.status_code == 302

    with Image.open(arquivo_unico().miniatura.path) as imagem:
        assert imagem.size == (640, 320)
    assert arquivos_no_disco(midia) == (
        set(arquivos_no_banco().values()) | miniaturas_no_banco()
    )
