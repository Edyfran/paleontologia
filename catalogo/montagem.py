"""Monta o PDF com o WeasyPrint, a partir dos dados de `pdf.dados()`.

O WeasyPrint só abre o que está na lista do buscador: as artes, as fontes e as
imagens daquele catálogo. Qualquer outro endereço é recusado.
"""

import io
import logging
from pathlib import Path

import weasyprint
from django.core.files.storage import default_storage
from django.template.loader import render_to_string
from PIL import Image, ImageChops
from weasyprint.urls import URLFetcher, URLFetcherResponse

from . import publico

log = logging.getLogger(__name__)

# Maior lado, em pixels, do que entra no PDF: o dobro do quadro em que aparece.
LADO_DA_FOTO = 1200
LADO_MENOR = 500
QUALIDADE = 80

# Itens por folha.
CATEGORIAS_NO_INDICE = 5
PESSOAS_NA_EQUIPE = 5
REALIZADORES_NA_FOLHA = 6

# A linha das logos, em pixels da folha.
LOGO_MAIOR = (291, 225)
LINHA_DE_LOGOS = 1300
ENTRE_LOGOS = 28

FONTES = Path(__file__).resolve().parent / "fontes"
ARTES = Path(__file__).resolve().parent / "static" / "catalogo"
TIPOS = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
# As artes entram achatadas, em JPEG, na cor do lugar em que aparecem: o PDF fica
# sem máscaras de transparência, mais leve e mais rápido de montar. O começo do
# endereço diz a cor.
FUNDOS = {"arte": "#e9e2d0", "moldura": "#dfd3bf", "branco": "#ffffff"}
# Morros que o desenho usa virados.
GIROS = {
    "morro-ocre-virado": ("morro-ocre.png", Image.Transpose.ROTATE_180),
    "morro-ocre-espelho": ("morro-ocre.png", Image.Transpose.FLIP_LEFT_RIGHT),
    "morro-areia-espelho": ("morro-areia.png", Image.Transpose.FLIP_LEFT_RIGHT),
}
# Os morros do índice se sobrepõem: viram uma imagem só. (arquivo, caixa).
MORROS_DO_INDICE = (
    ("morro-claro.png", (0, 18, 578, 810)),
    ("morro-ocre.png", (300, 672, 670, 810)),
    ("morro-terracota.png", (0, 415, 565, 810)),
)
# As colunas do contato na ficha, cada uma com o maior texto que ela aguenta.
COLUNAS = (
    (("WhatsApp", "Redes e site"), 30),
    (("Telefone", "E-mail"), 32),
    (("Cidade", "Endereço"), 40),
)


class Buscador(URLFetcher):
    def __init__(self, permitidos):
        """`permitidos`: {endereço: função que devolve (bytes, tipo)}."""
        super().__init__(allowed_protocols=())
        self.permitidos = permitidos

    def fetch(self, url, headers=None):
        if url not in self.permitidos:
            raise ValueError(f"Endereço fora do catálogo: {url}")
        corpo, tipo = self.permitidos[url]()
        return URLFetcherResponse(url, corpo, {"Content-Type": tipo})


def _foto(nome, lado):
    """A imagem reduzida, lida do disco só quando o PDF chega nela."""
    with default_storage.open(nome, "rb") as arquivo, Image.open(arquivo) as imagem:
        imagem.thumbnail((lado, lado))
        saida = io.BytesIO()
        imagem.convert("RGB").save(saida, "JPEG", quality=QUALIDADE)
    return saida.getvalue(), "image/jpeg"


def _logo(nome, lado):
    """A logo multiplicada pela cor da folha: o branco em volta dela some."""
    with default_storage.open(nome, "rb") as arquivo, Image.open(arquivo) as imagem:
        imagem.thumbnail((lado, lado))
        logo = imagem.convert("RGB")
    return _jpeg(ImageChops.multiply(logo, Image.new("RGB", logo.size, FUNDOS["arte"])))


def _medir_logos(folha):
    """Cada logo no maior tamanho que cabe; se a linha não cabe, todas encolhem."""
    largura_maxima, altura_maxima = LOGO_MAIOR
    for item in folha:
        # Sem imagem, o nome ocupa o lugar dela.
        largura, altura = LOGO_MAIOR
        if item["url"]:
            try:
                with default_storage.open(item["imagem"], "rb") as arquivo:
                    with Image.open(arquivo) as imagem:
                        largura, altura = imagem.size
            except OSError:
                log.exception("A logo de %s não abriu.", item["nome"])
                item["url"] = ""
        escala = min(largura_maxima / largura, altura_maxima / altura)
        item["largura"], item["altura"] = largura * escala, altura * escala
    livre = LINHA_DE_LOGOS - ENTRE_LOGOS * (len(folha) - 1)
    escala = min(1, livre / sum(item["largura"] for item in folha))
    for item in folha:
        item["largura"] = round(item["largura"] * escala)
        item["altura"] = round(item["altura"] * escala)
    return folha


def _jpeg(imagem):
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=92, subsampling=0)
    return saida.getvalue(), "image/jpeg"


def _arte(nome, cor, giro=None):
    """A arte sobre a cor do lugar em que aparece."""
    with Image.open(ARTES / nome) as original:
        arte = original.convert("RGBA")
    if giro is not None:
        arte = arte.transpose(giro)
    fundo = Image.new("RGB", arte.size, cor)
    fundo.paste(arte, mask=arte)
    return _jpeg(fundo)


def _morros_do_indice():
    fundo = Image.new("RGB", (680, 810), FUNDOS["arte"])
    for nome, (x, y, direita, baixo) in MORROS_DO_INDICE:
        with Image.open(ARTES / nome) as original:
            morro = original.convert("RGBA").resize((direita - x, baixo - y))
        fundo.paste(morro, (x, y), mask=morro)
    return _jpeg(fundo)


def _fixos():
    """Artes e fontes, por endereço `catalogo:`."""
    permitidos = {}
    for pasta, prefixo in ((ARTES, "arte"), (FONTES, "fontes")):
        for caminho in pasta.rglob("*"):
            if tipo := TIPOS.get(caminho.suffix):
                url = f"catalogo:{prefixo}/{caminho.relative_to(pasta).as_posix()}"
                permitidos[url] = lambda c=caminho, t=tipo: (c.read_bytes(), t)
    for lugar, cor in FUNDOS.items():
        for caminho in ARTES.glob("*.png"):
            permitidos[f"catalogo:{lugar}/{caminho.name}"] = (
                lambda n=caminho.name, c=cor: _arte(n, c)
            )
    for apelido, (nome, giro) in GIROS.items():
        permitidos[f"catalogo:arte/{apelido}.png"] = lambda n=nome, g=giro: _arte(
            n, FUNDOS["arte"], g
        )
    permitidos["catalogo:arte/morros-do-indice.jpg"] = _morros_do_indice
    return permitidos


def _ficha(artesao):
    """Os tamanhos saem do comprimento dos textos: a folha é montada uma vez só."""
    descricao = artesao["descricao"]
    tamanho = len(descricao) + 80 * descricao.count("\n")
    letra = "grande" if tamanho <= 400 else "media" if tamanho <= 850 else "miuda"
    nome = len(artesao["nome"])
    corpo = "n1" if nome <= 24 else "n2" if nome <= 33 else "n3" if nome <= 80 else "n4"
    itens = [publico.contato(*par) for par in artesao["contato"]]
    colunas, em_lista = [], False
    for rotulos, maximo in COLUNAS:
        coluna = [i for i in itens if i["rotulo"] in rotulos]
        colunas.append(coluna)
        # Valor comprido não cabe em coluna: vira uma lista, que pode passar de
        # folha.
        em_lista = em_lista or any(len(i["texto"]) > maximo for i in coluna)
    # Nome de duas linhas, como as demais sobras de texto, encolhe o que está embaixo.
    apertada = (
        letra == "miuda" or nome > 33 or em_lista or any(len(c) > 2 for c in colunas)
    )
    for item in itens:
        item["largo"] = len(item["texto"]) > 40
    return artesao | {
        "letra": letra,
        "corpo_do_nome": corpo,
        "apertada": apertada,
        "em_lista": em_lista,
        "itens": itens,
        "colunas": [c for c in colunas if c],
    }


def _folhas(itens, por_folha):
    return [itens[n : n + por_folha] for n in range(0, len(itens), por_folha)]


def _enderecar(conteudo):
    """Uma cópia dos dados com o endereço de cada imagem, e a lista deles."""
    permitidos = _fixos()

    def endereco(nome, lado, abrir=_foto):
        url = f"catalogo:foto/{lado}/{nome}"
        permitidos[url] = lambda: abrir(nome, lado)
        return url

    def artesao(a):
        foto = a["foto"]
        if foto:
            foto = foto | {"url": endereco(foto["arquivo"], LADO_DA_FOTO)}
        produtos = [
            p | {"url": endereco(p["arquivo"], LADO_MENOR)} for p in a["produtos"]
        ]
        return _ficha(a) | {"foto": foto, "produtos": produtos}

    def creditos(lista, por_folha, abrir=_foto):
        com_endereco = [
            c | {"url": endereco(c["imagem"], LADO_MENOR, abrir) if c["imagem"] else ""}
            for c in lista
        ]
        return _folhas(com_endereco, por_folha)

    categorias = [
        c | {"artesaos": [artesao(a) for a in c["artesaos"]]}
        for c in conteudo["categorias"]
    ]
    enderecado = conteudo | {
        "categorias": categorias,
        "indice": _folhas(categorias, CATEGORIAS_NO_INDICE),
        "equipe": creditos(conteudo["equipe"], PESSOAS_NA_EQUIPE),
        "realizadores": [
            _medir_logos(folha)
            for folha in creditos(
                conteudo["realizadores"], REALIZADORES_NA_FOLHA, _logo
            )
        ],
    }
    return enderecado, permitidos


def pdf(conteudo):
    """Os bytes do PDF."""
    enderecado, permitidos = _enderecar(conteudo)
    html = render_to_string("catalogo/pdf/catalogo.html", enderecado)
    # Com marcação (`pdf_tags`), as imagens levam o texto alternativo.
    return weasyprint.HTML(string=html, url_fetcher=Buscador(permitidos)).write_pdf(
        pdf_tags=True
    )
