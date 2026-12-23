"""Mudança add-dinotour, issue #10: `dinotour.mp4.conferir`.

Requisitos "Vídeo somente 360", "Vídeo em 8K" e "Opção de ocultar as
coordenadas" (a localização gravada no vídeo). O MP4 é montado no conftest,
com o layout dos documentos do google/spatial-media.
"""

import tracemalloc

import pytest
from conftest import (
    caixa,
    campo_de,
    faixa_de_audio,
    faixa_de_dados,
    montar_mp4,
    projecao_cubo,
    projecao_equi,
    projecao_malha,
    st3d,
    sv3d,
    uuid_v1,
    xml_v1,
)
from django.core.exceptions import ValidationError

GIB = 1024**3


def gravar(pasta, conteudo):
    caminho = pasta / "video.mp4"
    caminho.write_bytes(conteudo)
    return caminho


def conferir(caminho):
    from dinotour import mp4

    return mp4.conferir(caminho)


def aceito(pasta, conteudo):
    return conferir(gravar(pasta, conteudo))


def recusado(pasta, conteudo):
    """Levanta `ValidationError`, e com o motivo."""
    caminho = gravar(pasta, conteudo)
    with pytest.raises(ValidationError) as erro:
        conferir(caminho)
    assert all(m.strip() for m in erro.value.messages) and erro.value.messages
    return " ".join(erro.value.messages)


# Vídeo aceito.


def test_video_360_valido(tmp_path):
    """Vídeo somente 360, "Vídeo 360 válido" (V2): devolve os dados do vídeo."""
    lido = aceito(tmp_path, montar_mp4(duracao=120))
    assert (campo_de(lido, "largura"), campo_de(lido, "altura")) == (7680, 3840)
    assert campo_de(lido, "duracao") == pytest.approx(120)
    assert campo_de(lido, "codec")
    assert campo_de(lido, "tem_local") is False


@pytest.mark.parametrize(
    "extras",
    [
        {"na_descricao": (), "no_trak": (uuid_v1(),)},
        {"na_descricao": (), "no_trak": (uuid_v1(xml_v1(stereo="mono")),)},
        {"na_descricao": (st3d(0), sv3d())},
        # Os dois formatos no mesmo arquivo.
        {"no_trak": (uuid_v1(),)},
    ],
    ids=["v1", "v1-mono", "st3d-mono", "v1-e-v2"],
)
def test_metadata_aceita(tmp_path, extras):
    """Vídeo somente 360, "Vídeo 360 válido" (design: os formatos V1 e V2)."""
    assert campo_de(aceito(tmp_path, montar_mp4(**extras)), "largura") == 7680


@pytest.mark.parametrize("codec", ["avc1", "avc3", "hvc1", "hev1", "vp09", "av01"])
def test_codecs_aceitos(tmp_path, codec):
    """Vídeo somente 360 (design: H.264, H.265, VP9 e AV1)."""
    assert campo_de(aceito(tmp_path, montar_mp4(codec=codec)), "largura") == 7680


@pytest.mark.parametrize(
    "extras",
    [
        {"audio": False},
        {"moov_no_fim": True},
        {"largas": True},
        {"largas": True, "moov_no_fim": True},
        {"mvhd_versao": 1},
    ],
    ids=["sem-audio", "moov-no-fim", "64-bits", "64-bits-moov-no-fim", "mvhd-v1"],
)
def test_estruturas_aceitas(tmp_path, extras):
    """Vídeo somente 360 (design: MP4 com `moov` e `mdat`, caixas de 64 bits)."""
    lido = aceito(tmp_path, montar_mp4(**extras))
    assert (campo_de(lido, "largura"), campo_de(lido, "altura")) == (7680, 3840)
    assert campo_de(lido, "duracao") == pytest.approx(120)


def test_ultima_caixa_com_tamanho_zero(tmp_path):
    """Vídeo somente 360 (ISO BMFF: tamanho 0 é "até o fim do arquivo")."""
    conteudo = montar_mp4(mdat=b"d" * 40)
    inicio = len(conteudo) - 48
    assert conteudo[inicio + 4 : inicio + 8] == b"mdat"
    conteudo = conteudo[:inicio] + bytes(4) + conteudo[inicio + 4 :]
    assert campo_de(aceito(tmp_path, conteudo), "largura") == 7680


def test_largura_no_limite(tmp_path):
    """Vídeo em 8K (design: largura de até 8192 px)."""
    assert campo_de(aceito(tmp_path, montar_mp4(8192, 4096)), "largura") == 8192
    recusado(tmp_path, montar_mp4(8193, 4096))


# Recusas.


def test_video_sem_metadata(tmp_path):
    """Vídeo somente 360, "Vídeo sem metadata": recusa e explica."""
    assert "360" in recusado(tmp_path, montar_mp4(na_descricao=()))


@pytest.mark.parametrize(
    "na_descricao",
    [
        (sv3d(projecao_cubo()),),
        (sv3d(projecao_malha()),),
        (sv3d(b""),),
        (caixa("sv3d"),),
        (sv3d(projecao_equi((1, 0, 0, 0))),),
        (sv3d(projecao_equi((0, 1, 0, 0))),),
        (sv3d(projecao_equi((0, 0, 0x40000000, 0))),),
        (sv3d(projecao_equi((0, 0, 0, 1))),),
        (st3d(1), sv3d()),
        (st3d(2), sv3d()),
    ],
    ids=[
        "cubo",
        "malha",
        "proj-vazio",
        "sv3d-vazia",
        "corte-em-cima",
        "corte-embaixo",
        "corte-a-esquerda",
        "corte-a-direita",
        "3d-em-cima-embaixo",
        "3d-lado-a-lado",
    ],
)
def test_metadata_v2_recusada(tmp_path, na_descricao):
    """Vídeo somente 360 (design: só `equi` sem corte, e sem 3D)."""
    recusado(tmp_path, montar_mp4(na_descricao=na_descricao))


@pytest.mark.parametrize(
    "caixa_v1",
    [
        uuid_v1(xml_v1(spherical="false")),
        uuid_v1(xml_v1(projecao="cubemap")),
        uuid_v1(xml_v1(stereo="left-right")),
        uuid_v1(xml_v1(stereo="top-bottom")),
        uuid_v1(identificador=bytes(16)),
        uuid_v1("<rdf:SphericalVideo/>"),
    ],
    ids=["nao-360", "cubo", "3d-lado", "3d-cima", "outro-uuid", "xml-vazio"],
)
def test_metadata_v1_recusada(tmp_path, caixa_v1):
    """Vídeo somente 360 (design: V1 `Spherical`, `ProjectionType` e mono)."""
    recusado(tmp_path, montar_mp4(na_descricao=(), no_trak=(caixa_v1,)))


def test_v1_nao_abre_entidades(tmp_path):
    """Vídeo somente 360 (design: o XML é lido por texto, sem abrir entidades)."""
    xml = xml_v1(
        spherical="&sim;",
        antes='<!DOCTYPE rdf:SphericalVideo [<!ENTITY sim "true">]>',
    )
    recusado(tmp_path, montar_mp4(na_descricao=(), no_trak=(uuid_v1(xml),)))


@pytest.mark.parametrize("onde", ["moov", "faixa-de-audio"])
def test_metadata_fora_da_faixa_de_video(tmp_path, onde):
    """Vídeo somente 360 (design: a metadata é a da faixa de vídeo)."""
    if onde == "moov":
        conteudo = montar_mp4(na_descricao=(), no_moov=(uuid_v1(),))
    else:
        audio = faixa_de_audio(extras=(uuid_v1(),))
        conteudo = montar_mp4(na_descricao=(), audio=False, no_moov=(audio,))
    recusado(tmp_path, conteudo)


@pytest.mark.parametrize(
    "extras",
    [
        {"videos": 0},
        {"videos": 2},
        {"codec": "mp4v"},
        {"codec": "apcn"},
        {"sem": ("moov",)},
        {"sem": ("mdat",)},
    ],
    ids=["so-audio", "duas-faixas", "mpeg4", "prores", "sem-moov", "sem-mdat"],
)
def test_conteudo_recusado(tmp_path, extras):
    """Vídeo somente 360 (design: `moov`, `mdat`, uma faixa de vídeo e o codec)."""
    recusado(tmp_path, montar_mp4(**extras))


@pytest.mark.parametrize(
    "conteudo",
    [b"", b"abc", b"isto nao e um video " * 20, b"\x89PNG\r\n\x1a\n" + bytes(40)],
    ids=["vazio", "tres-bytes", "texto", "png"],
)
def test_arquivo_que_nao_e_mp4(tmp_path, conteudo):
    """Vídeo somente 360 (design: só MP4)."""
    recusado(tmp_path, conteudo)


@pytest.mark.parametrize("moov_no_fim", [False, True], ids=["mdat", "moov"])
def test_arquivo_cortado(tmp_path, moov_no_fim):
    """Vídeo somente 360 (design: arquivo cortado é recusado)."""
    conteudo = montar_mp4(moov_no_fim=moov_no_fim)
    recusado(tmp_path, conteudo[:-10])


@pytest.mark.parametrize("sobra", [b"\0", b"\0" * 7, b"lixo no fim"])
def test_bytes_soltos_no_fim(tmp_path, sobra):
    """Vídeo somente 360 (design: bytes soltos no fim são recusados)."""
    recusado(tmp_path, montar_mp4() + sobra)


def _trocar_tamanho(conteudo, tipo, novo):
    inicio = conteudo.index(tipo) - 4
    return conteudo[:inicio] + novo.to_bytes(4, "big") + conteudo[inicio + 4 :]


@pytest.mark.parametrize("tipo", [b"ftyp", b"moov", b"mvhd", b"sv3d", b"mdat"])
@pytest.mark.parametrize("tamanho", [4, 7, 0x7FFFFFFF])
def test_caixa_com_tamanho_impossivel(tmp_path, tipo, tamanho):
    """Vídeo somente 360 (design: caixa de tamanho impossível é recusada)."""
    recusado(tmp_path, _trocar_tamanho(montar_mp4(), tipo, tamanho))


@pytest.mark.parametrize("tamanho", [0, 15, 2**63, 2**64 - 1])
def test_tamanho_de_64_bits_impossivel(tmp_path, tamanho):
    """Vídeo somente 360 (design: caixa de tamanho impossível, em 64 bits)."""
    ruim = (1).to_bytes(4, "big") + b"free" + tamanho.to_bytes(8, "big")
    recusado(tmp_path, montar_mp4() + ruim)


# Limites da leitura.


def test_aninhamento_alem_do_limite(tmp_path):
    """Vídeo somente 360 (design: até 10 níveis). O arquivo válido já usa 10."""
    fundo = caixa(b"\xa9xyz", b"\0\x08\0\0+00+000/")
    for _ in range(40):
        fundo = caixa("udta", fundo)
    recusado(tmp_path, montar_mp4(no_moov=(fundo,)))


def test_caixas_demais(tmp_path):
    """Vídeo somente 360 (design: até 10.000 caixas)."""
    aceito(tmp_path, montar_mp4(no_moov=(caixa("free") * 9_900,)))
    recusado(tmp_path, montar_mp4(no_moov=(caixa("free") * 10_001,)))


def _com_moov_grande(pasta, enchimento):
    """`moov` com uma caixa `free` enorme, em arquivo esparso."""
    base = montar_mp4(sem=("mdat",))
    inicio = base.index(b"moov") - 4
    filhos = base[inicio + 8 :]
    total = 8 + len(filhos) + enchimento
    caminho = pasta / "grande.mp4"
    with caminho.open("wb") as arquivo:
        arquivo.write(base[:inicio] + total.to_bytes(4, "big") + b"moov" + filhos)
        arquivo.write(enchimento.to_bytes(4, "big") + b"free")
        arquivo.seek(enchimento - 8, 1)
        arquivo.write(caixa("mdat", bytes(16)))
    return caminho


def test_moov_de_ate_64_mb(tmp_path):
    """Vídeo somente 360 (design: `moov` de até 64 MB)."""
    assert conferir(_com_moov_grande(tmp_path, 60 * 1000 * 1000))
    with pytest.raises(ValidationError):
        conferir(_com_moov_grande(tmp_path, 68 * 1024 * 1024))


@pytest.mark.parametrize("moov_no_fim", [False, True], ids=["antes", "depois"])
def test_nao_le_o_mdat_para_a_memoria(tmp_path, moov_no_fim):
    """Vídeo em 8K (design: nada é lido inteiro para a memória além do `moov`)."""
    base = montar_mp4(sem=("mdat",))
    inicio = base.index(b"moov") - 4
    ftyp, moov = base[:inicio], base[inicio:]
    caminho = tmp_path / "enorme.mp4"
    with caminho.open("wb") as arquivo:
        arquivo.write(ftyp if moov_no_fim else ftyp + moov)
        arquivo.write((1).to_bytes(4, "big") + b"mdat" + (16 + GIB).to_bytes(8, "big"))
        arquivo.seek(GIB, 1)
        if moov_no_fim:
            arquivo.write(moov)
        else:
            arquivo.truncate()
    from dinotour import mp4

    tracemalloc.start()
    try:
        lido = mp4.conferir(caminho)
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert campo_de(lido, "largura") == 7680
    assert pico < 16 * 1024 * 1024


# Localização gravada no vídeo.

ISO6709 = b"+00.0000+000.0000/"


def _chaves_quicktime(nome, texto=ISO6709):
    """`meta` do QuickTime, com a tabela `keys` e o valor em `ilst`."""
    chave = (8 + len(nome)).to_bytes(4, "big") + b"mdta" + nome
    valor = caixa("data", (1).to_bytes(4, "big"), bytes(4), texto)
    return caixa(
        "meta",
        caixa("hdlr", bytes(8), b"mdta", bytes(13)),
        caixa("keys", bytes(4), (1).to_bytes(4, "big"), chave),
        caixa("ilst", caixa((1).to_bytes(4, "big"), valor)),
    )


XYZ = caixa(b"\xa9xyz", (len(ISO6709)).to_bytes(2, "big"), b"\x15\xc7", ISO6709)
LOCI = caixa("loci", bytes(4), b"\x15\xc7", b"\0", bytes(13), b"earth\0", b"\0")
XMP_GPS = b"<x:xmpmeta><exif:GPSLatitude>0,0.0N</exif:GPSLatitude></x:xmpmeta>"
UUID_XMP = bytes.fromhex("be7acfcb97a942e89c71999491e3afac")


@pytest.mark.parametrize(
    "extras",
    [
        {"no_moov": (caixa("udta", XYZ),)},
        {"no_trak": (caixa("udta", XYZ),)},
        {"no_moov": (caixa("udta", LOCI),)},
        {"no_moov": (_chaves_quicktime(b"com.apple.quicktime.location.ISO6709"),)},
        {"no_moov": (caixa("udta", caixa("XMP_", XMP_GPS)),)},
        {"antes": caixa("uuid", UUID_XMP, XMP_GPS)},
        {"no_moov": (faixa_de_dados("camm"),)},
        {"no_moov": (faixa_de_dados("gpmd", "meta"),)},
    ],
    ids=[
        "xyz",
        "xyz-na-faixa",
        "loci",
        "quicktime",
        "gps-no-moov",
        "gps-em-xmp-solto",
        "faixa-camm",
        "faixa-gpmd",
    ],
)
def test_localizacao_marcada(tmp_path, extras):
    """Coordenadas ocultas, "inclusive dentro de um vídeo" (design: `tem_local`)."""
    lido = aceito(tmp_path, montar_mp4(**extras))
    assert campo_de(lido, "tem_local") is True
    assert campo_de(lido, "largura") == 7680


def _comentario(texto):
    """`udta/meta/ilst` como o do iTunes e o do ffmpeg, com um comentário."""
    dado = caixa("data", (1).to_bytes(4, "big"), bytes(4), texto.encode())
    return caixa(
        "udta",
        caixa(
            "meta",
            bytes(4),
            caixa("hdlr", bytes(8), b"mdir", b"appl", bytes(9)),
            caixa("ilst", caixa(b"\xa9cmt", dado)),
        ),
    )


_XMP_DE_DRONE = '<rdf drone-dji:GpsLatitude="+0.0"/>'


@pytest.mark.parametrize(
    "extras",
    [
        {"no_moov": (faixa_de_dados("tx3g", "sbtl"),)},
        {"no_moov": (faixa_de_dados("tx3g", "text"),)},
        {"no_moov": (faixa_de_dados("djmd", "meta"),)},
        {"no_moov": (faixa_de_dados("rtmd", "meta"),)},
        {"no_moov": (faixa_de_dados("mebx", "meta"),)},
        {"antes": caixa("uuid", UUID_XMP, _XMP_DE_DRONE.encode())},
        {"antes": caixa("uuid", UUID_XMP, _XMP_DE_DRONE.encode("utf-16"))},
        {"no_moov": (_comentario("GPS -6.123456, -38.654321"),)},
        {"no_moov": (_comentario("-06.1234-038.6543/"),)},
        {"no_moov": (caixa("udta", caixa("RMKN", bytes(40))),)},
        {"antes": caixa("inst", bytes(40))},
        {"antes": caixa("uuid", bytes(range(16)), bytes(40))},
        {"no_trak": (caixa("uuid", bytes(range(16)), bytes(40)),)},
    ],
    ids=[
        "legenda",
        "texto",
        "djmd",
        "rtmd",
        "mebx",
        "xmp-de-drone",
        "xmp-utf-16",
        "comentario",
        "comentario-iso-6709",
        "caixa-desconhecida-no-udta",
        "caixa-desconhecida-no-topo",
        "uuid-desconhecido",
        "uuid-desconhecido-na-faixa",
    ],
)
def test_na_duvida_o_video_pode_trazer_a_localizacao(tmp_path, extras):
    """Coordenadas ocultas (design: `tem_local`, verdadeiro na dúvida)."""
    lido = aceito(tmp_path, montar_mp4(**extras))
    assert campo_de(lido, "tem_local") is True


@pytest.mark.parametrize(
    "extras",
    [
        {"no_moov": (_comentario("Lavf 61.7.100, 7680x3840, 29.97"),)},
        {"antes": caixa("free", bytes(40)) + caixa("wide")},
        {"no_moov": (faixa_de_dados("tmcd"),)},
        {"na_descricao": (), "no_trak": (uuid_v1(xml_v1()),)},
    ],
    ids=["comentario-comum", "espaco-livre", "tempo", "metadata-v1"],
)
def test_o_que_e_comum_nao_marca_localizacao(tmp_path, extras):
    """Coordenadas ocultas (design: o que não levanta dúvida)."""
    lido = aceito(tmp_path, montar_mp4(**extras))
    assert campo_de(lido, "tem_local") is False


def test_fora_do_mdat_no_maximo_64_mb(tmp_path):
    """Vídeo aceito (design: limites da leitura)."""
    caminho = gravar(tmp_path, montar_mp4())
    tamanho = 65 * 1024**2
    with open(caminho, "ab") as arquivo:
        arquivo.write(tamanho.to_bytes(4, "big") + b"free")
        arquivo.truncate(arquivo.tell() + tamanho - 8)
    with pytest.raises(ValidationError):
        conferir(caminho)


def test_video_sem_localizacao(tmp_path):
    """Coordenadas ocultas (design: outros metadados não marcam `tem_local`)."""
    meta = _chaves_quicktime(b"com.apple.quicktime.make", b"Marca X")
    lido = aceito(tmp_path, montar_mp4(no_moov=(meta,)))
    assert campo_de(lido, "tem_local") is False
