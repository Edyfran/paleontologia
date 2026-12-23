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
from urllib.parse import parse_qs, urlsplit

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


# Apoio aos testes de login, papéis e aprovação. Os módulos do código novo são
# importados dentro das funções, para os testes da base rodarem sem eles.

SECOES = (
    "artesaos",
    "turismo",
    "dinotour",
    "reflorestamento",
    "educacao",
    "biblioteca-3d",
)


def senha_nova():
    return secrets.token_urlsafe(18)


def secao(slug):
    from contas.models import Secao

    return Secao.objects.get(slug=slug)


def vincular(usuario, papel, slug):
    from contas.models import Vinculo

    return Vinculo.objects.create(usuario=usuario, papel=papel, secao=secao(slug))


def criar_pessoa(nome, *vinculos, senha=None, portal=False, **campos):
    """Cria um usuário e os vínculos dados como pares (papel, slug da seção)."""
    from django.contrib.auth import get_user_model

    criar = get_user_model().objects.create_user
    usuario = criar(
        username=f"{nome}-{secrets.token_hex(4)}",
        password=senha or senha_nova(),
        is_superuser=portal,
        **campos,
    )
    for papel, slug in vinculos:
        vincular(usuario, papel, slug)
    return usuario


# Nome do personagem -> (vínculos, outros campos).
PERSONAGENS = {
    "portal": ((), {"portal": True}),
    "artesao": ((("artesao", "artesaos"),), {}),
    "outro_artesao": ((("artesao", "artesaos"),), {}),
    "guia": ((("guia", "turismo"),), {}),
    "artesao_guia": ((("artesao", "artesaos"), ("guia", "turismo")), {}),
    "sem_papel": ((), {}),
    "com_modelos_3d": ((), {"pode_modelos_3d": True}),
    "com_infografico": ((), {"pode_infografico": True}),
    **{f"adm_{slug}": ((("administrador", slug),), {}) for slug in SECOES},
}


def personagem(nome, **extra):
    vinculos, campos = PERSONAGENS[nome]
    return criar_pessoa(nome, *vinculos, **campos, **extra)


def vinculo_de(usuario, slug, **filtros):
    from contas.models import Vinculo

    return Vinculo.objects.get(usuario=usuario, secao__slug=slug, **filtros)


def perfil_de(vinculo, **valores):
    """Perfil do vínculo (criado aqui, se o portal ainda não o tiver criado)."""
    from contas.models import Perfil

    perfil, _ = Perfil.objects.get_or_create(vinculo=vinculo)
    if valores:
        Perfil.objects.filter(pk=perfil.pk).update(**valores)
        perfil.refresh_from_db()
    return perfil


def perfil_publicado(vinculo):
    """O que está aprovado no perfil: (nome_publico, apresentacao)."""
    from contas.models import Perfil

    perfil = Perfil.objects.filter(vinculo=vinculo).first()
    return (perfil.nome_publico, perfil.apresentacao) if perfil else ("", "")


ANTES = {"nome_publico": "Nome aprovado", "apresentacao": "Texto aprovado"}
DEPOIS = {"nome_publico": "Nome proposto", "apresentacao": "Texto proposto"}


def enviar_perfil(usuario, slug="artesaos", dados=None):
    """Envio pendente do perfil, sobre um perfil que já tem dados aprovados."""
    from aprovacao import servicos

    vinculo = vinculo_de(usuario, slug, papel__in=("artesao", "guia"))
    perfil = perfil_de(vinculo, **ANTES)
    return servicos.enviar(usuario, perfil, vinculo.secao, dict(dados or DEPOIS))


def retrato():
    """Tudo o que o painel pode alterar, para conferir que nada mudou."""
    from django.apps import apps
    from django.contrib.auth import get_user_model

    Perfil, Vinculo = (apps.get_model("contas", n) for n in ("Perfil", "Vinculo"))
    Envio = apps.get_model("aprovacao", "Envio")

    def linhas(modelo, *sem):
        campos = [c.attname for c in modelo._meta.fields if c.attname not in sem]
        return list(modelo.objects.order_by("pk").values_list(*campos))

    return {
        "usuarios": linhas(get_user_model(), "last_login"),
        "vinculos": linhas(Vinculo),
        "perfis": linhas(Perfil),
        "envios": linhas(Envio),
    }


def caminho_do_redirecionamento(resposta):
    assert resposta.status_code == 302, resposta.status_code
    return urlsplit(resposta["Location"]).path


def pede_login(resposta, endereco):
    """Confere o redirecionamento para /entrar/?next=<endereço>."""
    assert caminho_do_redirecionamento(resposta) == "/entrar/"
    destino = parse_qs(urlsplit(resposta["Location"]).query)
    assert destino.get("next") == [endereco]


@pytest.fixture
def senhas_rapidas(settings):
    """Só para os testes não gastarem tempo calculando senha."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


# Apoio aos testes com várias conexões. Eles esvaziam o banco no fim, inclusive as
# seções criadas por migração: `serialized_rollback` as devolve a cada um deles.

VARIAS_CONEXOES = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def em_paralelo(funcao, argumentos, trabalhadores):
    """Roda a função em várias threads, cada uma com a sua conexão ao banco."""
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    def uma(argumento):
        try:
            return funcao(argumento)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=trabalhadores) as grupo:
        return list(grupo.map(uma, argumentos))


def com_a_linha_presa(alterar, acao):
    """Prende uma linha por outra conexão, inicia a ação e só então grava.

    `alterar` recebe o cursor da outra conexão. A ação precisa esperar a trava e
    conferir o que ficou gravado. Devolve a exceção levantada, ou None.
    """
    import threading

    from django.db import connection, connections

    erros = []

    def rodar():
        try:
            acao()
        except Exception as erro:
            erros.append(erro)
        finally:
            connections.close_all()

    outra = connection.copy()
    linha = threading.Thread(target=rodar)
    try:
        outra.set_autocommit(False)
        with outra.cursor() as cursor:
            alterar(cursor)
        linha.start()
        linha.join(timeout=0.5)
        outra.commit()
        linha.join(timeout=20)
    finally:
        outra.close()
    assert not linha.is_alive(), "a ação não terminou"
    return erros[0] if erros else None
