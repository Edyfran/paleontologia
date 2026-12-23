"""Borra os rostos escolhidos e os traços do pincel.

A imagem que chega aqui já foi regravada pelo portal: nunca é a que veio do
aparelho, nem a que veio do navegador.
"""

import io

from PIL import Image, ImageDraw, ImageFilter

# Poucos blocos: um borrão leve poderia ser revertido por programa.
BLOCOS = 4
AMPLIACAO = 8
# A elipse tem esta proporção do retângulo do rosto, e assim o cobre inteiro.
FOLGA_DO_ROSTO = 1.5
# Menor bloco de um traço, em fração do lado maior da foto: cobre quem borra o
# mesmo rosto aos poucos, em várias confirmações.
BLOCO_DO_TRACO = 0.08
# Traços a menos de meio raio um do outro contam como um só. O mapa que os junta é
# pequeno porque o preenchimento do Pillow é feito em Python.
FOLGA_ENTRE_TRACOS = 1.5
LADO_DO_MAPA = 250


def aplicar(jpeg, rostos, tracos):
    """Os bytes de um JPEG sem metadados, com as regiões borradas."""
    with Image.open(io.BytesIO(jpeg)) as original:
        imagem = original.convert("RGB")
    imagem.info = {}
    largura, altura = imagem.size
    for x, y, w, h in rostos:
        cx, cy = (x + w / 2) * largura, (y + h / 2) * altura
        rx = w * largura * FOLGA_DO_ROSTO / 2
        ry = h * altura * FOLGA_DO_ROSTO / 2
        _borrar(imagem, (cx - rx, cy - ry, cx + rx, cy + ry), _elipse)
    maior = max(largura, altura)
    linhas = [
        (
            [(x * largura, y * altura) for x, y in traco["pontos"]],
            max(1.0, traco["raio"] * maior),
        )
        for traco in tracos
    ]
    for regiao in _regioes(linhas, imagem.size):
        caixas = [_caixa(pontos, raio) for pontos, raio in regiao]
        x0, y0, x1, y1 = zip(*caixas, strict=True)
        caixa = (min(x0), min(y0), max(x1), max(y1))
        _borrar(imagem, caixa, _linhas(regiao), maior * BLOCO_DO_TRACO)
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=85)
    return saida.getvalue()


def _elipse(desenho, caixa, esquerda, topo):
    x0, y0, x1, y1 = caixa
    desenho.ellipse((x0 - esquerda, y0 - topo, x1 - esquerda, y1 - topo), fill=255)


def _caixa(pontos, raio):
    xs, ys = zip(*pontos, strict=True)
    return min(xs) - raio, min(ys) - raio, max(xs) + raio, max(ys) + raio


def _riscar(desenho, pontos, raio, cor):
    if len(pontos) > 1:
        desenho.line(pontos, fill=cor, width=round(raio * 2))
    # Pontas e curvas redondas. Um ponto só vale como um círculo.
    for x, y in pontos:
        desenho.ellipse((x - raio, y - raio, x + raio, y + raio), fill=cor)


def _linhas(regiao):
    def desenhar(desenho, caixa, esquerda, topo):
        for pontos, raio in regiao:
            aqui = [(x - esquerda, y - topo) for x, y in pontos]
            _riscar(desenho, aqui, raio, 255)

    return desenhar


def _regioes(linhas, tamanho):
    """Junta em uma lista só os traços que se tocam, ou quase.

    Borrados um a um, muitos toques pequenos deixariam um rosto grande
    reconhecível, porque os blocos de cada um seriam pequenos.
    """
    escala = LADO_DO_MAPA / max(tamanho)
    # Margem de um ponto: o começo de um traço fica sempre dentro do mapa.
    mapa = Image.new("L", tuple(int(lado * escala) + 3 for lado in tamanho), 0)
    desenho = ImageDraw.Draw(mapa)
    reduzidas = [
        [(x * escala + 1, y * escala + 1) for x, y in pontos] for pontos, _ in linhas
    ]
    for pontos, (_, raio) in zip(reduzidas, linhas, strict=True):
        _riscar(desenho, pontos, raio * escala * FOLGA_ENTRE_TRACOS + 1, 255)
    regioes = {}
    for pontos, linha in zip(reduzidas, linhas, strict=True):
        comeco = tuple(int(v) for v in pontos[0])
        if mapa.getpixel(comeco) == 255:
            # Cada mancha ganha um número. São no máximo 100 traços.
            ImageDraw.floodfill(mapa, comeco, len(regioes) + 1)
        regioes.setdefault(mapa.getpixel(comeco), []).append(linha)
    return list(regioes.values())


def _borrar(imagem, caixa, desenhar, bloco_minimo=0):
    """Borra o que o desenho cobre. `caixa` é o retângulo da região."""
    esquerda, topo = max(0, int(caixa[0])), max(0, int(caixa[1]))
    direita = min(imagem.width, int(caixa[2]) + 1)
    baixo = min(imagem.height, int(caixa[3]) + 1)
    if direita <= esquerda or baixo <= topo:
        return
    recorte = imagem.crop((esquerda, topo, direita, baixo))
    maior = max(recorte.size)
    bloco = max(maior / BLOCOS, bloco_minimo)
    blocos = tuple(max(1, round(lado / bloco)) for lado in recorte.size)
    # Reduz a poucos blocos, e a suavização é feita ainda pequena, para ser rápida.
    borrado = (
        recorte.resize(blocos, Image.Resampling.BOX)
        .resize(tuple(n * AMPLIACAO for n in blocos), Image.Resampling.NEAREST)
        .filter(ImageFilter.GaussianBlur(AMPLIACAO / 2))
        .resize(recorte.size, Image.Resampling.BILINEAR)
    )
    mascara = Image.new("L", recorte.size, 0)
    desenhar(ImageDraw.Draw(mascara), caixa, esquerda, topo)
    imagem.paste(borrado, (esquerda, topo), mascara)
