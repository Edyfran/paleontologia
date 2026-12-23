"""Mudança add-dinotour, issue #10: fotos normais e 360.

Requisitos "Várias mídias por sítio", "Foto normal ou 360" e "Opção de ocultar as
coordenadas" (nada de localização dentro da foto).
"""

import io

import pytest
from conftest import (
    arquivo_enviado,
    arquivos_no_disco,
    bytes_de_imagem,
    consertar_o_log,
    criar_sitio,
    criar_video,
    enviar_foto_360,
    foto_360,
    itens_do_log,
    no_dinotour,
    personagem,
    quebrar_o_log,
    tem_erro,
    texto_visivel,
    url_da_foto,
    xmp_360,
)
from django.core.exceptions import ValidationError
from django.test import Client
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

MB = 1024 * 1024


@pytest.fixture
def adm(client):
    client.force_login(personagem("adm_dinotour"))
    return client


@pytest.fixture
def sitio():
    return criar_sitio()


def midias():
    from dinotour.models import Midia

    return Midia.objects.order_by("criado_em")


def guardada(pasta):
    """(mídia, bytes, imagem) da única foto gravada."""
    foto = midias().get()
    caminho = pasta / foto.arquivo.name
    assert arquivos_no_disco(pasta) == {caminho}
    assert foto.arquivo.name.startswith("dinotour/")
    dados = caminho.read_bytes()
    imagem = Image.open(io.BytesIO(dados))
    imagem.load()
    assert imagem.format == "JPEG"
    assert (foto.largura, foto.altura) == imagem.size
    return foto, dados, imagem


def nada_gravado(pasta):
    assert not midias().exists()
    assert arquivos_no_disco(pasta) == set()
    assert not itens_do_log()


def conferir_recusa(client, sitio, pasta, conteudo, tipo="foto360"):
    resposta = enviar_foto_360(client, sitio, conteudo, tipo=tipo)
    if resposta.status_code == 302:
        resposta = client.get(resposta["Location"])
    assert resposta.status_code in (200, 400), resposta.status_code
    assert tem_erro(resposta)
    nada_gravado(pasta)
    return texto_visivel(resposta)


def gps():
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    exif[0x8825] = {1: "S", 2: (6.0, 45.0, 0.0), 3: "W", 4: (38.0, 13.0, 0.0)}
    return exif


def sem_metadados(dados, imagem):
    assert dict(imagem.getexif()) == {}
    for trecho in (b"Exif", b"secret", b"xmpmeta", b"GPano", b"GPS"):
        assert trecho not in dados, trecho


# Foto normal.


def test_foto_normal(adm, sitio, midia):
    """Foto normal ou 360, "Foto normal": aceita, sem metadados, até 2000 px."""
    original = bytes_de_imagem(
        tamanho=(3000, 1200), exif=gps(), xmp=b"<x:xmpmeta>secreto</x:xmpmeta>"
    )

    resposta = enviar_foto_360(adm, sitio, original, tipo="foto", titulo="Pegada")

    assert resposta.status_code == 302
    foto, dados, imagem = guardada(midia)
    assert (foto.sitio_id, foto.tipo, foto.titulo) == (sitio.pk, "foto", "Pegada")
    assert imagem.size == (2000, 800)
    sem_metadados(dados, imagem)
    pagina = Client().get(f"/dinotour/{sitio.slug}/").content.decode()
    assert url_da_foto(foto) in pagina and "Abrir em 360" not in pagina


def test_foto_normal_com_metadata_360(adm, sitio, midia):
    """Foto normal ou 360 (design: é aceita e mostrada como comum)."""
    assert enviar_foto_360(adm, sitio, foto_360(), tipo="foto").status_code == 302
    foto, dados, imagem = guardada(midia)
    assert foto.tipo == "foto"
    sem_metadados(dados, imagem)


def test_foto_normal_passa_de_10_mb(adm, sitio, midia):
    """Foto normal ou 360 (design: a normal segue o limite das outras telas)."""
    grande = bytes_de_imagem() + bytes(10 * MB)
    conferir_recusa(adm, sitio, midia, grande, tipo="foto")


# Foto 360.


@pytest.mark.parametrize(
    "xmp",
    [
        xmp_360(),
        xmp_360(como_elemento=True),
        xmp_360(
            FullPanoWidthPixels=200,
            FullPanoHeightPixels=100,
            CroppedAreaImageWidthPixels=200,
            CroppedAreaImageHeightPixels=100,
            CroppedAreaLeftPixels=0,
            CroppedAreaTopPixels=0,
        ),
    ],
    ids=["atributo", "elemento", "medidas-da-esfera-inteira"],
)
def test_foto_360(adm, sitio, midia, xmp):
    """Foto normal ou 360: a 360 com metadata é aceita e sai sem metadados."""
    conteudo = foto_360(xmp=xmp, exif=gps())

    assert enviar_foto_360(adm, sitio, conteudo, titulo="Mirante").status_code == 302

    foto, dados, imagem = guardada(midia)
    assert (foto.tipo, foto.titulo) == ("foto360", "Mirante")
    assert imagem.size == (200, 100)
    sem_metadados(dados, imagem)


@pytest.mark.parametrize("como_elemento", [False, True])
def test_360_sem_metadata(adm, sitio, midia, como_elemento):
    """Foto normal ou 360, "360 sem metadata": recusa e explica."""
    xmp = None if not como_elemento else xmp_360("cylindrical", como_elemento=True)
    conteudo = bytes_de_imagem(tamanho=(200, 100), **({"xmp": xmp} if xmp else {}))
    assert "360" in conferir_recusa(adm, sitio, midia, conteudo)


@pytest.mark.parametrize(
    "conteudo",
    [
        foto_360(xmp=xmp_360("cylindrical")),
        foto_360(tamanho=(100, 100)),
        foto_360(tamanho=(400, 100)),
        foto_360(tamanho=(2030, 1000)),
        foto_360(tamanho=(1970, 1000)),
        foto_360(xmp=xmp_360(FullPanoWidthPixels=400, CroppedAreaImageWidthPixels=200)),
        foto_360(
            xmp=xmp_360(
                como_elemento=True,
                FullPanoHeightPixels=200,
                CroppedAreaImageHeightPixels=100,
            )
        ),
        foto_360(formato="PNG"),
        b"isto nao e uma imagem",
    ],
    ids=[
        "cilindrica",
        "quadrada",
        "larga-demais",
        "1,5%-larga",
        "1,5%-estreita",
        "cortada-na-largura",
        "cortada-na-altura",
        "png",
        "nao-e-imagem",
    ],
)
def test_360_recusada(adm, sitio, midia, conteudo):
    """Foto normal ou 360 (design: equirretangular, 2 para 1, esfera e JPEG)."""
    conferir_recusa(adm, sitio, midia, conteudo)


@pytest.mark.parametrize("largura", [2015, 1985])
def test_360_com_folga_de_1_por_cento(adm, sitio, midia, largura):
    """Foto normal ou 360 (design: proporção de 2 para 1 com 1% de folga)."""
    conteudo = foto_360(tamanho=(largura, 1000))
    assert enviar_foto_360(adm, sitio, conteudo).status_code == 302


def test_360_guardada_com_ate_6000_px(adm, sitio, midia):
    """Foto normal ou 360 (design: JPEG de até 6000 px de largura)."""
    conteudo = foto_360(tamanho=(6400, 3200))
    assert enviar_foto_360(adm, sitio, conteudo).status_code == 302
    assert guardada(midia)[2].size == (6000, 3000)


def test_360_aceita_mais_de_10_mb(adm, sitio, midia):
    """Foto normal ou 360 (design: a 360 aceita até 40 MB)."""
    assert enviar_foto_360(adm, sitio, foto_360() + bytes(11 * MB)).status_code == 302
    assert midias().get().tipo == "foto360"


def test_360_passa_de_40_mb():
    """Foto normal ou 360 (design: `processar_360` recusa acima de 40 MB)."""
    from catalogo import imagens

    arquivo = arquivo_enviado(foto_360())
    arquivo.size = 40 * MB + 1
    with pytest.raises(ValidationError):
        imagens.processar_360(arquivo)


def test_360_passa_de_80_megapixels(adm, sitio, midia):
    """Foto normal ou 360 (design: até 80 megapixels, visto no cabeçalho)."""
    dados = bytearray(foto_360())
    inicio = dados.index(b"\xff\xc0") + 5  # altura e largura no SOF0
    assert bytes(dados[inicio : inicio + 4]) == b"\x00\x64\x00\xc8"
    dados[inicio : inicio + 4] = (6350).to_bytes(2, "big") + (12700).to_bytes(2, "big")
    conferir_recusa(adm, sitio, midia, bytes(dados))


# O envio.


@pytest.mark.parametrize(
    "tipo, titulo",
    [
        ("foto", ""),
        ("foto", None),
        ("foto", "a" * 121),
        ("", "Foto"),
        ("video360", "Foto"),
        ("outro", "Foto"),
    ],
)
def test_campos_recusados(adm, sitio, midia, tipo, titulo):
    """Várias mídias (design: título obrigatório, até 120, e o tipo escolhido)."""
    resposta = enviar_foto_360(adm, sitio, bytes_de_imagem(), tipo=tipo, titulo=titulo)
    assert resposta.status_code in (200, 302, 400)
    nada_gravado(midia)


def test_sem_arquivo(adm, sitio, midia):
    """Várias mídias: o envio sem arquivo não grava nada."""
    resposta = no_dinotour(adm, f"{sitio.pk}/fotos/", {"tipo": "foto", "titulo": "x"})
    assert resposta.status_code in (200, 302, 400)
    nada_gravado(midia)


@pytest.mark.parametrize(
    "tipo, detalhe",
    [("foto", "foto enviada: Mirante"), ("foto360", "foto 360 enviada: Mirante")],
)
def test_log_da_foto(adm, sitio, tipo, detalhe):
    """Várias mídias (design: log como `alterou` do sítio)."""
    enviar_foto_360(adm, sitio, tipo=tipo)
    assert itens_do_log() == [("alterou", f"Sítio {sitio.nome}", detalhe, "dinotour")]


def test_sem_log_nao_fica_arquivo(sitio, midia):
    """Várias mídias: a foto e o registro são gravados juntos."""
    client = Client(raise_request_exception=False)
    client.force_login(personagem("adm_dinotour"))
    quebrar_o_log()
    try:
        resposta = enviar_foto_360(client, sitio)
    finally:
        consertar_o_log()
    assert resposta.status_code == 500
    assert not midias().exists()
    assert arquivos_no_disco(midia) == set()


def test_ate_40_midias_por_sitio(adm, sitio, midia):
    """Várias mídias (design: até 40 por sítio, somando fotos e vídeos)."""
    for n in range(39):
        criar_video(sitio, f"Vídeo {n}")
    assert enviar_foto_360(adm, sitio).status_code == 302
    assert midias().count() == 40
    arquivos = arquivos_no_disco(midia)

    enviar_foto_360(adm, sitio)
    no_dinotour(adm, f"{sitio.pk}/videos/", {"titulo": "Demais"})

    assert midias().count() == 40
    assert arquivos_no_disco(midia) == arquivos
    # O limite é de cada sítio.
    assert enviar_foto_360(adm, criar_sitio("Outro")).status_code == 302
