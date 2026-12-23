"""Mudança add-portal-de-teste: publicação descartável no Render."""

import json
import re

import pytest
import yaml
from conftest import RAIZ
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import connection

SO_DE_TESTE = ("PORTAL_RENDER", "PORTAL_DESCARTAVEL")


def ler(nome):
    return (RAIZ / nome).read_text(encoding="utf-8")


@pytest.fixture
def render():
    return yaml.safe_load(ler("render.yaml"))


def variaveis(render):
    return {v["key"]: v for v in render["services"][0]["envVars"]}


def test_publicacao_separada_descricao_do_servico(render):
    """Publicação de teste separada, cenário "Descrição do serviço"."""
    [servico], [banco] = render["services"], render["databases"]

    assert (servico["type"], servico["runtime"]) == ("web", "docker")
    assert servico["plan"] == banco["plan"] == "free"
    assert servico["branch"] == "portal-django"
    assert servico["region"] == banco["region"]
    assert "docker/render.sh" in servico["dockerCommand"]
    # Lista vazia: só os serviços do próprio Render alcançam o banco.
    assert banco["ipAllowList"] == []


def test_publicacao_separada_sem_segredos(render):
    """Publicação de teste separada, cenário "Sem segredos"."""
    lidas = variaveis(render)
    [banco] = render["databases"]

    assert lidas["DJANGO_SECRET_KEY"] == {
        "key": "DJANGO_SECRET_KEY",
        "generateValue": True,
    }
    for nome, propriedade in {
        "POSTGRES_DB": "database",
        "POSTGRES_USER": "user",
        "POSTGRES_PASSWORD": "password",
        "POSTGRES_HOST": "host",
        "POSTGRES_PORT": "port",
    }.items():
        assert lidas[nome] == {
            "key": nome,
            "fromDatabase": {"name": banco["name"], "property": propriedade},
        }
    escritas = {nome for nome, v in lidas.items() if "value" in v}
    assert escritas == {"PORTAL_EXEMPLOS", *SO_DE_TESTE}


def test_publicacao_separada_servidor_definitivo():
    """Publicação de teste separada, cenário "Servidor definitivo"."""
    for nome in ("compose.yaml", "Dockerfile", "docker/entrada.sh"):
        texto = ler(nome)
        for variavel in SO_DE_TESTE:
            assert variavel not in texto, f"{nome} cita {variavel}"
        assert "render.sh" not in texto
    assert 'CMD ["sh", "docker/entrada.sh"]' in ler("Dockerfile")


PEDIR_ESTATICO = """
import json, pathlib, tempfile
from django.conf import settings
from django.test import Client
with tempfile.TemporaryDirectory() as pasta:
    settings.STATIC_ROOT = pasta
    pathlib.Path(pasta, "prova.css").write_text("a{}")
    resposta = Client().get("/static/prova.css")
    corpo = b"".join(resposta) if resposta.streaming else b""
print(json.dumps([resposta.status_code, corpo.decode()]))
"""


@pytest.mark.parametrize(
    "troca, esperado",
    [
        # Cenário "Ligado"
        ({"PORTAL_RENDER": "1"}, [200, "a{}"]),
        # Cenário "Desligado"
        ({}, [404, ""]),
    ],
)
def test_estaticos_sem_nginx(iniciar_portal, troca, esperado):
    """Estáticos sem Nginx, cenários "Ligado" e "Desligado"."""
    processo = iniciar_portal(PEDIR_ESTATICO, **troca)

    assert processo.returncode == 0, processo.stderr
    assert json.loads(processo.stdout.splitlines()[-1]) == esperado


PEDIR_PROTECAO = """
import json
from django.conf import settings
from django.test import Client
MB = 1024 * 1024
def enviar(endereco, tamanho):
    resposta = Client().generic("POST", endereco, b"x", CONTENT_LENGTH=str(tamanho))
    return resposta.status_code
print(json.dumps({
    "fora": [enviar("/entrar/", 2 * MB) == 413, enviar("/en/", MB) == 413],
    "painel": [enviar("/painel/", n * MB) == 413 for n in (111, 109)],
    "robos": Client().get("/en/").headers.get("X-Robots-Tag"),
    "cookies": [settings.SESSION_COOKIE_SECURE, settings.CSRF_COOKIE_SECURE],
}))
"""


@pytest.mark.parametrize(
    "troca, esperado",
    [
        # Cenários "Corpo grande fora do painel", "Envio grande no painel" e
        # "Buscadores e cookies"
        (
            {"PORTAL_RENDER": "1"},
            {
                "fora": [True, False],
                "painel": [True, False],
                "robos": "noindex",
                "cookies": [True, True],
            },
        ),
        # Cenário "Servidor definitivo sem mudança"
        (
            {},
            {
                "fora": [False, False],
                "painel": [False, False],
                "robos": None,
                "cookies": [False, False],
            },
        ),
    ],
)
def test_protecao_sem_nginx(iniciar_portal, troca, esperado):
    """Proteção sem Nginx, todos os cenários."""
    processo = iniciar_portal(PEDIR_PROTECAO, **troca)

    assert processo.returncode == 0, processo.stderr
    assert json.loads(processo.stdout.splitlines()[-1]) == esperado


def test_recomeco_subida_na_ordem():
    """Recomeço a cada subida, cenário "Subida": ordem dos passos."""
    linhas = [
        linha
        for linha in ler("docker/render.sh").splitlines()
        if not linha.lstrip().startswith("#")
    ]
    passos = re.findall(
        r"recomecar_do_zero|migrate|carregar_\w+|exec gunicorn",
        "\n".join(linhas),
    )
    assert passos == [
        "recomecar_do_zero",
        "migrate",
        "carregar_realizadores",
        "carregar_exemplos",
        "exec gunicorn",
    ]


@pytest.mark.django_db
def test_recomeco_apaga_o_banco_inteiro(settings):
    """Recomeço a cada subida, cenário "Subida": o banco fica vazio."""
    settings.DESCARTAVEL = True
    get_user_model().objects.create(username="alguem")

    call_command("recomecar_do_zero")

    assert connection.introspection.table_names() == []


@pytest.mark.django_db
def test_recomeco_recusa_portal_que_nao_e_descartavel(settings):
    """Recomeço a cada subida, cenário "Portal que não é descartável"."""
    settings.DESCARTAVEL = False
    settings.EXEMPLOS = True
    get_user_model().objects.create(username="alguem")

    with pytest.raises(CommandError, match="PORTAL_DESCARTAVEL"):
        call_command("recomecar_do_zero")

    assert get_user_model().objects.filter(username="alguem").exists()


@pytest.mark.parametrize("valor, ligado", [("1", True), ("", False), ("true", False)])
def test_recomeco_so_1_torna_descartavel(iniciar_portal, valor, ligado):
    """Recomeço a cada subida, "Portal que não é descartável" (só `1` liga)."""
    processo = iniciar_portal(
        "from django.conf import settings\nprint(settings.DESCARTAVEL)",
        PORTAL_DESCARTAVEL=valor,
    )
    assert processo.stdout.strip() == str(ligado), processo.stderr
