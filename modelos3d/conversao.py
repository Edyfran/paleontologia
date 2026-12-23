"""Chama o conversor em outro processo, um de cada vez no servidor inteiro."""

import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection

from . import converter

BYTES_MAXIMOS = 100 * 1024 * 1024
SEGUNDOS = 40
ESPERA = 15
# Número da trava no banco. Só a conversão de modelos usa.
TRAVA = 0x6D6F64656C6F

OCUPADO = "O servidor está ocupado com outro modelo. Tente de novo em um minuto."
INVALIDO = "Não deu para ler este arquivo. Envie um modelo STL, binário ou em texto."
FALHOU = "Não deu para gerar a versão leve deste modelo. Nada foi gravado."


@contextmanager
def _vez():
    """A trava é da sessão do banco, fora de transação. Sempre é solta."""
    prazo = time.monotonic() + ESPERA
    with connection.cursor() as cursor:
        while True:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [TRAVA])
            if cursor.fetchone()[0]:
                break
            if time.monotonic() >= prazo:
                raise ValidationError(OCUPADO)
            time.sleep(0.2)
        try:
            yield
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [TRAVA])


def _temporario():
    return tempfile.NamedTemporaryFile(dir=settings.FILE_UPLOAD_TEMP_DIR)


def _rodar(original, leve):
    try:
        resultado = subprocess.run(
            [sys.executable, "-I", converter.__file__, original, leve],
            capture_output=True,
            timeout=SEGUNDOS,
            check=False,
            # As senhas do portal não passam para este processo.
            env={"OPENBLAS_NUM_THREADS": "1"},
        )
    except subprocess.TimeoutExpired:
        raise ValidationError(FALHOU) from None
    if resultado.returncode:
        invalido = resultado.returncode == converter.INVALIDO
        raise ValidationError(INVALIDO if invalido else FALHOU)
    return int(resultado.stdout)


def gerar_leve(arquivo):
    """(bytes da versão leve, triângulos do original), ou `ValidationError`."""
    if arquivo.size > BYTES_MAXIMOS:
        raise ValidationError("O arquivo passa de 100 MB.")
    with _temporario() as copia, _temporario() as leve:
        # Arquivo grande já está no disco; o pequeno está só na memória.
        if hasattr(arquivo, "temporary_file_path"):
            original = arquivo.temporary_file_path()
        else:
            for parte in arquivo.chunks():
                copia.write(parte)
            copia.flush()
            original = copia.name
        with _vez():
            triangulos = _rodar(original, leve.name)
        return Path(leve.name).read_bytes(), triangulos
