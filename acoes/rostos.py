"""Chama a detecção de rostos em outro processo."""

import json
import subprocess
import sys
import threading

from django.core.exceptions import ValidationError

from . import detectar

SEGUNDOS = 15

# Uma detecção por vez em cada processo do portal, para não somar memória.
VEZ = threading.Lock()
ESPERA = 20

OCUPADO = "O servidor está ocupado com outras fotos. Tente de novo em um minuto."
FALHOU = "Não deu para procurar rostos nesta foto. Tente de novo."


def procurar(jpeg):
    """Lista de [x, y, largura, altura] em frações, ou `ValidationError`."""
    if not VEZ.acquire(timeout=ESPERA):
        raise ValidationError(OCUPADO)
    try:
        resultado = subprocess.run(
            [sys.executable, "-I", detectar.__file__],
            input=jpeg,
            capture_output=True,
            timeout=SEGUNDOS,
            check=False,
            # As senhas do portal não passam para este processo.
            env={"OPENBLAS_NUM_THREADS": "1"},
        )
    except (subprocess.TimeoutExpired, OSError):
        raise ValidationError(FALHOU) from None
    finally:
        VEZ.release()
    if resultado.returncode:
        raise ValidationError(FALHOU)
    try:
        return json.loads(resultado.stdout)
    except ValueError:
        raise ValidationError(FALHOU) from None
