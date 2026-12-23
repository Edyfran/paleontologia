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


def processar(arquivo):
    """Devolve os bytes de um JPEG sem metadados, ou levanta `ValidationError`.

    A imagem é aberta em outro processo: um arquivo preparado para gastar tempo
    ou memória derruba só esse processo, e não o portal.
    """
    if arquivo.size > BYTES_MAXIMOS:
        raise ValidationError("A imagem passa de 10 MB.")
    arquivo.seek(0)
    if not VEZ.acquire(timeout=ESPERA):
        raise ValidationError(OCUPADO)
    try:
        resultado = subprocess.run(
            [sys.executable, "-I", regravar.__file__],
            input=arquivo.read(),
            capture_output=True,
            timeout=SEGUNDOS,
            check=False,
            # As senhas do portal não passam para este processo.
            env={},
        )
    except subprocess.TimeoutExpired:
        raise ValidationError(INVALIDA) from None
    finally:
        VEZ.release()
    if resultado.returncode or not resultado.stdout:
        raise ValidationError(AVISOS.get(resultado.returncode, INVALIDA))
    return resultado.stdout
