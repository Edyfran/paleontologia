"""Mudança add-login-permissoes: requisito "Entrada no painel" e senha provisória."""

import re
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit

import pytest
from conftest import (
    caminho_do_redirecionamento,
    criar_pessoa,
    enviar_perfil,
    pede_login,
    personagem,
    retrato,
    senha_nova,
    vinculo_de,
)
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

PESSOAS = "/painel/pessoas/"
APROVACOES = "/painel/aprovacoes/"


class Pagina(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.textos = set()
        self._ignorar = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(urlsplit(dict(attrs).get("href") or "").path)
        if tag in ("script", "style"):
            self._ignorar += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._ignorar -= 1

    def handle_data(self, dados):
        if not self._ignorar and dados.strip():
            self.textos.add(" ".join(dados.split()))


def entrar(client, username, senha, endereco="/entrar/", **extra):
    return client.post(endereco, {"username": username, "password": senha, **extra})


def quem_entrou(client):
    return client.session.get("_auth_user_id")


def test_entrada_credenciais_corretas(client):
    """Entrada no painel, cenário "Credenciais corretas": entra no painel."""
    senha = senha_nova()
    usuario = personagem("artesao", senha=senha)
    assert client.get("/entrar/").status_code == 200

    resposta = entrar(client, usuario.username, senha)

    assert caminho_do_redirecionamento(resposta).startswith("/painel/")
    assert quem_entrou(client) == str(usuario.pk)
    assert client.get("/painel/").status_code == 200


@pytest.mark.parametrize(
    "nome, pessoas, aprovacoes, perfis",
    [
        ("portal", True, True, ()),
        ("adm_artesaos", True, True, ()),
        ("adm_turismo", True, True, ()),
        ("artesao", False, False, ("artesaos",)),
        ("guia", False, False, ("turismo",)),
        ("artesao_guia", False, False, ("artesaos", "turismo")),
        ("sem_papel", False, False, ()),
    ],
)
def test_entrada_credenciais_corretas_ve_so_o_que_pode(
    client, nome, pessoas, aprovacoes, perfis
):
    """Entrada no painel, "Credenciais corretas": só os atalhos do papel."""
    outro = personagem("outro_artesao")
    usuario = personagem(nome)
    client.force_login(usuario)

    resposta = client.get("/painel/")

    assert resposta.status_code == 200
    links = Pagina(resposta.content.decode()).links
    assert (PESSOAS in links) is pessoas
    assert (APROVACOES in links) is aprovacoes
    proprios = {f"/painel/perfil/{vinculo_de(usuario, s).pk}/" for s in perfis}
    assert {e for e in links if e.startswith("/painel/perfil/")} == proprios
    assert f"/painel/perfil/{vinculo_de(outro, 'artesaos').pk}/" not in links
    assert not [e for e in links if e.endswith("/permissoes/") and nome != "portal"]


@pytest.mark.parametrize(
    "nome",
    [
        "portal",
        "adm_artesaos",
        "adm_turismo",
        "adm_dinotour",
        "adm_reflorestamento",
        "adm_biblioteca-3d",
        "artesao",
        "guia",
        "com_infografico",
        "com_modelos_3d",
        "sem_papel",
    ],
)
def test_inicio_tem_um_botao_para_cada_item_do_menu(client, nome):
    """Entrada no painel, "Início do painel": o mesmo que o menu, nem mais nem menos."""
    client.force_login(personagem(nome))

    pagina = client.get("/painel/").content.decode()

    menu = re.search(r"<nav\b.*?</nav>", pagina, re.DOTALL)[0]
    conteudo = re.search(r"<main\b.*?</main>", pagina, re.DOTALL)[0]
    botoes = set(Pagina(conteudo).links)
    do_menu = set(Pagina(menu).links) - {"/painel/"}
    # Os dois são atalhos para telas que se abrem a partir de Pessoas.
    assert botoes - {"/painel/pessoas/nova/", "/painel/pessoas/papel/"} == do_menu


@pytest.mark.parametrize("caso", ["senha_errada", "usuario_inexistente", "inativo"])
def test_entrada_senha_errada(client, caso):
    """Entrada no painel, cenário "Senha errada" (e usuário inativo)."""
    senha = senha_nova()
    usuario = personagem("artesao", senha=senha, is_active=caso != "inativo")
    username = "ninguem" if caso == "usuario_inexistente" else usuario.username
    informada = senha_nova() if caso == "senha_errada" else senha
    antes = Pagina(client.get("/entrar/").content.decode())

    resposta = entrar(client, username, informada)

    assert resposta.status_code == 200
    assert quem_entrou(client) is None
    depois = Pagina(resposta.content.decode())
    assert depois.textos - antes.textos, "não há mensagem de erro"


ENDERECOS_DO_PAINEL = [
    "/painel/",
    "/painel/senha/",
    "/painel/pessoas/",
    "/painel/pessoas/nova/",
    "/painel/pessoas/papel/",
    "/painel/pessoas/{usuario}/permissoes/",
    "/painel/perfil/{vinculo}/",
    "/painel/aprovacoes/",
]
SO_POST = [
    "/painel/vinculos/{vinculo}/remover/",
    "/painel/aprovacoes/{envio}/aprovar/",
    "/painel/aprovacoes/{envio}/recusar/",
]


def montar(modelo):
    usuario = personagem("artesao")
    envio = enviar_perfil(usuario)
    return modelo.format(
        usuario=usuario.pk,
        vinculo=vinculo_de(usuario, "artesaos").pk,
        envio=envio.pk,
    )


@pytest.mark.parametrize("modelo", ENDERECOS_DO_PAINEL)
def test_entrada_painel_sem_login(client, modelo):
    """Entrada no painel, cenário "Painel sem login": GET."""
    endereco = montar(modelo)

    pede_login(client.get(endereco), endereco)


@pytest.mark.parametrize("modelo", ENDERECOS_DO_PAINEL + SO_POST)
def test_entrada_painel_sem_login_por_post(client, modelo):
    """Entrada no painel, "Painel sem login": POST direto não muda nada."""
    endereco = montar(modelo)
    antes = retrato()
    dados = {
        "username": "intruso",
        "first_name": "A",
        "last_name": "B",
        "senha": senha_nova(),
        "papel": "administrador",
        "secao": "turismo",
        "nome_publico": "x",
        "apresentacao": "y",
    }

    pede_login(client.post(endereco, dados), endereco)
    assert retrato() == antes


@pytest.mark.parametrize("modelo", SO_POST)
def test_entrada_painel_sem_login_get_em_acao(client, modelo):
    """Entrada no painel, "Painel sem login": GET em endereço só de POST."""
    endereco = montar(modelo)
    antes = retrato()

    resposta = client.get(endereco)

    if resposta.status_code != 405:
        pede_login(resposta, endereco)
    assert retrato() == antes


@pytest.mark.parametrize(
    "destino",
    [
        "https://fora.example/painel/",
        "//fora.example/",
        "/\\fora.example/",
        "javascript:alert(1)",
    ],
)
@pytest.mark.parametrize("onde", ["endereco", "formulario"])
def test_entrada_next_externo_nao_redireciona_para_fora(client, destino, onde):
    """Entrada no painel, "Credenciais corretas": `next` externo é ignorado."""
    senha = senha_nova()
    usuario = personagem("artesao", senha=senha)
    if onde == "endereco":
        resposta = entrar(
            client,
            usuario.username,
            senha,
            endereco="/entrar/?" + urlencode({"next": destino}),
        )
    else:
        resposta = entrar(client, usuario.username, senha, next=destino)

    assert caminho_do_redirecionamento(resposta).startswith("/painel/")
    assert urlsplit(resposta["Location"]).netloc in ("", "testserver")


def test_entrada_volta_para_o_endereco_pedido(client):
    """Entrada no painel, "Painel sem login": depois de entrar, segue o `next`."""
    senha = senha_nova()
    usuario = personagem("adm_turismo", senha=senha)

    resposta = entrar(
        client, usuario.username, senha, endereco=f"/entrar/?next={APROVACOES}"
    )

    assert caminho_do_redirecionamento(resposta) == APROVACOES


def test_entrada_sair_por_post(client):
    """Entrada no painel (design: `/sair/` encerra a sessão por POST)."""
    client.force_login(personagem("artesao"))

    resposta = client.post("/sair/")

    assert resposta.status_code < 400
    assert quem_entrou(client) is None
    assert caminho_do_redirecionamento(client.get("/painel/")) == "/entrar/"


def test_entrada_sair_por_get_nao_faz_nada(client):
    """Entrada no painel (design: saída só por POST)."""
    usuario = personagem("artesao")
    client.force_login(usuario)

    resposta = client.get("/sair/")

    assert resposta.status_code == 405
    assert quem_entrou(client) == str(usuario.pk)


def test_entrada_usuario_desativado_perde_o_acesso(client):
    """Entrada no painel: quem é desativado não continua com a sessão aberta."""
    usuario = personagem("adm_turismo")
    client.force_login(usuario)
    assert client.get(PESSOAS).status_code == 200

    get_user_model().objects.filter(pk=usuario.pk).update(is_active=False)

    pede_login(client.get(PESSOAS), PESSOAS)


# Senha provisória (design: `deve_trocar_senha`)


@pytest.mark.parametrize(
    "modelo",
    [
        "/painel/",
        "/painel/pessoas/",
        "/painel/pessoas/nova/",
        "/painel/aprovacoes/",
        "/painel/perfil/{vinculo}/",
    ],
)
def test_senha_provisoria_obriga_a_troca(client, modelo):
    """Cadastro pelo administrador: senha provisória bloqueia o resto do painel."""
    usuario = criar_pessoa(
        "novo",
        ("artesao", "artesaos"),
        ("administrador", "turismo"),
        deve_trocar_senha=True,
    )
    client.force_login(usuario)
    endereco = modelo.format(vinculo=vinculo_de(usuario, "artesaos").pk)

    assert caminho_do_redirecionamento(client.get(endereco)) == "/painel/senha/"
    assert client.get("/painel/senha/").status_code == 200


@pytest.mark.parametrize(
    "modelo, dados",
    [
        ("/painel/perfil/{vinculo}/", {"nome_publico": "x", "apresentacao": "y"}),
        ("/painel/aprovacoes/{envio}/aprovar/", {}),
        (
            "/painel/pessoas/nova/",
            {
                "username": "criado-antes-da-troca",
                "first_name": "A",
                "last_name": "B",
                "senha": "Provisoria-9f3k2-longa",
                "papel": "guia",
                "secao": "turismo",
            },
        ),
    ],
)
def test_senha_provisoria_nao_deixa_agir(client, modelo, dados):
    """Cadastro pelo administrador: antes da troca, nenhum POST é executado."""
    usuario = criar_pessoa(
        "novo",
        ("artesao", "artesaos"),
        ("administrador", "turismo"),
        deve_trocar_senha=True,
    )
    envio = enviar_perfil(personagem("guia"), "turismo")
    client.force_login(usuario)
    endereco = modelo.format(vinculo=vinculo_de(usuario, "artesaos").pk, envio=envio.pk)
    antes = retrato()

    resposta = client.post(endereco, dados)

    assert resposta.status_code in (302, 403)
    assert retrato() == antes


def trocar_senha(client, antiga, nova, repetida=None):
    return client.post(
        "/painel/senha/",
        {
            "old_password": antiga,
            "new_password1": nova,
            "new_password2": repetida or nova,
        },
    )


def test_senha_provisoria_troca_libera_o_painel(client):
    """Cadastro pelo administrador: trocada a senha, o painel abre."""
    antiga, nova = senha_nova(), senha_nova()
    usuario = personagem("artesao", senha=antiga, deve_trocar_senha=True)
    entrar(client, usuario.username, antiga)

    resposta = trocar_senha(client, antiga, nova)

    assert resposta.status_code < 400
    usuario.refresh_from_db()
    assert usuario.deve_trocar_senha is False
    assert usuario.check_password(nova)
    outro = Client()
    entrar(outro, usuario.username, nova)
    assert outro.get("/painel/").status_code == 200


@pytest.mark.parametrize("caso", ["antiga_errada", "diferentes", "nova_fraca", "igual"])
def test_senha_provisoria_troca_invalida(client, caso):
    """Cadastro pelo administrador: formulário inválido não troca nem libera."""
    antiga, nova = senha_nova(), senha_nova()
    usuario = personagem("artesao", senha=antiga, deve_trocar_senha=True)
    client.force_login(usuario)

    resposta = trocar_senha(
        client,
        senha_nova() if caso == "antiga_errada" else antiga,
        {"nova_fraca": "123", "igual": antiga}.get(caso, nova),
        senha_nova() if caso == "diferentes" else None,
    )

    assert resposta.status_code == 200
    usuario.refresh_from_db()
    assert usuario.deve_trocar_senha is True
    assert usuario.check_password(antiga)


def test_administrador_do_portal_nasce_pelo_createsuperuser(client, monkeypatch):
    """Entrada no painel (design: o primeiro administrador é o `createsuperuser`)."""
    senha = senha_nova()
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", senha)
    call_command(
        "createsuperuser",
        interactive=False,
        username="primeiro",
        email="primeiro@example.com",
        verbosity=0,
    )

    usuario = get_user_model().objects.get(username="primeiro")
    assert usuario.is_superuser
    assert usuario.deve_trocar_senha is False
    entrar(client, "primeiro", senha)
    assert client.get(PESSOAS).status_code == 200
    # O admin do Django não é registrado.
    assert client.get("/admin/").status_code == 404


def test_entrada_pede_login_depois_de_sair(client):
    """Entrada no painel, "Painel sem login": quem saiu volta a ser visitante."""
    client.force_login(personagem("portal"))
    client.post("/sair/")

    pede_login(client.get(PESSOAS), PESSOAS)
