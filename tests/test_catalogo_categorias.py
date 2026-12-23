"""Mudança add-catalogo-artesaos, issue #5: categorias, menu e configuração.

Requisito "Categorias cadastráveis" e as regras do design sobre categorias, log,
menu, Nginx e Dockerfile.
"""

import re

import pytest
from conftest import (
    RAIZ,
    VARIAS_CONEXOES,
    artesao_com_portfolio,
    categoria,
    consertar_o_log,
    em_paralelo,
    itens_do_log,
    pede_login,
    personagem,
    quebrar_o_log,
    vinculo_de,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

LISTA = "/painel/categorias/"
NOVA = "/painel/categorias/nova/"


def renomear(cat):
    return f"/painel/categorias/{cat.pk}/"


def nomes():
    from catalogo.models import Categoria

    return sorted(Categoria.objects.values_list("nome", flat=True))


def entrar_como(client, nome="adm_artesaos"):
    usuario = personagem(nome)
    client.force_login(usuario)
    return usuario


def menu(usuario):
    client = Client()
    client.force_login(usuario)
    pagina = client.get("/painel/").content.decode()
    return re.search(r"<nav\b.*?</nav>", pagina, re.DOTALL).group(0)


@pytest.mark.parametrize("quem", ["portal", "adm_artesaos"])
def test_categoria_nova(client, quem):
    """Categorias cadastráveis, "Categoria nova": disponível na hora."""
    entrar_como(client, quem)
    assert client.get(NOVA).status_code == 200

    resposta = client.post(NOVA, {"nome": "Xilogravura", "cor": "ocre"})

    assert resposta.status_code == 302
    assert nomes() == ["Xilogravura"]
    assert "Xilogravura" in client.get(LISTA).content.decode()

    from catalogo.models import Categoria

    slug = Categoria.objects.get().slug
    artesao = entrar_como(client, "artesao")
    base = f"/painel/portfolio/{vinculo_de(artesao, 'artesaos').pk}/"
    paginas = [client.get(base), client.get(base + "novo/")]
    escolha = "".join(p.content.decode() for p in paginas if p.status_code == 200)
    assert f'value="{slug}"' in escolha


@pytest.mark.parametrize(
    "quem",
    [
        "artesao",
        "guia",
        "artesao_guia",
        "sem_papel",
        "com_modelos_3d",
        "com_infografico",
        "adm_turismo",
        "adm_biblioteca-3d",
    ],
)
def test_artesao_tenta_criar(client, quem):
    """Categorias cadastráveis, "Artesão tenta criar": o portal recusa."""
    cat = categoria()
    entrar_como(client, quem)

    for endereco in (LISTA, NOVA, renomear(cat)):
        assert client.get(endereco).status_code == 403, endereco
        assert client.post(endereco, {"nome": "Tecido"}).status_code == 403, endereco

    assert nomes() == ["Crochê"]
    assert itens_do_log() == []


def test_categorias_sem_login(client):
    """Categorias cadastráveis, "Artesão tenta criar": sem login, também não."""
    cat = categoria()

    for endereco in (LISTA, NOVA, renomear(cat)):
        pede_login(client.get(endereco), endereco)
        pede_login(client.post(endereco, {"nome": "Tecido"}), endereco)

    assert nomes() == ["Crochê"]


def test_categorias_sem_csrf():
    """Categorias cadastráveis (CLAUDE.md: alteração só com o token)."""
    client = Client(enforce_csrf_checks=True)
    entrar_como(client)

    assert client.post(NOVA, {"nome": "Tecido"}).status_code == 403
    assert nomes() == []


def test_categorias_por_get_nada_muda(client):
    """Categorias cadastráveis (CLAUDE.md: nada é criado nem alterado por GET)."""
    cat = categoria()
    entrar_como(client)

    client.get(NOVA, {"nome": "Tecido"})
    client.get(renomear(cat), {"nome": "Tecido"})

    assert nomes() == ["Crochê"]


@pytest.mark.parametrize("onde", ["nova", "renomear"])
@pytest.mark.parametrize("nome", ["", "   ", "!!! ---", "x" * 61, "CROCHÊ"], ids=repr)
def test_categoria_nome_recusado(client, onde, nome):
    """Categorias cadastráveis (design: obrigatório, até 60, único, com letra)."""
    categoria()
    outra = categoria("Tecido")
    entrar_como(client)

    endereco = NOVA if onde == "nova" else renomear(outra)
    resposta = client.post(endereco, {"nome": nome, "cor": "ocre"})

    assert resposta.status_code == 200
    assert nomes() == ["Crochê", "Tecido"]
    assert itens_do_log() == []


def test_categoria_nomes_no_limite_e_slugs_diferentes(client):
    """Categorias cadastráveis (design: 60 caracteres; `slug` único)."""
    from catalogo.models import Categoria

    entrar_como(client)

    for nome in ("Crochê", "Croche", "3D", "y" * 60):
        assert client.post(NOVA, {"nome": nome, "cor": "ocre"}).status_code == 302, nome

    slugs = list(Categoria.objects.values_list("slug", flat=True))
    assert len(set(slugs)) == 4
    assert all(slugs)


def test_categoria_renomear_mantem_o_slug_e_registra(client):
    """Categorias cadastráveis (design: `slug` não muda; log de criar e renomear)."""
    entrar_como(client)
    client.post(NOVA, {"nome": "Croche", "cor": "verde"})

    from catalogo.models import Categoria

    cat = Categoria.objects.get()
    slug = cat.slug
    assert client.get(renomear(cat)).status_code == 200
    assert (
        client.post(renomear(cat), {"nome": "Croche", "cor": "verde"}).status_code
        == 302
    )
    novo = {"nome": "Crochê fino", "cor": "verde"}
    assert client.post(renomear(cat), novo).status_code == 302

    cat.refresh_from_db()
    assert (cat.nome, cat.slug) == ("Crochê fino", slug)
    assert itens_do_log() == [
        ("criou", "Categoria Croche", "", "artesaos"),
        ("alterou", "Categoria Crochê fino", "antes: Croche", "artesaos"),
    ]


def test_categoria_inexistente(client):
    """Categorias cadastráveis (design: renomear pelo id)."""
    entrar_como(client)

    assert (
        client.post(
            "/painel/categorias/999999/", {"nome": "A", "cor": "ocre"}
        ).status_code
        == 404
    )


def test_categorias_em_ordem_alfabetica(client):
    """Categorias cadastráveis (design: lista em ordem alfabética)."""
    for nome in ("Tecido", "Barro", "Madeira"):
        categoria(nome)
    entrar_como(client)

    pagina = client.get(LISTA).content.decode()

    posicoes = [pagina.index(n) for n in ("Barro", "Madeira", "Tecido")]
    assert posicoes == sorted(posicoes)


@pytest.mark.parametrize("acao", ["criar", "renomear", "portfolio"])
def test_falha_do_log_desfaz(acao):
    """Categorias cadastráveis (design: ação e log na mesma transação)."""
    cat = categoria()
    client = Client(raise_request_exception=False)
    usuario = entrar_como(client, "artesao" if acao == "portfolio" else "portal")
    endereco, dados = {
        "criar": (NOVA, {"nome": "Tecido", "cor": "ocre"}),
        "renomear": (renomear(cat), {"nome": "Tecido", "cor": "ocre"}),
        "portfolio": (None, {"categoria": cat.slug}),
    }[acao]
    if acao == "portfolio":
        vinculo = vinculo_de(usuario, "artesaos")
        endereco = f"/painel/portfolio/{vinculo.pk}/novo/"
    quebrar_o_log()

    assert client.post(endereco, dados).status_code == 500

    from catalogo.models import Portfolio

    assert nomes() == ["Crochê"]
    assert not Portfolio.objects.exists()


@VARIAS_CONEXOES
def test_categoria_criada_duas_vezes_ao_mesmo_tempo():
    """Categorias cadastráveis (design: nome único, também em paralelo)."""
    clientes = []
    for _ in range(4):
        client = Client(raise_request_exception=False)
        client.force_login(personagem("portal"))
        clientes.append(client)
    tecido = {"nome": "Tecido", "cor": "ocre"}
    try:
        codigos = em_paralelo(lambda c: c.post(NOVA, tecido).status_code, clientes, 4)
    finally:
        consertar_o_log()

    assert sorted(codigos) == [200, 200, 200, 302]
    assert nomes() == ["Tecido"]


# Menu.


@pytest.mark.parametrize(
    "quem", ["portal", "adm_artesaos", "adm_turismo", "artesao", "guia", "sem_papel"]
)
def test_menu(quem):
    """Categorias cadastráveis (design: menu "Categorias" e "Meus portfólios")."""
    usuario = personagem(quem)

    nav = menu(usuario)

    assert (f'href="{LISTA}"' in nav) is (quem in ("portal", "adm_artesaos"))
    assert ("Meus portfólios" in nav) is (quem == "artesao")
    if quem == "artesao":
        vinculo = vinculo_de(usuario, "artesaos")
        assert f'href="/painel/portfolio/{vinculo.pk}/"' in nav
    else:
        assert "/painel/portfolio/" not in nav


def test_menu_do_artesao_que_tambem_e_guia():
    """Edição por categoria no painel (design: o menu leva ao vínculo de artesão)."""
    usuario, portfolio = artesao_com_portfolio(nome="artesao_guia")

    nav = menu(usuario)

    assert re.findall(r'href="/painel/portfolio/(\d+)/"', nav) == [
        str(portfolio.vinculo_id)
    ]


# Imagem do contêiner, dependências e Nginx.


def ler(nome):
    return (RAIZ / nome).read_text(encoding="utf-8")


def test_app_entra_na_imagem_e_pillow_com_versao_fixa():
    """Imagem enviada com segurança (design: app `catalogo` e Pillow)."""
    assert re.search(r"^COPY catalogo catalogo\s*$", ler("Dockerfile"), re.MULTILINE)
    assert re.search(
        r"^pillow==\d[\w.]*\s*$", ler("requirements.txt"), re.MULTILINE | re.IGNORECASE
    )


def test_nginx_aceita_32_mb_so_no_portfolio():
    """Imagem enviada com segurança (design: corpo de 32 MB só no portfólio)."""
    texto = re.sub(r"#.*", "", ler("docker/nginx.conf"))
    blocos = dict(re.findall(r"location\s+([^{]+?)\s*\{([^{}]*)\}", texto))
    fora = re.sub(r"location\s+[^{]+\{[^{}]*\}", "", texto)
    maiores = {
        caminho.split()[-1]: corpo
        for caminho, corpo in blocos.items()
        if "client_max_body_size" in corpo
    }

    assert "client_max_body_size" not in fora
    # Modelos 3D, fotos das ações e Dinotour têm os seus limites
    # (test_modelos3d_arquivos.py, test_acoes_painel.py e test_dinotour_publico.py).
    assert "/painel/portfolio/" in maiores
    assert set(maiores) <= {
        "/painel/portfolio/",
        "/painel/modelos/",
        "/painel/acoes/",
        "/painel/dinotour/",
        "/painel/dinotour/envios/",
    }
    bloco = maiores["/painel/portfolio/"]
    assert re.search(r"client_max_body_size\s+32[mM]\s*;", bloco)
    assert "proxy_pass" in bloco
    for cabecalho in ("Host", "X-Real-IP", "X-Forwarded-For", "X-Forwarded-Proto"):
        regra = rf"proxy_set_header\s+{cabecalho}\s"
        assert re.search(regra, bloco) or re.search(regra, fora), cabecalho
