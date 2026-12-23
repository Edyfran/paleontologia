"""Confere um STL e grava a versão leve. Roda em um processo separado, com limites.

Uso: converter.py <original> <leve>. Escreve na saída padrão o número de
triângulos do original. Se recusar, sai com um dos códigos abaixo. Não depende
do Django.
"""

import os
import sys
from array import array

import fast_simplification
import numpy as np

INVALIDO, SEM_VERSAO_LEVE = 10, 11

TRIANGULOS_DA_LEVE = 100_000
LINHA_MAXIMA = 10_000
SEGUNDOS_DE_CPU = 40
MEMORIA = 3 * 1024 * 1024 * 1024
# Cabeçalho de 80 bytes, contagem de 4 e 50 bytes por triângulo.
TRIANGULO = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
BYTES_DA_LEVE = 84 + TRIANGULO.itemsize * TRIANGULOS_DA_LEVE


class Recusado(Exception):
    pass


def limitar():
    try:
        import resource
    except ImportError:  # Windows: só na máquina de quem desenvolve.
        return
    for limite, valor in (
        (resource.RLIMIT_CPU, SEGUNDOS_DE_CPU),
        (resource.RLIMIT_AS, MEMORIA),
        (resource.RLIMIT_FSIZE, BYTES_DA_LEVE),
    ):
        resource.setrlimit(limite, (valor, valor))


def ler(caminho):
    """Os vértices como matriz (triângulos, 3, 3)."""
    tamanho = os.path.getsize(caminho)
    with open(caminho, "rb") as entrada:
        cabecalho = entrada.read(84)
        # O tamanho exato vem antes do texto: há binário que começa com "solid".
        total = int.from_bytes(cabecalho[80:], "little")
        if len(cabecalho) == 84 and tamanho == 84 + TRIANGULO.itemsize * total:
            triangulos = np.fromfile(entrada, dtype=TRIANGULO)["v"]
        else:
            entrada.seek(0)
            triangulos = np.frombuffer(ler_texto(entrada), "f4").reshape(-1, 3, 3)
    if not len(triangulos) or not np.isfinite(triangulos).all():
        raise Recusado(INVALIDO)
    return triangulos


def linhas(entrada):
    """As palavras de cada linha que não está em branco."""
    while linha := entrada.readline(LINHA_MAXIMA):
        if len(linha) == LINHA_MAXIMA:
            raise Recusado(INVALIDO)
        if palavras := linha.lower().split():
            yield palavras


def ler_texto(entrada):
    coordenadas = array("f")
    resto = linhas(entrada)

    def exigir(*inicio):
        palavras = next(resto)
        if palavras[: len(inicio)] != list(inicio):
            raise Recusado(INVALIDO)
        return palavras[len(inicio) :]

    for palavras in resto:
        if palavras[0] != b"solid":
            raise Recusado(INVALIDO)
        while (palavras := next(resto))[0] != b"endsolid":
            if palavras[0] != b"facet":
                raise Recusado(INVALIDO)
            exigir(b"outer", b"loop")
            for _ in range(3):
                vertice = exigir(b"vertex")
                if len(vertice) != 3:
                    raise Recusado(INVALIDO)
                coordenadas.extend(map(float, vertice))
            exigir(b"endloop")
            exigir(b"endfacet")
    return coordenadas


def simplificar(triangulos):
    # Une os vértices repetidos. Somar zero faz -0.0 virar 0.0.
    soltos = triangulos.reshape(-1, 3) + np.float32(0)
    pontos, faces = np.unique(soltos.view("V12").ravel(), return_inverse=True)
    del soltos
    pontos = pontos.view("f4").reshape(-1, 3)
    faces = faces.astype("i4").reshape(-1, 3)
    # Malha muito solta não chega ao alvo de primeira: insiste com mais força.
    for forca in (7, 10):
        pontos, faces = fast_simplification.simplify(
            pontos, faces, target_count=TRIANGULOS_DA_LEVE, agg=forca
        )
        if len(faces) <= TRIANGULOS_DA_LEVE:
            break
    leve = pontos.astype("f4")[faces]
    if not 0 < len(leve) <= TRIANGULOS_DA_LEVE or not np.isfinite(leve).all():
        raise Recusado(SEM_VERSAO_LEVE)
    return leve


def gravar(triangulos, caminho):
    """STL binário com o cabeçalho em branco. Quem mostra calcula as normais."""
    saida = np.zeros(len(triangulos), dtype=TRIANGULO)
    saida["v"] = triangulos
    with open(caminho, "wb") as destino:
        destino.write(bytes(80) + len(saida).to_bytes(4, "little"))
        destino.write(saida.tobytes())


def main():
    original, leve = sys.argv[1:]
    limitar()
    try:
        triangulos = ler(original)
        total = len(triangulos)
        if total > TRIANGULOS_DA_LEVE:
            triangulos = simplificar(triangulos)
        gravar(triangulos, leve)
    except Recusado as recusa:
        return recusa.args[0]
    except Exception:
        # Texto torto levanta erros de vários tipos.
        return INVALIDO
    print(total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
