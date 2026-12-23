"""As malhas fechadas dos três modelos 3D, em milímetros.

Cada função devolve uma matriz (triângulos, 3 vértices, 3 coordenadas), com os
vértices no sentido anti-horário para quem olha de fora.
"""

import numpy as np

from modelos3d.converter import TRIANGULO


def _tubo(aneis, inicio, fim):
    """Liga os anéis (anel, lado, xyz) e fecha as duas pontas em um vértice."""
    a, b = aneis[:-1], aneis[1:]
    a2, b2 = np.roll(a, -1, axis=1), np.roll(b, -1, axis=1)
    lados = np.concatenate(
        [np.stack(t, axis=-2).reshape(-1, 3, 3) for t in ((a, a2, b2), (a, b2, b))]
    )
    primeiro, ultimo = aneis[0], aneis[-1]
    tampas = [
        np.stack(
            [
                np.broadcast_to(inicio, primeiro.shape),
                np.roll(primeiro, -1, 0),
                primeiro,
            ],
            axis=1,
        ),
        np.stack(
            [np.broadcast_to(fim, ultimo.shape), ultimo, np.roll(ultimo, -1, 0)],
            axis=1,
        ),
    ]
    return np.concatenate([lados, *tampas])


def ovo(aneis=48, lados=64):
    u = np.linspace(0, np.pi, aneis + 2)[1:-1, None]
    v = np.linspace(0, 2 * np.pi, lados, endpoint=False)[None, :]
    # Uma ponta mais fina que a outra.
    raio = 30 * np.sin(u) * (1 - 0.13 * np.cos(u))
    z = np.broadcast_to(-42 * np.cos(u), (aneis, lados))
    pontos = np.stack([raio * np.cos(v), raio * np.sin(v), z], axis=-1)
    return _tubo(pontos, np.array([0, 0, -42.0]), np.array([0, 0, 42.0]))


def amonite(passos=320, lados=20):
    """Um tubo enrolado em espiral que cresce, com costelas."""
    t = np.linspace(0, 3.5 * 2 * np.pi, passos)
    espiral = 3.2 * np.exp(0.13 * t)
    raio = 0.37 * espiral * (1 + 0.07 * np.sin(20 * t))
    fora = np.stack([np.cos(t), np.sin(t), np.zeros_like(t)], axis=-1)
    cima = np.array([0.0, 0.0, 1.0])
    v = np.linspace(0, 2 * np.pi, lados, endpoint=False)[None, :, None]
    secao = np.cos(v) * fora[:, None] + 0.8 * np.sin(v) * cima
    centro = espiral[:, None] * fora
    aneis = centro[:, None] + raio[:, None, None] * secao
    # A seção gira ao contrário da do ovo: os vértices são invertidos.
    return _tubo(aneis, centro[0], centro[-1])[:, ::-1]


def _sulco(x, y, inicio, fim, largura):
    """0 fora do dedo e 1 no eixo dele, afinando até a ponta."""
    inicio, eixo = np.array(inicio), np.subtract(fim, inicio)
    ponto = np.stack([x, y], axis=-1) - inicio
    parte = np.clip(ponto @ eixo / (eixo @ eixo), 0, 1)
    distancia = np.linalg.norm(ponto - parte[..., None] * eixo, axis=-1)
    meia = largura * (1 - 0.6 * parte)
    return np.clip(1.6 * (1 - (distancia / meia) ** 2), 0, 1)


def laje_com_pegada(colunas=60, linhas=72):
    """Uma laje de borda irregular com a pegada de três dedos afundada no topo."""
    x, y = np.meshgrid(np.linspace(-45, 45, colunas), np.linspace(-55, 55, linhas))
    calcanhar = (0, -22)
    pegada = np.maximum.reduce(
        [
            _sulco(x, y, calcanhar, (0, 38), 12),
            _sulco(x, y, calcanhar, (-30, 20), 11),
            _sulco(x, y, calcanhar, (30, 20), 11),
        ]
    )
    topo = 14 + 0.8 * np.sin(x / 7) * np.cos(y / 9) - 7 * pegada
    # A borda torta vale para o topo e para o fundo, e a malha continua fechada.
    x = x * (1 + 0.07 * np.sin(y / 11) + 0.03 * np.sin(y / 4))
    y = y * (1 + 0.05 * np.cos(x / 13) + 0.02 * np.sin(x / 5))
    cima = np.stack([x, y, topo], axis=-1)
    baixo = np.stack([x, y, np.zeros_like(x)], axis=-1)

    def faces(grade):
        a, b = grade[:-1, :-1], grade[:-1, 1:]
        c, d = grade[1:, 1:], grade[1:, :-1]
        return np.concatenate(
            [np.stack(t, axis=-2).reshape(-1, 3, 3) for t in ((a, b, c), (a, c, d))]
        )

    def borda(grade):
        return np.concatenate(
            [grade[0, :-1], grade[:-1, -1], grade[-1, :0:-1], grade[:0:-1, 0]]
        )

    em_cima, em_baixo = borda(cima), borda(baixo)
    cima2, baixo2 = np.roll(em_cima, -1, 0), np.roll(em_baixo, -1, 0)
    paredes = [
        np.stack((em_baixo, baixo2, cima2), axis=1),
        np.stack((em_baixo, cima2, em_cima), axis=1),
    ]
    return np.concatenate([faces(cima), faces(baixo)[:, ::-1], *paredes])


def stl(triangulos):
    """STL binário, com as normais em branco: quem mostra as calcula."""
    saida = np.zeros(len(triangulos), dtype=TRIANGULO)
    saida["v"] = triangulos
    return bytes(80) + len(saida).to_bytes(4, "little") + saida.tobytes()
