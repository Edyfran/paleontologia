"""Mudança add-base-django: configuração por ambiente, contas e migrações."""

import json

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser
from django.core.management import call_command
from django.db.migrations.loader import MigrationLoader


@pytest.mark.parametrize(
    "variavel",
    [
        # Cenário "Falta a chave secreta"
        "DJANGO_SECRET_KEY",
        # Cenário "Falta a senha do banco"
        "POSTGRES_PASSWORD",
    ],
)
def test_configuracao_por_ambiente_falta_variavel_obrigatoria(iniciar_portal, variavel):
    """Configuração por ambiente: "Falta a chave secreta" e "Falta a senha do banco"."""
    completo = iniciar_portal()
    assert completo.returncode == 0, completo.stderr

    incompleto = iniciar_portal(sem=(variavel,))

    assert incompleto.returncode != 0, f"o portal iniciou sem {variavel}"
    assert variavel in incompleto.stdout + incompleto.stderr


LER_CONFIGURACAO = """
import json
from django.conf import settings
banco = settings.DATABASES["default"]
print(json.dumps({
    "debug": settings.DEBUG,
    "hosts": list(settings.ALLOWED_HOSTS),
    "origens": list(settings.CSRF_TRUSTED_ORIGINS),
    "motor": banco["ENGINE"],
    "banco": [banco["NAME"], banco["USER"], banco["HOST"], str(banco["PORT"])],
}))
"""


def configuracao(iniciar_portal, sem=(), **troca):
    processo = iniciar_portal(LER_CONFIGURACAO, sem=sem, **troca)
    assert processo.returncode == 0, processo.stderr
    return json.loads(processo.stdout.splitlines()[-1])


def test_configuracao_por_ambiente_modo_de_depuracao(iniciar_portal):
    """Requisito "Configuração por ambiente", cenário "Modo de depuração"."""
    assert configuracao(iniciar_portal, sem=("DJANGO_DEBUG",))["debug"] is False


@pytest.mark.parametrize(
    "valor, ligado",
    [("1", True), ("0", False), ("", False), ("true", False), ("False", False)],
)
def test_configuracao_por_ambiente_so_1_liga_a_depuracao(iniciar_portal, valor, ligado):
    """Configuração por ambiente, "Modo de depuração" (design: só `1` liga)."""
    assert configuracao(iniciar_portal, DJANGO_DEBUG=valor)["debug"] is ligado


def test_configuracao_por_ambiente_enderecos_e_banco_vem_das_variaveis(iniciar_portal):
    """Configuração por ambiente: segredos e endereços vêm das variáveis (design)."""
    lido = configuracao(
        iniciar_portal,
        DJANGO_ALLOWED_HOSTS="um.example,dois.example",
        DJANGO_CSRF_TRUSTED_ORIGINS="https://um.example,https://dois.example",
        POSTGRES_DB="base_x",
        POSTGRES_USER="usuario_x",
        POSTGRES_HOST="host.example",
        POSTGRES_PORT="6543",
    )

    assert lido["hosts"] == ["um.example", "dois.example"]
    assert lido["origens"] == ["https://um.example", "https://dois.example"]
    assert lido["motor"] == "django.db.backends.postgresql"
    assert lido["banco"] == ["base_x", "usuario_x", "host.example", "6543"]


def test_configuracao_por_ambiente_host_e_porta_padrao_do_banco(iniciar_portal):
    """Requisito "Configuração por ambiente" (design: host `banco` e porta `5432`)."""
    lido = configuracao(iniciar_portal, sem=("POSTGRES_HOST", "POSTGRES_PORT"))

    assert lido["banco"][2:] == ["banco", "5432"]


@pytest.mark.django_db
def test_nenhuma_conta_pronta_banco_novo():
    """Requisito "Nenhuma conta pronta", cenário "Banco novo"."""
    # O banco de teste é criado vazio e recebe todas as migrações.
    assert get_user_model().objects.count() == 0


def test_usuario_proprio_do_portal_modelo_ativo():
    """Requisito "Usuário próprio do portal", cenário "Modelo ativo"."""
    assert settings.AUTH_USER_MODEL == "contas.Usuario"
    assert get_user_model()._meta.label == "contas.Usuario"
    assert issubclass(get_user_model(), AbstractUser)


@pytest.mark.django_db
def test_usuario_proprio_do_portal_migracoes_em_dia():
    """Requisito "Usuário próprio do portal", cenário "Migrações em dia"."""
    # O usuário próprio tem de nascer na primeira migração do app.
    carregador = MigrationLoader(None)
    iniciais = [
        migracao
        for (app, _), migracao in carregador.disk_migrations.items()
        if app == "contas" and migracao.initial
    ]
    assert any(
        getattr(operacao, "name", "") == "Usuario"
        for migracao in iniciais
        for operacao in migracao.operations
    ), "contas.Usuario não está na migração inicial"

    # Sai com erro se alguma mudança de modelo não tiver migração.
    call_command("makemigrations", check=True, dry_run=True, verbosity=1)
