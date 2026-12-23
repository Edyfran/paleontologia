"""As imagens desenhadas na hora: sem rosto e com a palavra EXEMPLO."""

import io
import math
import random

from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

# As cores do catálogo, pelo nome que a categoria usa.
CORES = {
    "terracota": "#a5533a",
    "ocre": "#d9a441",
    "verde": "#55604a",
    "azul": "#2f6f82",
    "roxo": "#7a3f63",
}
AREIA = "#e9e2d0"
ESCURO = "#1c1a17"
CEU = "#a9c6c9"
CHAO = "#c99a63"

# Céu, sol e os três planos de morros.
TEMAS = (
    (CEU, CORES["ocre"], (CORES["azul"], CORES["verde"], CHAO)),
    (AREIA, CORES["terracota"], (CORES["ocre"], CORES["terracota"], CORES["verde"])),
    ("#e8c9a0", AREIA, (CORES["roxo"], CORES["terracota"], CHAO)),
    (CEU, AREIA, (CORES["verde"], CORES["ocre"], CORES["terracota"])),
)

_XMP_360 = (
    '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description xmlns:GPano="http://ns.google.com/photos/1.0/panorama/" '
    'GPano:ProjectionType="equirectangular"/></rdf:RDF></x:xmpmeta>'
)


def _como_arquivo(imagem, formato="PNG", **opcoes):
    saida = io.BytesIO()
    imagem.save(saida, formato, **opcoes)
    return ContentFile(saida.getvalue())


def _escrever(desenho, largura, altura):
    """A palavra EXEMPLO em uma tarja, na parte de baixo."""
    fonte = ImageFont.load_default(size=largura // 8)
    topo = altura - largura // 5
    desenho.rectangle((0, topo, largura, topo + largura // 7), fill=AREIA)
    meio = (largura / 2, topo + largura / 14)
    desenho.text(meio, "EXEMPLO", font=fonte, fill=ESCURO, anchor="mm")


def avatar(cor):
    """Cabeça e ombros, sem rosto, no fundo da cor da categoria."""
    imagem = Image.new("RGB", (1200, 1500), CORES[cor])
    desenho = ImageDraw.Draw(imagem)
    desenho.ellipse((390, 250, 810, 720), fill=AREIA)
    desenho.ellipse((170, 790, 1030, 1900), fill=AREIA)
    _escrever(desenho, 1200, 1500)
    return _como_arquivo(imagem)


def produto(semente):
    """Um padrão geométrico. Sementes diferentes dão desenhos diferentes."""
    sorteio = random.Random(semente)
    fundo, *tintas = sorteio.sample([*CORES.values(), AREIA], 4)
    imagem = Image.new("RGB", (1200, 1000), fundo)
    desenho = ImageDraw.Draw(imagem)
    forma = semente % 3
    passo = sorteio.choice((150, 200, 250))
    for linha, y in enumerate(range(0, 1000, passo)):
        for coluna, x in enumerate(range(0, 1200, passo)):
            tinta = tintas[(linha + coluna) % len(tintas)]
            caixa = (x + 12, y + 12, x + passo - 12, y + passo - 12)
            if forma == 0:
                desenho.ellipse(caixa, fill=tinta)
            elif forma == 1:
                pontas = [(x, y + passo), (x + passo / 2, y), (x + passo, y + passo)]
                desenho.polygon(pontas, fill=tinta)
            else:
                desenho.rectangle(caixa, fill=tinta)
                desenho.line(caixa, fill=fundo, width=20)
    _escrever(desenho, 1200, 1000)
    return _como_arquivo(imagem)


# Os elementos da frente de uma paisagem, todos com a base em (x, y).


def _cacto(desenho, x, y, t):
    verde = "#3f4f36"

    def haste(x0, y0, x1, y1):
        desenho.rounded_rectangle((x0, y0, x1, y1), radius=t * 0.11, fill=verde)

    haste(x - t * 0.11, y - t, x + t * 0.11, y)
    for lado, altura in ((-1, 0.45), (1, 0.62)):
        ponta = x + lado * t * 0.42
        esquerda, direita = sorted((x, ponta))
        haste(esquerda, y - t * altura, direita, y - t * 0.3)
        haste(
            ponta - t * 0.09,
            y - t * (altura + 0.3),
            ponta + t * 0.09,
            y - t * (altura - 0.1),
        )


def _pedras(desenho, x, y, t):
    for largura, base, tinta in (
        (0.9, 0.0, "#8b7a66"),
        (0.65, 0.3, "#a39079"),
        (0.4, 0.57, "#75675a"),
    ):
        meia = t * largura / 2
        topo = y - t * (base + 0.36)
        desenho.ellipse((x - meia, topo, x + meia, y - t * base), fill=tinta)


def _arvore(desenho, x, y, t):
    desenho.rectangle((x - t * 0.07, y - t * 0.55, x + t * 0.07, y), fill="#6b4a32")
    for dx, dy, raio in ((-0.28, 0.6, 0.26), (0.28, 0.6, 0.26), (0, 0.78, 0.33)):
        cx, cy, r = x + t * dx, y - t * dy, t * raio
        desenho.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#46603b")


def _mudas(desenho, x, y, t):
    for n in range(-2, 3):
        base = x + n * t * 0.45
        desenho.ellipse(
            (base - t * 0.17, y - t * 0.08, base + t * 0.17, y + t * 0.08),
            fill="#6b4a32",
        )
        desenho.line((base, y, base, y - t * 0.35), fill="#2f4327", width=10)
        for lado in (-1, 1):
            folha = sorted((base, base + lado * t * 0.17))
            desenho.ellipse(
                (folha[0], y - t * 0.45, folha[1], y - t * 0.32), fill="#6f8f4a"
            )


def _livros(desenho, x, y, t):
    altura = t * 0.17
    for n, (cor, desvio) in enumerate(
        (("azul", 0), ("terracota", 0.08), ("ocre", -0.05), ("roxo", 0.03))
    ):
        base = y - n * altura
        esquerda = x + t * (desvio - 0.45)
        caixa = (esquerda, base - altura, esquerda + t * 0.9, base)
        desenho.rectangle(caixa, fill=CORES[cor], outline=ESCURO, width=4)
        desenho.rectangle(
            (caixa[2] - t * 0.12, caixa[1] + 8, caixa[2] - 4, caixa[3] - 8), fill=AREIA
        )


ELEMENTOS = {
    "cactos": _cacto,
    "pedras": _pedras,
    "arvores": _arvore,
    "mudas": _mudas,
    "livros": _livros,
}


def paisagem(semente, elemento):
    """Sol, morros e, na frente, o `elemento` (uma chave de `ELEMENTOS`)."""
    sorteio = random.Random(semente)
    ceu, sol, morros = TEMAS[semente % len(TEMAS)]
    largura, altura = 1600, 1200
    imagem = Image.new("RGB", (largura, altura), ceu)
    desenho = ImageDraw.Draw(imagem)
    cx, cy, r = sorteio.randrange(200, 1400), sorteio.randrange(170, 330), 110
    desenho.ellipse((cx - r, cy - r, cx + r, cy + r), fill=sol)
    for plano, tinta in enumerate(morros):
        base = 500 + plano * 170
        fase = sorteio.uniform(0, math.tau)
        ondas = sorteio.uniform(1, 2.5)
        cume = [
            (x, base + 90 * math.sin(math.tau * ondas * x / largura + fase))
            for x in range(0, largura + 40, 40)
        ]
        desenho.polygon([*cume, (largura, altura), (0, altura)], fill=tinta)
    for posicao in (0.2, 0.52, 0.8):
        x = largura * posicao + sorteio.randrange(-90, 90)
        tamanho = sorteio.randrange(190, 300)
        ELEMENTOS[elemento](desenho, x, sorteio.randrange(790, 850), tamanho)
    _escrever(desenho, largura, altura)
    return _como_arquivo(imagem)


def panorama_360():
    """A volta inteira, com horizonte e pontos de referência.

    Os morros têm um número inteiro de ondas e o que passa de uma borda é
    repetido na outra: as duas se encontram sem emenda.
    """
    largura, altura, horizonte = 2000, 1000, 500
    imagem = Image.new("RGB", (largura, altura), CHAO)
    desenho = ImageDraw.Draw(imagem)
    alto, baixo = (47, 111, 130), (216, 226, 214)
    for y in range(horizonte):
        parte = y / horizonte
        cor = tuple(
            round(a + (b - a) * parte) for a, b in zip(alto, baixo, strict=True)
        )
        desenho.line((0, y, largura, y), fill=cor)
    for base, amplitude, ondas, tinta in (
        (450, 45, 3, CORES["azul"]),
        (490, 30, 5, CORES["verde"]),
    ):
        cume = [
            (x, base + amplitude * math.sin(math.tau * ondas * x / largura))
            for x in range(0, largura + 1, 10)
        ]
        chao = [(largura, horizonte + 30), (0, horizonte + 30)]
        desenho.polygon([*cume, *chao], fill=tinta)
    desenho.rectangle((0, horizonte + 20, largura, altura), fill=CHAO)
    # Linhas na horizontal viram círculos em volta de quem olha.
    for y in (570, 660, 790):
        desenho.line((0, y, largura, y), fill="#b3854f", width=4)
    desenho.ellipse((1400, 150, 1490, 240), fill=AREIA)
    fonte = ImageFont.load_default(size=60)
    marcos = ((0, "arvores"), (500, "cactos"), (1000, "pedras"), (1500, "cactos"))
    for centro, elemento in marcos:
        for x in (centro - largura, centro, centro + largura):
            ELEMENTOS[elemento](desenho, x, 610, 190)
            desenho.rounded_rectangle((x - 160, 640, x + 160, 720), 12, fill=AREIA)
            desenho.text((x, 680), "EXEMPLO", font=fonte, fill=ESCURO, anchor="mm")
    return _como_arquivo(imagem, "JPEG", quality=90, xmp=_XMP_360.encode())
