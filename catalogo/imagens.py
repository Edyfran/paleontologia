"""Confere e regrava a imagem enviada. O original não é guardado."""

import subprocess
import sys
import threading

from django.core.exceptions import ValidationError

from . import regravar

BYTES_MAXIMOS = 10 * 1024 * 1024
SEGUNDOS = 8

# Uma imagem por vez em cada processo do portal, para não somar memória.
VEZ = threading.Lock()
ESPERA = 20

OCUPADO = "O servidor está ocupado com outras imagens. Tente de novo em um minuto."
INVALIDA = "Não deu para ler este arquivo. Envie uma foto em JPEG, PNG ou WebP."
AVISOS = {
    regravar.GRANDE: (
        "A imagem é grande demais. O limite é de 60 megapixels em JPEG "
        "e 25 em PNG e WebP."
    ),
    regravar.ANIMADA: "Imagem animada não é aceita.",
}

BYTES_MAXIMOS_360 = 40 * 1024 * 1024
SEGUNDOS_360 = 15
INVALIDA_360 = "Não deu para ler este arquivo. A foto 360 precisa ser um JPEG."
AVISOS_360 = {
    regravar.GRANDE: "A foto 360 é grande demais. O limite é de 80 megapixels.",
    regravar.SEM_360: (
        "A foto não tem a metadata de 360 graus (projeção equirretangular). Envie o "
        "arquivo que a câmera 360 gerou, ou mande como foto normal."
    ),
    regravar.PROPORCAO: (
        "A foto 360 precisa ter a largura igual a duas vezes a altura."
    ),
    regravar.CORTADA: "A foto 360 precisa cobrir a volta inteira, sem cortes.",
}


def processar(arquivo, *, miniatura=False):
    """Devolve os bytes de um JPEG sem metadados, ou levanta `ValidationError`.

    Com `miniatura`, devolve o par (imagem, miniatura). A imagem é aberta em outro
    processo: um arquivo preparado para gastar tempo ou memória derruba só esse
    processo, e não o portal.
    """
    if arquivo.size > BYTES_MAXIMOS:
        raise ValidationError("A imagem passa de 10 MB.")
    argumentos = ["miniatura"] if miniatura else []
    saida = _regravar(arquivo, argumentos, SEGUNDOS, AVISOS, INVALIDA)
    if not miniatura:
        return saida
    fim = 4 + int.from_bytes(saida[:4], "big")
    return saida[4:fim], saida[fim:]


def processar_360(arquivo):
    """Como `processar`, para a foto panorâmica: maior e com a metadata exigida."""
    if arquivo.size > BYTES_MAXIMOS_360:
        raise ValidationError("A foto 360 passa de 40 MB.")
    return _regravar(arquivo, ["360"], SEGUNDOS_360, AVISOS_360, INVALIDA_360)


def processar_importada(arquivo, *, e_360=False):
    """Para foto já publicada em outro lugar: sem limite de bytes nem metadata 360."""
    if e_360:
        argumentos = ["360-sem-metadata"]
        avisos = AVISOS | AVISOS_360
        return _regravar(arquivo, argumentos, SEGUNDOS_360, avisos, INVALIDA)
    return _regravar(arquivo, [], SEGUNDOS, AVISOS, INVALIDA)


def _regravar(arquivo, argumentos, segundos, avisos, invalida):
    arquivo.seek(0)
    if not VEZ.acquire(timeout=ESPERA):
        raise ValidationError(OCUPADO)
    try:
        resultado = subprocess.run(
            [sys.executable, "-I", regravar.__file__, *argumentos],
            input=arquivo.read(),
            capture_output=True,
            timeout=segundos,
            check=False,
            # As senhas do portal não passam para este processo.
            env={},
        )
    except subprocess.TimeoutExpired:
        raise ValidationError(invalida) from None
    finally:
        VEZ.release()
    if resultado.returncode or not resultado.stdout:
        raise ValidationError(avisos.get(resultado.returncode, invalida))
    return resultado.stdout
