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
    for traco in tracos:
        raio = max(1.0, traco["raio"] * max(largura, altura))
        pontos = [(x * largura, y * altura) for x, y in traco["pontos"]]
        xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
        caixa = (min(xs) - raio, min(ys) - raio, max(xs) + raio, max(ys) + raio)
        _borrar(imagem, caixa, _linha(pontos, raio))
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=85)
    return saida.getvalue()


def _elipse(desenho, caixa, esquerda, topo):
    x0, y0, x1, y1 = caixa
    desenho.ellipse((x0 - esquerda, y0 - topo, x1 - esquerda, y1 - topo), fill=255)


def _linha(pontos, raio):
    def desenhar(desenho, caixa, esquerda, topo):
        aqui = [(x - esquerda, y - topo) for x, y in pontos]
        if len(aqui) > 1:
            desenho.line(aqui, fill=255, width=round(raio * 2))
        # Pontas e curvas redondas. Um ponto só vale como um círculo.
        for x, y in aqui:
            desenho.ellipse((x - raio, y - raio, x + raio, y + raio), fill=255)

    return desenhar


def _borrar(imagem, caixa, desenhar):
    """Borra o que o desenho cobre. `caixa` é o retângulo da região."""
    esquerda, topo = max(0, int(caixa[0])), max(0, int(caixa[1]))
    direita = min(imagem.width, int(caixa[2]) + 1)
    baixo = min(imagem.height, int(caixa[3]) + 1)
    if direita <= esquerda or baixo <= topo:
        return
    recorte = imagem.crop((esquerda, topo, direita, baixo))
    maior = max(recorte.size)
    blocos = tuple(max(1, round(lado * BLOCOS / maior)) for lado in recorte.size)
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
