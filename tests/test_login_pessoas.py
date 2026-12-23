"""Mudança add-login-permissoes: cadastro de pessoas, papéis e permissões avulsas.

Requisitos "Cadastro de artesão e guia pelo administrador", "Artesão e guia com
um login só" e "Administrador do portal controla tudo".
"""

import secrets

import pytest
from conftest import (
    SECOES,
    caminho_do_redirecionamento,
    criar_pessoa,
    enviar_perfil,
    pede_login,
    perfil_de,
    personagem,
    retrato,
    senha_nova,
    vinculo_de,
)
from django.contrib.auth import get_user_model
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

LISTA = "/painel/pessoas/"
NOVA = "/painel/pessoas/nova/"
PAPEL = "/painel/pessoas/papel/"


def permissoes_de(usuario):
    return f"/painel/pessoas/{usuario.pk}/permissoes/"


def remover(vinculo):
    return f"/painel/vinculos/{vinculo.pk}/remover/"


def formulario(papel="artesao", slug="artesaos", **troca):
    return {
        "username": f"pessoa-{secrets.token_hex(4)}",
        "first_name": "Nome",
        "last_name": "Sobrenome",
        "senha": senha_nova(),
        "papel": papel,
        "secao": slug,
        **troca,
    }


def vinculos(usuario):
    from contas.models import Vinculo

    return set(
        Vinculo.objects.filter(usuario=usuario).values_list("papel", "secao__slug")
    )


def usuarios():
    return get_user_model().objects


def entrar_como(client, nome):
    usuario = personagem(nome)
    client.force_login(usuario)
    return usuario


@pytest.mark.parametrize(
    "nome, papel, slug",
    [
        ("portal", "artesao", "artesaos"),
        ("portal", "guia", "turismo"),
        ("adm_artesaos", "artesao", "artesaos"),
        ("adm_turismo", "guia", "turismo"),
        *[("portal", "administrador", slug) for slug in SECOES],
    ],
)
def test_cadastro_administrador_cadastra(client, nome, papel, slug):
    """Cadastro de artesão e guia, cenário "Administrador cadastra"."""
    entrar_como(client, nome)
    dados = formulario(papel, slug)

    assert client.get(NOVA).status_code == 200
    resposta = client.post(NOVA, dados)

    assert resposta.status_code < 400
    criado = usuarios().get(username=dados["username"])
    assert (criado.first_name, criado.last_name) == ("Nome", "Sobrenome")
    assert vinculos(criado) == {(papel, slug)}
    assert criado.deve_trocar_senha is True
    assert criado.is_active
    assert not criado.is_superuser
    assert not criado.is_staff
    assert criado.check_password(dados["senha"])
    assert dados["senha"] not in criado.password

    # "a pessoa cadastrada consegue entrar com o login criado"
    dele = Client()
    entrada = dele.post(
        "/entrar/", {"username": dados["username"], "password": dados["senha"]}
    )
    assert caminho_do_redirecionamento(entrada).startswith("/painel/")
    assert dele.session.get("_auth_user_id") == str(criado.pk)
    assert caminho_do_redirecionamento(dele.get("/painel/")) == "/painel/senha/"


def test_cadastro_ignora_campos_de_privilegio(client):
    """Cadastro de artesão e guia: campos a mais não dão permissão avulsa."""
    entrar_como(client, "adm_artesaos")
    dados = formulario(
        is_superuser="on",
        is_staff="on",
        pode_modelos_3d="on",
        pode_infografico="on",
        deve_trocar_senha="",
    )

    client.post(NOVA, dados)

    criado = usuarios().get(username=dados["username"])
    assert not criado.is_superuser
    assert not criado.is_staff
    assert not criado.pode_modelos_3d
    assert not criado.pode_infografico
    assert criado.deve_trocar_senha is True


NAO_CADASTRAM = [
    "artesao",
    "guia",
    "artesao_guia",
    "sem_papel",
    "com_modelos_3d",
    "com_infografico",
]


@pytest.mark.parametrize("endereco", [LISTA, NOVA, PAPEL])
@pytest.mark.parametrize("nome", NAO_CADASTRAM)
def test_cadastro_outro_papel_nao_abre_as_telas(client, nome, endereco):
    """Cadastro de artesão e guia, "Outro papel tenta cadastrar": GET direto."""
    entrar_como(client, nome)

    assert client.get(endereco).status_code == 403


@pytest.mark.parametrize(
    "papel, slug",
    [("artesao", "artesaos"), ("guia", "turismo"), ("administrador", "artesaos")],
)
@pytest.mark.parametrize("endereco", [NOVA, PAPEL])
@pytest.mark.parametrize("nome", NAO_CADASTRAM)
def test_cadastro_outro_papel_tenta_cadastrar(client, nome, endereco, papel, slug):
    """Cadastro de artesão e guia, cenário "Outro papel tenta cadastrar"."""
    alvo = personagem("sem_papel")
    entrar_como(client, nome)
    dados = formulario(papel, slug)
    if endereco == PAPEL:
        dados = {"username": alvo.username, "papel": papel, "secao": slug}
    antes = retrato()

    resposta = client.post(endereco, dados)

    assert resposta.status_code == 403
    assert retrato() == antes


ESCALADAS = [
    # Administrador de seção tentando criar administrador.
    ("adm_artesaos", "administrador", "artesaos"),
    ("adm_turismo", "administrador", "turismo"),
    ("adm_turismo", "administrador", "educacao"),
    # Agindo em outra seção pelo campo `secao`.
    ("adm_artesaos", "guia", "turismo"),
    ("adm_turismo", "artesao", "artesaos"),
    ("adm_reflorestamento", "artesao", "artesaos"),
    ("adm_reflorestamento", "guia", "turismo"),
]


@pytest.mark.parametrize("endereco", [NOVA, PAPEL])
@pytest.mark.parametrize("nome, papel, slug", ESCALADAS)
def test_cadastro_administrador_de_secao_nao_escala(
    client, nome, papel, slug, endereco
):
    """Cadastro de artesão e guia: o limite é a própria seção, sem criar admin."""
    alvo = personagem("sem_papel")
    autor = entrar_como(client, nome)
    antes = retrato()
    if endereco == NOVA:
        dados = formulario(papel, slug)
    else:
        dados = {"username": alvo.username, "papel": papel, "secao": slug}

    resposta = client.post(endereco, dados)

    assert resposta.status_code == 403
    assert retrato() == antes

    # Nem dando o papel a si mesmo.
    if endereco == PAPEL:
        dados["username"] = autor.username
        assert client.post(endereco, dados).status_code == 403
        assert retrato() == antes


@pytest.mark.parametrize(
    "troca",
    [
        {"username": ""},
        {"senha": ""},
        {"papel": ""},
        {"secao": ""},
        # Artesão só na seção de artesãos, e guia só na de turismo.
        {"papel": "artesao", "secao": "turismo"},
        {"papel": "artesao", "secao": "educacao"},
        {"papel": "guia", "secao": "artesaos"},
        {"papel": "guia", "secao": "dinotour"},
    ],
)
def test_cadastro_formulario_invalido(client, troca):
    """Cadastro de artesão e guia: formulário inválido não cria ninguém."""
    entrar_como(client, "portal")
    antes = retrato()

    resposta = client.post(NOVA, formulario(**troca))

    assert resposta.status_code == 200
    assert retrato() == antes


@pytest.mark.parametrize("endereco", [NOVA, PAPEL])
@pytest.mark.parametrize("troca", [{"papel": "superusuario"}, {"secao": "nao-existe"}])
def test_cadastro_papel_ou_secao_desconhecidos(client, endereco, troca):
    """Cadastro de artesão e guia: valor fora da lista é recusado."""
    alvo = personagem("sem_papel")
    entrar_como(client, "portal")
    dados = formulario(**troca)
    if endereco == PAPEL:
        dados["username"] = alvo.username
    antes = retrato()

    resposta = client.post(endereco, dados)

    assert resposta.status_code in (200, 403)
    assert retrato() == antes


def test_cadastro_nome_de_usuario_repetido(client):
    """Cadastro de artesão e guia: não troca a senha de quem já existe."""
    existente = personagem("sem_papel")
    entrar_como(client, "adm_artesaos")
    antes = retrato()

    resposta = client.post(NOVA, formulario(username=existente.username))

    assert resposta.status_code == 200
    assert retrato() == antes


@pytest.mark.parametrize("nome", ["portal", "adm_turismo"])
def test_artesao_e_guia_dois_papeis(client, nome):
    """Artesão e guia com um login só, cenário "Dois papéis"."""
    senha = senha_nova()
    pessoa = personagem("artesao", senha=senha, first_name="Original")
    hash_antigo = pessoa.password
    entrar_como(client, nome)

    assert client.get(PAPEL).status_code == 200
    resposta = client.post(
        PAPEL,
        {
            "username": pessoa.username,
            "papel": "guia",
            "secao": "turismo",
            # Campos a mais não mudam a senha nem os dados.
            "senha": senha_nova(),
            "first_name": "Trocado",
        },
    )

    assert resposta.status_code < 400
    assert vinculos(pessoa) == {("artesao", "artesaos"), ("guia", "turismo")}
    pessoa.refresh_from_db()
    assert pessoa.password == hash_antigo
    assert pessoa.first_name == "Original"
    assert pessoa.deve_trocar_senha is False

    # "ela entra com o mesmo login" e edita o que é de cada papel. Portfólios e
    # roteiros são testados pela tela nas issues de catálogo e de turismo.
    dela = Client()
    dela.post("/entrar/", {"username": pessoa.username, "password": senha})
    assert dela.session.get("_auth_user_id") == str(pessoa.pk)
    for slug in ("artesaos", "turismo"):
        endereco = f"/painel/perfil/{vinculo_de(pessoa, slug).pk}/"
        assert dela.get(endereco).status_code == 200


@pytest.mark.parametrize("caso", ["usuario_inexistente", "vinculo_repetido"])
def test_outro_papel_formulario_invalido(client, caso):
    """Artesão e guia com um login só: pedido inválido não muda nada."""
    pessoa = personagem("artesao")
    entrar_como(client, "portal")
    username = "ninguem" if caso == "usuario_inexistente" else pessoa.username
    antes = retrato()

    resposta = client.post(
        PAPEL, {"username": username, "papel": "artesao", "secao": "artesaos"}
    )

    if caso == "usuario_inexistente":
        assert resposta.status_code == 200
    else:
        # O design não diz se repetir um papel é formulário inválido.
        assert resposta.status_code < 500
    assert retrato() == antes


@pytest.mark.parametrize("endereco", [NOVA, PAPEL])
def test_cadastro_por_get_nao_altera_nada(client, endereco):
    """Cadastro de artesão e guia: GET com os dados no endereço não grava."""
    alvo = personagem("sem_papel")
    entrar_como(client, "portal")
    dados = formulario("guia", "turismo")
    if endereco == PAPEL:
        dados["username"] = alvo.username
    antes = retrato()

    assert client.get(endereco, dados).status_code == 200
    assert retrato() == antes


def test_lista_de_pessoas_administrador_do_portal_ve_todos(client):
    """Administrador do portal controla tudo: a lista mostra todo mundo."""
    nomes = ["artesao", "guia", "adm_reflorestamento", "sem_papel"]
    pessoas = [personagem(n) for n in nomes]
    entrar_como(client, "portal")

    resposta = client.get(LISTA)

    assert resposta.status_code == 200
    pagina = resposta.content.decode()
    assert [p.username for p in pessoas if p.username not in pagina] == []


@pytest.mark.parametrize(
    "nome, visivel",
    [("adm_artesaos", "artesao"), ("adm_turismo", "guia")],
)
def test_lista_de_pessoas_administrador_de_secao_ve_so_a_sua(client, nome, visivel):
    """Cadastro de artesão e guia: o administrador de seção fica na sua seção."""
    pessoas = {
        n: personagem(n)
        for n in ["artesao", "guia", "adm_reflorestamento", "sem_papel"]
    }
    entrar_como(client, nome)

    resposta = client.get(LISTA)

    assert resposta.status_code == 200
    pagina = resposta.content.decode()
    presentes = {n for n, p in pessoas.items() if p.username in pagina}
    assert presentes == {visivel}


# Permissões avulsas e desativação: só o administrador do portal.


def marcar(**campos):
    """Caixas marcadas do formulário (as desmarcadas não são enviadas).

    Como no navegador, o POST nunca vai vazio: leva ao menos o token.
    """
    marcadas = {nome: "on" for nome, valor in campos.items() if valor}
    return {"csrfmiddlewaretoken": "nao-conferido", **marcadas}


@pytest.mark.parametrize(
    "modelos, infografico, ativo",
    [(True, False, True), (False, True, True), (False, False, False)],
)
def test_permissoes_avulsas_administrador_do_portal(
    client, modelos, infografico, ativo
):
    """Biblioteca 3D e infográfico: o administrador do portal concede."""
    pessoa = personagem("artesao")
    entrar_como(client, "portal")

    assert client.get(permissoes_de(pessoa)).status_code == 200
    resposta = client.post(
        permissoes_de(pessoa),
        {
            **marcar(
                pode_modelos_3d=modelos, pode_infografico=infografico, is_active=ativo
            ),
            "is_superuser": "on",
        },
    )

    assert resposta.status_code < 400
    pessoa.refresh_from_db()
    assert pessoa.pode_modelos_3d is modelos
    assert pessoa.pode_infografico is infografico
    assert pessoa.is_active is ativo
    assert not pessoa.is_superuser


def test_permissoes_avulsas_podem_ser_retiradas(client):
    """Permissão dos números, "Sem permissão": o que foi dado pode ser tirado."""
    pessoa = criar_pessoa("com", pode_modelos_3d=True, pode_infografico=True)
    entrar_como(client, "portal")

    client.post(permissoes_de(pessoa), marcar(is_active=True))

    pessoa.refresh_from_db()
    assert not pessoa.pode_modelos_3d
    assert not pessoa.pode_infografico
    assert pessoa.is_active


@pytest.mark.parametrize("alvo", ["outra_pessoa", "a_propria", "o_portal"])
@pytest.mark.parametrize(
    "nome",
    [
        "adm_artesaos",
        "adm_turismo",
        "adm_biblioteca-3d",
        "artesao",
        "guia",
        "sem_papel",
    ],
)
def test_permissoes_avulsas_outros_nao_concedem(client, nome, alvo):
    """Permissão para a biblioteca 3D: ninguém mais concede, nem trocando o id."""
    outra = personagem("outro_artesao")
    portal = personagem("portal")
    autor = entrar_como(client, nome)
    pessoa = {"outra_pessoa": outra, "a_propria": autor, "o_portal": portal}[alvo]
    antes = retrato()

    assert client.get(permissoes_de(pessoa)).status_code == 403
    resposta = client.post(
        permissoes_de(pessoa),
        marcar(pode_modelos_3d=True, pode_infografico=True),
    )

    assert resposta.status_code == 403
    assert retrato() == antes


def test_administrador_do_portal_nao_desativa_a_si_mesmo(client):
    """Administrador do portal controla tudo (design: não fica sem ninguém)."""
    portal = entrar_como(client, "portal")

    resposta = client.post(permissoes_de(portal), marcar())

    assert resposta.status_code in (200, 302, 403)
    portal.refresh_from_db()
    assert portal.is_active
    assert portal.is_superuser
    assert client.get(LISTA).status_code == 200


def test_usuario_desativado_nao_entra(client):
    """Entrada no painel: quem o administrador desativa não entra mais."""
    senha = senha_nova()
    pessoa = personagem("artesao", senha=senha)
    entrar_como(client, "portal")
    client.post(permissoes_de(pessoa), marcar())

    dela = Client()
    resposta = dela.post("/entrar/", {"username": pessoa.username, "password": senha})

    assert resposta.status_code == 200
    assert dela.session.get("_auth_user_id") is None


def test_permissoes_por_get_nao_alteram_nada(client):
    """Permissão para a biblioteca 3D: GET não grava."""
    pessoa = personagem("artesao")
    entrar_como(client, "portal")
    antes = retrato()

    resposta = client.get(permissoes_de(pessoa), marcar(pode_modelos_3d=True))

    assert resposta.status_code == 200
    assert retrato() == antes


def test_permissoes_de_pessoa_inexistente(client):
    """Permissão para a biblioteca 3D: id que não existe."""
    portal = entrar_como(client, "portal")
    assert client.get(permissoes_de(portal)).status_code == 200

    assert client.get("/painel/pessoas/999999/permissoes/").status_code == 404


# Retirada de papel.


@pytest.mark.parametrize(
    "nome, papel, slug",
    [
        ("portal", "artesao", "artesaos"),
        ("portal", "administrador", "turismo"),
        ("adm_artesaos", "artesao", "artesaos"),
        ("adm_turismo", "guia", "turismo"),
    ],
)
def test_remover_papel(client, nome, papel, slug):
    """Cadastro de artesão e guia: quem pode cadastrar também tira o papel."""
    pessoa = criar_pessoa("alvo", (papel, slug))
    vinculo = vinculo_de(pessoa, slug)
    if papel != "administrador":
        perfil_de(vinculo, nome_publico="Publicado")
    entrar_como(client, nome)

    resposta = client.post(remover(vinculo))

    assert resposta.status_code < 400
    assert vinculos(pessoa) == set()
    assert usuarios().filter(pk=pessoa.pk, is_active=True).exists()


@pytest.mark.parametrize(
    "nome, papel, slug",
    [
        ("adm_artesaos", "guia", "turismo"),
        ("adm_turismo", "artesao", "artesaos"),
        ("adm_reflorestamento", "artesao", "artesaos"),
        ("adm_turismo", "administrador", "turismo"),
        ("adm_turismo", "administrador", "educacao"),
        ("artesao", "artesao", "artesaos"),
        ("guia", "guia", "turismo"),
        ("sem_papel", "guia", "turismo"),
    ],
)
def test_remover_papel_sem_permissao(client, nome, papel, slug):
    """Cadastro de artesão e guia, "Outro papel": não tira papel alheio."""
    pessoa = criar_pessoa("alvo", (papel, slug))
    vinculo = vinculo_de(pessoa, slug)
    entrar_como(client, nome)
    antes = retrato()

    resposta = client.post(remover(vinculo))

    assert resposta.status_code == 403
    assert retrato() == antes


def test_remover_papel_por_get_nao_altera_nada(client):
    """Cadastro de artesão e guia: a retirada é só por POST."""
    pessoa = personagem("artesao")
    entrar_como(client, "portal")
    antes = retrato()

    resposta = client.get(remover(vinculo_de(pessoa, "artesaos")))

    assert resposta.status_code == 405
    assert retrato() == antes


def test_remover_papel_sem_token_csrf():
    """Cadastro de artesão e guia: POST vindo de outro site é recusado."""
    pessoa = personagem("artesao")
    cliente = Client(enforce_csrf_checks=True)
    cliente.force_login(personagem("portal"))
    antes = retrato()

    resposta = cliente.post(remover(vinculo_de(pessoa, "artesaos")))

    assert resposta.status_code == 403
    assert retrato() == antes


def test_remover_papel_inexistente(client):
    """Cadastro de artesão e guia: id que não existe."""
    entrar_como(client, "portal")
    assert client.get(LISTA).status_code == 200

    assert client.post("/painel/vinculos/999999/remover/").status_code == 404


def test_remover_papel_tira_o_acesso(client):
    """Quem aprova: quem deixa de administrar a seção perde o acesso."""
    admin = personagem("adm_turismo")
    envio = enviar_perfil(personagem("guia"), "turismo")
    entrar_como(client, "portal")
    client.post(remover(vinculo_de(admin, "turismo")))

    ex = Client()
    ex.force_login(admin)
    antes = retrato()

    assert ex.get("/painel/aprovacoes/").status_code == 403
    assert ex.post(f"/painel/aprovacoes/{envio.pk}/aprovar/").status_code == 403
    assert retrato() == antes


def test_pessoas_sem_login(client):
    """Entrada no painel, "Painel sem login": lista de pessoas."""
    pede_login(client.get(LISTA), LISTA)
