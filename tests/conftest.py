"""Preparação comum dos testes.

O banco vem das variáveis POSTGRES_* do ambiente (máquina local ou GitHub
Actions). Nenhuma senha ou chave fica escrita aqui.
"""

import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

# A chave dos testes é sorteada a cada execução, se o ambiente não trouxer uma.
os.environ.setdefault("DJANGO_SECRET_KEY", secrets.token_urlsafe(50))
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,testserver")
os.environ.setdefault("DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost")


def _ambiente(sem=(), **troca):
    """Ambiente controlado para um processo novo do portal."""
    ambiente = {
        chave: os.environ[chave]
        for chave in ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT")
        if chave in os.environ
    }
    ambiente.update(
        {
            chave: valor
            for chave, valor in os.environ.items()
            if chave.startswith(("POSTGRES_", "DJANGO_"))
        }
    )
    ambiente["DJANGO_SETTINGS_MODULE"] = "config.settings"
    ambiente["DJANGO_ALLOWED_HOSTS"] = "localhost,testserver"
    ambiente.pop("DJANGO_DEBUG", None)
    ambiente.update(troca)
    for chave in sem:
        ambiente.pop(chave, None)
    return ambiente


@pytest.fixture
def iniciar_portal():
    """Inicia o Django em um processo novo e roda o código dado depois disso."""

    def rodar(codigo="", sem=(), **troca):
        return subprocess.run(
            [sys.executable, "-c", "import django\ndjango.setup()\n" + codigo],
            check=False,
            cwd=RAIZ,
            env=_ambiente(sem=sem, **troca),
            capture_output=True,
            text=True,
            timeout=60,
        )

    return rodar


@pytest.fixture
def porta_fechada():
    """Porta local em que nada escuta (reservada e sem listen durante o teste)."""
    with socket.socket() as reserva:
        reserva.bind(("127.0.0.1", 0))
        yield str(reserva.getsockname()[1])
