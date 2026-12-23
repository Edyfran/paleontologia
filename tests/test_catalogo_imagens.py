"""Mudança add-catalogo-artesaos, issue #5: imagens enviadas e arquivos.

Requisito "Imagem enviada com segurança" e as regras do design sobre o
processamento, o endereço das imagens e os arquivos sem uso.
"""

import io
import struct
import uuid
import zlib

import pytest
from conftest import (
    VARIAS_CONEXOES,
    arquivo_enviado,
    arquivos_no_banco,
    arquivos_no_disco,
    artesao_com_portfolio,
    bytes_de_imagem,
    caminho_do_redirecionamento,
    categoria,
    com_imagens,
    conferir_arquivos,
    consertar_o_log,
    decidir,
    efetivando,
    em_paralelo,
    enviar_portfolio,
    envio_pendente,
    personagem,
    quebrar_o_log,
    tem_erro,
    vinculo_de,
)
from django.apps import apps
from django.test import Client
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

MB = 1024 * 1024


def endereco(uma):
    return f"/painel/imagens/{uma}/"


def corpo(resposta):
    if resposta.streaming:
        return b"".join(resposta.streaming_content)
    return resposta.content


def guardada(client, conteudo, nome="foto.jpg"):
    """Envia um arquivo e devolve (bytes gravados, imagem aberta)."""
    _, croche = artesao_com_portfolio(client)
    resposta = enviar_portfolio(client, croche, nova_1=arquivo_enviado(conteudo, nome))
    assert resposta.status_code == 302, resposta.status_code
    (caminho,) = arquivos_no_banco().values()
    gravado = caminho.read_bytes()
    imagem = Image.open(io.BytesIO(gravado))
    imagem.load()
    return gravado, imagem


def perto(cor, esperada):
    return all(abs(a - b) <= 40 for a, b in zip(cor, esperada, strict=True))


# Processamento.


def test_foto_com_localizacao(client):
    """Imagem enviada com segurança, "Foto com localização": sai sem metadados."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    exif[0x8825] = {1: "S", 2: (6.0, 45.0, 0.0), 3: "W", 4: (38.0, 13.0, 0.0)}
    original = bytes_de_imagem(
        exif=exif,
        comment=b"comentario-secreto",
        xmp=b"<x:xmpmeta>xmp-secreto</x:xmpmeta>",
    )
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(0x8825)

    gravado, imagem = guardada(client, original)

    assert imagem.format == "JPEG"
    assert dict(imagem.getexif()) == {}
    for trecho in (b"Exif", b"secret", b"xmpmeta"):
        assert trecho not in gravado, trecho


def test_rotacao_aplicada(client):
    """Imagem enviada com segurança (design: corrige a rotação)."""
    foto = Image.new("RGB", (80, 40), (0, 0, 255))
    foto.paste((255, 0, 0), (0, 0, 40, 40))
    exif = Image.Exif()
    exif[0x0112] = 6  # girar 90 graus no sentido do relógio

    _, imagem = guardada(client, bytes_de_imagem(imagem=foto, exif=exif))

    assert imagem.size == (40, 80)
    assert perto(imagem.getpixel((20, 10)), (255, 0, 0))
    assert perto(imagem.getpixel((20, 70)), (0, 0, 255))


@pytest.mark.parametrize(
    "antes, depois",
    [
        ((3000, 1500), (2000, 1000)),
        ((1500, 3000), (1000, 2000)),
        ((2000, 100), (2000, 100)),
        ((30, 20), (30, 20)),
    ],
)
def test_tamanho_guardado(client, antes, depois):
    """Imagem enviada com segurança (design: no máximo 2000 px, sem ampliar)."""
    _, imagem = guardada(client, bytes_de_imagem(tamanho=antes))

    assert imagem.size == depois


@pytest.mark.parametrize(
    "formato, modo, cor",
    [
        ("PNG", "RGBA", (255, 0, 0, 0)),
        ("PNG", "LA", (0, 0)),
        ("PNG", "P", 0),
        ("WEBP", "RGBA", (255, 0, 0, 0)),
    ],
)
def test_transparencia_vira_fundo_branco(client, formato, modo, cor):
    """Imagem enviada com segurança (design: transparência vira branco)."""
    opcoes = {"transparency": 0} if modo == "P" else {}
    original = bytes_de_imagem(formato, modo=modo, cor=cor, **opcoes)

    _, imagem = guardada(client, original)

    assert (imagem.format, imagem.mode) == ("JPEG", "RGB")
    assert perto(imagem.getpixel((3, 3)), (255, 255, 255))


@pytest.mark.parametrize(
    "formato, modo, cor",
    [("PNG", "RGB", "red"), ("WEBP", "RGB", "red"), ("JPEG", "CMYK", (0, 255, 255, 0))],
)
def test_formatos_aceitos_pelo_conteudo(client, formato, modo, cor):
    """Imagem enviada com segurança (design: o conteúdo decide, não o nome)."""
    original = bytes_de_imagem(formato, modo=modo, cor=cor)

    _, imagem = guardada(client, original, "arquivo.txt")

    assert (imagem.format, imagem.mode) == ("JPEG", "RGB")


def test_nome_original_nao_fica(client):
    """Imagem enviada com segurança (design: o nome no disco é sorteado)."""
    from catalogo.models import Arquivo

    guardada(client, bytes_de_imagem(), "fulana-na-varanda.jpg")

    arquivo = Arquivo.objects.get()
    assert "fulana" not in str(list(Arquivo.objects.values()))
    assert "fulana" not in arquivo.arquivo.path
    assert "fulana" not in str(envio_pendente(arquivo.portfolio).dados)


def test_arquivo_quase_no_limite(client):
    """Imagem enviada com segurança (design: até 10 MB)."""
    original = bytes_de_imagem()

    _, imagem = guardada(client, original + bytes(9_900_000 - len(original)))

    assert imagem.size == (12, 8)


def png(largura, altura, com_dados=True):
    """PNG de 1 bit montado à mão, sem criar a imagem na memória."""

    def bloco(tipo, dados):
        soma = struct.pack(">I", zlib.crc32(tipo + dados))
        return struct.pack(">I", len(dados)) + tipo + dados + soma

    linhas = bytes(((largura + 7) // 8 + 1) * altura) if com_dados else b""
    return (
        b"\x89PNG\r\n\x1a\n"
        + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 1, 0, 0, 0, 0))
        + bloco(b"IDAT", zlib.compress(linhas, 9))
        + bloco(b"IEND", b"")
    )


def animada(formato):
    quadros = [Image.new("RGB", (8, 8), cor) for cor in ("red", "blue")]
    return bytes_de_imagem(
        formato, imagem=quadros[0], save_all=True, append_images=quadros[1:]
    )


RECUSADOS = {
    "svg": lambda: b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>',
    "html": lambda: b"<!doctype html><script>alert(1)</script>",
    "texto": lambda: b"nao sou imagem",
    "gif": lambda: bytes_de_imagem("GIF"),
    "bmp": lambda: bytes_de_imagem("BMP"),
    "tiff": lambda: bytes_de_imagem("TIFF"),
    "gif animado": lambda: animada("GIF"),
    "png animado": lambda: animada("PNG"),
    "webp animado": lambda: animada("WEBP"),
    "jpeg cortado": lambda: bytes_de_imagem(tamanho=(300, 300))[:400],
    "png só com cabeçalho": lambda: png(20, 20)[:33],
    "mais de 10 MB": lambda: bytes_de_imagem() + bytes(10 * MB),
    "70 megapixels": lambda: png(10_000, 7_000),
    "bomba declarada": lambda: png(30_000, 30_000, com_dados=False),
}


@pytest.mark.parametrize("caso", RECUSADOS)
def test_arquivo_que_nao_e_imagem(midia, caso):
    """Imagem enviada com segurança, "Arquivo que não é imagem": recusa e explica."""
    from aprovacao.models import Envio

    client = Client(raise_request_exception=False)
    _, croche = artesao_com_portfolio(client)

    # A primeira imagem é boa: nada dela pode sobrar no disco.
    resposta = enviar_portfolio(
        client,
        croche,
        nova_1=arquivo_enviado(),
        nova_2=arquivo_enviado(RECUSADOS[caso](), "foto.jpg"),
    )

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not Envio.objects.exists()
    conferir_arquivos(midia, [])
    assert arquivos_no_disco(midia) == set()


# O endereço da imagem.


@pytest.fixture
def duas_imagens(client):
    """Uma imagem aprovada e outra que ainda espera aprovação."""
    usuario, croche = artesao_com_portfolio(client)
    (aprovada,) = com_imagens(client, croche)
    enviar_portfolio(client, croche, nova_1=arquivo_enviado())
    pendente = envio_pendente(croche).dados["imagens"][1]["id"]
    return usuario, {"aprovada": aprovada, "pendente": pendente}


@pytest.mark.parametrize("qual", ["aprovada", "pendente"])
@pytest.mark.parametrize("quem", ["dono", "portal", "adm_artesaos"])
def test_quem_ve_a_imagem(client, duas_imagens, qual, quem):
    """Imagem enviada com segurança, "Imagem pendente": dono e quem aprova."""
    usuario, ids = duas_imagens
    client.force_login(usuario if quem == "dono" else personagem(quem))

    resposta = client.get(endereco(ids[qual]))

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "image/jpeg"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    cache = resposta.get("Cache-Control", "")
    assert "private" in cache or "no-store" in cache
    assert "public" not in cache
    assert corpo(resposta) == arquivos_no_banco()[ids[qual]].read_bytes()


@pytest.mark.parametrize("qual", ["aprovada", "pendente"])
@pytest.mark.parametrize(
    "quem",
    [
        "outro_artesao",
        "guia",
        "sem_papel",
        "com_modelos_3d",
        "adm_turismo",
        "adm_biblioteca-3d",
    ],
)
def test_imagem_pendente(client, duas_imagens, qual, quem):
    """Imagem enviada com segurança, "Imagem pendente": o portal nega o acesso."""
    client.force_login(personagem(quem))

    assert client.get(endereco(duas_imagens[1][qual])).status_code == 403


@pytest.mark.parametrize("qual", ["aprovada", "pendente"])
def test_imagem_para_visitante(duas_imagens, qual):
    """Imagem enviada com segurança, "Imagem pendente": visitante sem login."""
    resposta = Client().get(endereco(duas_imagens[1][qual]))

    if resposta.status_code != 403:
        assert caminho_do_redirecionamento(resposta) == "/entrar/"


def test_imagem_inexistente_so_get_e_sem_media(client, duas_imagens, midia):
    """Imagem enviada com segurança (design: 404, só GET, nada em /media/)."""
    usuario, ids = duas_imagens
    client.force_login(usuario)

    assert client.get(endereco(uuid.uuid4())).status_code == 404
    assert client.post(endereco(ids["aprovada"])).status_code == 405
    assert client.delete(endereco(ids["aprovada"])).status_code == 405
    caminho = arquivos_no_banco()[ids["pendente"]].relative_to(midia)
    assert Client().get(f"/media/{caminho.as_posix()}").status_code == 404


# Arquivos sem uso.


def novas(portfolio):
    """Ids do envio pendente, na ordem."""
    return [i["id"] for i in envio_pendente(portfolio).dados["imagens"]]


@pytest.fixture
def em_uso(client):
    """Duas imagens no ar (a, b) e um envio que troca `a` por `c`."""
    usuario, croche = artesao_com_portfolio(client)
    a, b = com_imagens(client, croche, 2)
    enviar_portfolio(
        client, croche, nova_1=arquivo_enviado(), **{f"imagem-{a}-remover": "on"}
    )
    c = novas(croche)[1]
    return usuario, croche, a, b, c


def test_reenviar_apaga_so_o_sem_uso(client, midia, em_uso):
    """Portfólio passa por aprovação (design: arquivo em uso nunca some)."""
    _, croche, a, b, c = em_uso
    conferir_arquivos(midia, [a, b, c])

    enviar_portfolio(
        client, croche, nova_1=arquivo_enviado(), **{f"imagem-{c}-remover": "on"}
    )

    conferir_arquivos(midia, [a, b, novas(croche)[1]])


@pytest.mark.parametrize("acao, ficam", [("aprovar", "bc"), ("recusar", "ab")])
def test_decidir_apaga_o_sem_uso(midia, em_uso, acao, ficam):
    """Portfólio passa por aprovação (design: aprovar e recusar limpam)."""
    _, croche, a, b, c = em_uso

    decidir(croche, acao)

    conferir_arquivos(midia, [{"a": a, "b": b, "c": c}[n] for n in ficam])


def test_tirar_o_papel_apaga_portfolios_e_arquivos(client, midia, em_uso):
    """Portfólio passa por aprovação (design: vale quando o papel é tirado)."""
    from catalogo.models import Portfolio

    Envio = apps.get_model("aprovacao", "Envio")
    usuario, croche, *_ = em_uso
    outro = Client()
    _, alheio = artesao_com_portfolio(outro, "outro_artesao", categoria("Tecido"))
    deles = com_imagens(outro, alheio)
    vinculo = vinculo_de(usuario, "artesaos")
    client.force_login(personagem("adm_artesaos"))

    with efetivando():
        resposta = client.post(f"/painel/vinculos/{vinculo.pk}/remover/")

    assert resposta.status_code == 302
    assert list(Portfolio.objects.values_list("pk", flat=True)) == [alheio.pk]
    assert not Envio.pendentes.exists()
    conferir_arquivos(midia, deles)


def preparar(nome, client, croche, c):
    """Devolve a ação (um POST) que apagaria ou criaria arquivos."""
    if nome == "enviar":
        return lambda: enviar_portfolio(
            client, croche, nova_1=arquivo_enviado(), **{f"imagem-{c}-remover": "on"}
        )
    admin = Client(raise_request_exception=False)
    admin.force_login(personagem("adm_artesaos"))
    if nome == "tirar o papel":
        caminho = f"/painel/vinculos/{croche.vinculo_id}/remover/"
    else:
        caminho = f"/painel/aprovacoes/{envio_pendente(croche).pk}/{nome}/"

    def agir():
        with efetivando():
            return admin.post(caminho)

    return agir


@VARIAS_CONEXOES
@pytest.mark.parametrize("no_commit", [False, True], ids=["gravacao", "commit"])
@pytest.mark.parametrize("nome", ["enviar", "aprovar", "recusar", "tirar o papel"])
def test_transacao_desfeita_nao_mexe_nos_arquivos(midia, nome, no_commit):
    """Portfólio passa por aprovação (design: o disco só muda depois da transação).

    Se a transação falha, até no fim dela, nada sai do disco, e o que um envio
    tinha acabado de gravar é apagado.
    """
    client = Client(raise_request_exception=False)
    _, croche = artesao_com_portfolio(client)
    a, b = com_imagens(client, croche, 2)
    enviar_portfolio(
        client, croche, nova_1=arquivo_enviado(), **{f"imagem-{a}-remover": "on"}
    )
    c = novas(croche)[1]
    agir = preparar(nome, client, croche, c)
    quebrar_o_log(no_commit)
    try:
        resposta = agir()
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert novas(croche) == [b, c]
    conferir_arquivos(midia, [a, b, c])


@VARIAS_CONEXOES
def test_envios_ao_mesmo_tempo(midia):
    """Portfólio passa por aprovação (design: um pendente, e os arquivos dele)."""
    from aprovacao.models import Envio

    client = Client(raise_request_exception=False)
    usuario, croche = artesao_com_portfolio(client)
    clientes = [Client(raise_request_exception=False) for _ in range(4)]
    for outro in clientes:
        outro.force_login(usuario)

    codigos = em_paralelo(
        lambda c: enviar_portfolio(c, croche, nova_1=arquivo_enviado()).status_code,
        clientes,
        4,
    )

    assert set(codigos) <= {200, 302} and 302 in codigos, codigos
    assert Envio.pendentes.count() == 1
    conferir_arquivos(midia, novas(croche))


# A foto do artesão: o mesmo tratamento das outras imagens.


def test_foto_sem_metadados(client):
    """Imagem enviada com segurança, "Foto com localização": vale na do artesão."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(
        client, croche, foto=arquivo_enviado(bytes_de_imagem(exif=exif))
    )

    assert resposta.status_code == 302
    (caminho,) = arquivos_no_banco().values()
    gravado = caminho.read_bytes()
    assert dict(Image.open(io.BytesIO(gravado)).getexif()) == {}
    assert b"secret" not in gravado


def test_foto_que_nao_e_imagem(client, midia):
    """Imagem enviada com segurança, "Arquivo que não é imagem": na do artesão."""
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(
        client,
        croche,
        nova_1=arquivo_enviado(),
        foto=arquivo_enviado(b"nao sou imagem", "foto.jpg"),
    )

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert arquivos_no_banco() == {}
    assert arquivos_no_disco(midia) == set()


@pytest.mark.parametrize(
    "quem, codigo", [("dono", 200), ("adm_artesaos", 200), ("outro_artesao", 403)]
)
def test_quem_ve_a_foto_pendente(client, quem, codigo):
    """Imagem enviada com segurança, "Imagem pendente": a foto do artesão."""
    usuario, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche, foto=arquivo_enviado())
    foto = envio_pendente(croche).dados["foto"]
    client.force_login(usuario if quem == "dono" else personagem(quem))

    assert client.get(endereco(foto)).status_code == codigo


@pytest.mark.parametrize("acao, fica", [("aprovar", "nova"), ("recusar", "velha")])
def test_limpeza_conta_a_foto(client, midia, acao, fica):
    """Portfólio passa por aprovação (design: a limpeza de arquivos conta a foto)."""
    _, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche, foto=arquivo_enviado())
    decidir(croche)
    ids = {"velha": croche.foto}
    enviar_portfolio(client, croche, foto=arquivo_enviado())
    ids["nova"] = envio_pendente(croche).dados["foto"]
    conferir_arquivos(midia, ids.values())

    decidir(croche, acao)

    assert croche.foto == ids[fica]
    conferir_arquivos(midia, [ids[fica]])


def test_reenviar_apaga_a_foto_sem_uso(client, midia):
    """Portfólio passa por aprovação (design: o pendente substituído não fica)."""
    _, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche, foto=arquivo_enviado())

    enviar_portfolio(client, croche, foto=arquivo_enviado())

    conferir_arquivos(midia, [envio_pendente(croche).dados["foto"]])
