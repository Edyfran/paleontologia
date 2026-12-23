"""Procura rostos em um JPEG. Roda em um processo separado, com limites.

Lê a imagem na entrada padrão e escreve na saída a lista de rostos em JSON, cada
um como [x, y, largura, altura] em frações da imagem. Se não conseguir, sai com
erro: quem chama nunca trata isso como "nenhum rosto". Não depende do Django.
"""

import json
import sys
from pathlib import Path

MODELO = (
    Path(__file__).resolve().parent / "modelo" / "face_detection_yunet_2023mar.onnx"
)
# Baixo de propósito: melhor marcar um rosto que não existe do que perder um.
LIMIAR = 0.3
ROSTOS_MAXIMOS = 100
# O modelo foi treinado com rostos de até uns 300 px. A segunda passada, com a
# foto reduzida, acha o rosto em primeiro plano, que na primeira é grande demais.
LADO_REDUZIDO = 640
SOBREPOSICAO = 0.3

SEGUNDOS_DE_CPU = 10
MEMORIA = 2 * 1024 * 1024 * 1024


def limitar():
    try:
        import resource
    except ImportError:  # Windows: só na máquina de quem desenvolve.
        return
    resource.setrlimit(resource.RLIMIT_CPU, (SEGUNDOS_DE_CPU, SEGUNDOS_DE_CPU))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORIA, MEMORIA))


def procurar(dados):
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    imagem = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_COLOR)
    if imagem is None:
        raise ValueError("imagem ilegível")
    altura, largura = imagem.shape[:2]
    escalas = [1.0]
    if max(largura, altura) > LADO_REDUZIDO:
        escalas.append(LADO_REDUZIDO / max(largura, altura))
    detector = cv2.FaceDetectorYN.create(str(MODELO), "", (largura, altura), LIMIAR)
    caixas, notas = [], []
    for escala in escalas:
        tamanho = (max(1, round(largura * escala)), max(1, round(altura * escala)))
        menor = imagem
        if escala != 1:
            menor = cv2.resize(imagem, tamanho, interpolation=cv2.INTER_AREA)
        detector.setInputSize(tamanho)
        achados = detector.detect(menor)[1]
        for linha in [] if achados is None else achados:
            x, y, w, h = (float(v) for v in linha[:4])
            caixas.append(
                [x / tamanho[0], y / tamanho[1], w / tamanho[0], h / tamanho[1]]
            )
            notas.append(float(linha[14]))
    return _sem_repetidos(caixas, notas)


def _sem_repetidos(caixas, notas):
    rostos = []
    for i in sorted(range(len(caixas)), key=lambda i: -notas[i]):
        x, y, w, h = caixas[i]
        x0, y0 = max(0.0, x), max(0.0, y)
        x1, y1 = min(1.0, x + w), min(1.0, y + h)
        if x1 <= x0 or y1 <= y0:
            continue
        novo = [x0, y0, x1 - x0, y1 - y0]
        if any(_comum(novo, outro) > SOBREPOSICAO for outro in rostos):
            continue
        rostos.append(novo)
        if len(rostos) == ROSTOS_MAXIMOS:
            break
    # De cima para baixo e da esquerda para a direita, para a numeração.
    rostos.sort(key=lambda r: (round(r[1], 1), r[0]))
    return [[round(v, 5) for v in rosto] for rosto in rostos]


def _comum(a, b):
    """Área em comum dividida pela área das duas juntas."""
    largura = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    altura = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if largura <= 0 or altura <= 0:
        return 0.0
    comum = largura * altura
    return comum / (a[2] * a[3] + b[2] * b[3] - comum)


def main():
    limitar()
    json.dump(procurar(sys.stdin.buffer.read()), sys.stdout)


if __name__ == "__main__":
    main()
