"""Mudança add-catalogo-artesaos, issue #6: os comandos de carga.

Requisito "Artesãos de exemplo" e, no design, `carregar_realizadores`,
`carregar_exemplos` e `apagar_exemplos`.
"""

import re

import pytest
from conftest import (
    CORES,
    RAIZ,
    arquivo_enviado,
    arquivos_no_disco,
    artesao_com_portfolio,
    categoria_com_cor,
    criar_pessoa,
    criar_portfolio,
    decidir,
    efetivando,
    enviar_portfolio,
    envio_pendente,
    perfil_de,
    texto_visivel,
    vinculo_de,
)
from django.core.management import CommandError, call_command, get_commands
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

CATEGORIAS = (
    "Têxtil",
    "Escultura e Modelagem",
    "Reciclagem e Metais",
    "Artes Visuais",
    "Fibras Naturais",
)
CONTAS = [f"exemplo-catalogo-{n:02}" for n in range(1, 11)]


def rodar(comando):
    with efetivando():
        call_command(comando)


@pytest.fixture
def liberado(settings):
    """O ambiente com `PORTAL_EXEMPLOS=1`."""
    settings.EXEMPLOS = True


def contas():
    from django.contrib.auth import get_user_model

    return get_user_model().objects.filter(username__in=CONTAS).order_by("username")


def contagens():
    from django.contrib.auth import get_user_model

    from aprovacao.models import Envio
    from catalogo.models import Arquivo, Categoria, Portfolio
    from contas.models import Perfil, Vinculo

    modelos = (get_user_model(), Vinculo, Perfil, Categoria, Portfolio, Arquivo, Envio)
    return {m.__name__: m.objects.count() for m in modelos}


def portfolios_de_exemplo():
    from catalogo.models import Portfolio

    return Portfolio.objects.filter(vinculo__usuario__in=contas())


# carregar_realizadores


def test_carregar_realizadores(midia):
    """Equipe e realizadores (design: as seis instituições, com os logos)."""
    from catalogo.models import Credito

    rodar("carregar_realizadores")

    creditos = list(Credito.objects.all())
    assert [c.grupo for c in creditos] == ["realizador"] * 6
    assert len({c.nome for c in creditos}) == 6
    nomes = [c.nome for c in creditos]
    assert "Instituto Federal do Sertão Paraibano - Campus Sousa" in nomes
    assert "Instituto Federal da Paraíba - Campus Sousa" not in nomes
    for credito in creditos:
        assert credito.imagem.name.startswith("catalogo-creditos/")
    assert len(arquivos_no_disco(midia)) == 6

    rodar("carregar_realizadores")

    assert Credito.objects.count() == 6
    assert len(arquivos_no_disco(midia)) == 6


def test_realizadores_ja_cadastrados(midia):
    """Equipe e realizadores (design: só se ainda não houver nenhum)."""
    from catalogo.models import Credito

    Credito.objects.create(grupo="realizador", nome="Instituição de Exemplo")

    rodar("carregar_realizadores")

    assert list(Credito.objects.values_list("nome", flat=True)) == [
        "Instituição de Exemplo"
    ]
    assert arquivos_no_disco(midia) == set()


def test_equipe_nao_impede_os_realizadores():
    """Equipe e realizadores (design: o que conta é não haver realizador)."""
    from catalogo.models import Credito

    Credito.objects.create(grupo="equipe", nome="Pessoa da equipe")

    rodar("carregar_realizadores")

    assert Credito.objects.filter(grupo="realizador").count() == 6
    assert Credito.objects.filter(grupo="equipe").count() == 1


# A permissão para os exemplos


@pytest.mark.parametrize(
    "valor, esperado", [(None, False), ("", False), ("0", False), ("1", True)]
)
def test_permissao_vem_do_ambiente(iniciar_portal, valor, esperado):
    """Artesãos de exemplo, "Em produção" (design: só com `PORTAL_EXEMPLOS=1`)."""
    troca = {} if valor is None else {"PORTAL_EXEMPLOS": valor}

    resultado = iniciar_portal(
        "from django.conf import settings\nprint(settings.EXEMPLOS)",
        sem=("PORTAL_EXEMPLOS",) if valor is None else (),
        **troca,
    )

    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.strip() == str(esperado)


def test_permissao_nao_vem_ligada():
    """Artesãos de exemplo (design: desligada e explicada no `.env.exemplo`)."""
    exemplo = (RAIZ / ".env.exemplo").read_text(encoding="utf-8")
    assert "PORTAL_EXEMPLOS" in exemplo
    assert not re.search(r"^\s*PORTAL_EXEMPLOS=1", exemplo, re.MULTILINE)
    for nome in ("compose.yaml", "Dockerfile"):
        texto = re.sub(r"#.*", "", (RAIZ / nome).read_text(encoding="utf-8"))
        assert not re.search(r"""PORTAL_EXEMPLOS\s*[:=]\s*["']?1""", texto), nome


def test_carregar_sem_permissao(settings, midia):
    """Artesãos de exemplo, "Em produção": recusa e não grava nada."""
    settings.EXEMPLOS = False
    assert "carregar_exemplos" in get_commands()
    antes = contagens()

    with pytest.raises((CommandError, SystemExit)) as erro:
        rodar("carregar_exemplos")

    assert erro.value.args != (0,)
    assert contagens() == antes
    assert arquivos_no_disco(midia) == set()


# carregar_exemplos


@pytest.mark.usefixtures("liberado")
def test_carregar_exemplos(midia):
    """Artesãos de exemplo, "Carregar e apagar": dez no site, dois por categoria."""
    from catalogo import publico
    from catalogo.models import Arquivo, Categoria

    rodar("carregar_exemplos")

    categorias = {c.nome: c for c in Categoria.objects.all()}
    assert set(categorias) == set(CATEGORIAS)
    for cat in categorias.values():
        assert cat.cor in CORES and cat.tecnicas, cat.nome
    assert [u.username for u in contas()] == CONTAS
    for usuario in contas():
        assert not usuario.has_usable_password()
        assert not usuario.is_superuser
        assert not usuario.email or usuario.email.endswith("@example.com")
        perfil = perfil_de(vinculo_de(usuario, "artesaos", papel="artesao"))
        assert perfil.nome_publico
        assert perfil.telefone.startswith("(83) 90000-")
        assert not perfil.whatsapp or perfil.whatsapp.startswith("(83) 90000-")
        assert perfil.email_publico.endswith("@example.com")

    portfolios = list(portfolios_de_exemplo())
    assert len(portfolios) == 10
    assert {p.pk for p in publico.publicados()} == {p.pk for p in portfolios}
    for cat in categorias.values():
        assert sum(p.categoria_id == cat.pk for p in portfolios) == 2, cat.nome
    ids = []
    for portfolio in portfolios:
        assert portfolio.descricao and portfolio.foto
        assert len(portfolio.imagens) == 3
        ids += [portfolio.foto, *(i["id"] for i in portfolio.imagens)]
    assert len(set(ids)) == len(ids) == 40
    assert set(ids) == {str(a.pk) for a in Arquivo.objects.all()}
    for arquivo in Arquivo.objects.all():
        assert (midia / arquivo.arquivo.name).is_file()

    for portfolio in portfolios:
        pagina = Client().get(f"/artesanato/{portfolio.categoria.slug}/")
        nome = perfil_de(portfolio.vinculo).nome_publico
        assert nome in texto_visivel(pagina)
    for pk in ids:
        assert Client().get(f"/artesanato/imagens/{pk}.jpg").status_code == 200


@pytest.mark.usefixtures("liberado")
def test_carregar_duas_vezes_nao_duplica(midia):
    """Artesãos de exemplo (design: rodar de novo não duplica)."""
    rodar("carregar_exemplos")
    antes = contagens(), arquivos_no_disco(midia)

    rodar("carregar_exemplos")

    assert (contagens(), arquivos_no_disco(midia)) == antes


@pytest.mark.usefixtures("liberado")
def test_categoria_que_ja_existe_fica_como_esta():
    """Artesãos de exemplo (design: cria só as categorias que faltarem)."""
    from catalogo.models import Categoria

    cat = categoria_com_cor("Têxtil", "roxo")
    cat.tecnicas = "Só tear"
    cat.save()

    rodar("carregar_exemplos")

    cat.refresh_from_db()
    assert (cat.nome, cat.cor, cat.tecnicas) == ("Têxtil", "roxo", "Só tear")
    assert Categoria.objects.count() == 5
    assert portfolios_de_exemplo().filter(categoria=cat).count() == 2


# apagar_exemplos


@pytest.mark.usefixtures("liberado")
def test_apagar_exemplos(client, settings, midia):
    """Artesãos de exemplo, "Carregar e apagar" e "Cadastro de verdade"."""
    from aprovacao import servicos
    from catalogo.models import Arquivo, Categoria, Portfolio

    _, real = artesao_com_portfolio(client)
    perfil_de(real.vinculo, nome_publico="Artesã de verdade")
    enviar_portfolio(client, real, foto=arquivo_enviado(), nova_1=arquivo_enviado())
    decidir(real)
    enviar_portfolio(client, real, "Proposta", nova_1=arquivo_enviado())
    de_verdade = contagens()
    arquivos = arquivos_no_disco(midia)
    conteudo = (real.descricao, real.foto, real.imagens)
    pendente = envio_pendente(real).dados

    rodar("carregar_exemplos")
    # Um dos exemplos com envio decidido e outro com envio pendente.
    um = portfolios_de_exemplo().first()
    autor, secao = um.vinculo.usuario, um.vinculo.secao
    with efetivando():
        servicos.enviar(autor, um, secao, {"descricao": "Mudou"})
    decidir(um)
    with efetivando():
        servicos.enviar(autor, um, secao, {"descricao": "De novo"})
    categorias = list(Categoria.objects.values_list("nome", "cor", "tecnicas"))
    settings.EXEMPLOS = False

    rodar("apagar_exemplos")

    # Esta conta já fez algo, e o log não se apaga: ela fica, sem acesso.
    assert [(c.pk, c.is_active) for c in contas()] == [(autor.pk, False)]
    depois = contagens()
    for modelo in ("Vinculo", "Perfil", "Portfolio", "Arquivo", "Envio"):
        assert depois[modelo] == de_verdade[modelo], modelo
    # Além dela, continua a conta criada pelo apoio para decidir.
    assert depois["Usuario"] == de_verdade["Usuario"] + 2
    assert list(Categoria.objects.values_list("nome", "cor", "tecnicas")) == categorias
    assert arquivos_no_disco(midia) == arquivos
    assert list(Portfolio.objects.values_list("pk", flat=True)) == [real.pk]
    assert Arquivo.objects.filter(portfolio=real).count() == de_verdade["Arquivo"]
    real.refresh_from_db()
    assert (real.descricao, real.foto, real.imagens) == conteudo
    assert envio_pendente(real).dados == pendente
    for cat in Categoria.objects.all():
        pagina = Client().get(f"/artesanato/{cat.slug}/")
        assert "exemplo" not in texto_visivel(pagina).lower()


@pytest.mark.usefixtures("liberado")
def test_apagar_exemplos_que_ninguem_usou(midia):
    """Artesãos de exemplo, "Carregar e apagar": não sobra nada."""
    rodar("carregar_exemplos")
    assert contas().count() == 10

    rodar("apagar_exemplos")

    assert not contas().exists()
    assert arquivos_no_disco(midia) == set()


def test_apagar_so_pelo_nome_exato_e_sem_senha(midia):
    """Artesãos de exemplo, "Cadastro de verdade" (design: pelo nome exato e só
    se a conta continua sem senha utilizável).
    """
    from django.contrib.auth import get_user_model

    cat = categoria_com_cor()
    nomes = ["exemplo-catalogo-01", "exemplo-catalogo-11", "exemplo-catalogo-02-x"]
    for nome in nomes:
        usuario = criar_pessoa("trocar", ("artesao", "artesaos"))
        usuario.username = nome
        if nome != "exemplo-catalogo-01":
            usuario.set_unusable_password()
        usuario.save()
        criar_portfolio(vinculo_de(usuario, "artesaos"), cat, descricao="De verdade")
    antes = contagens()

    rodar("apagar_exemplos")

    assert contagens() == antes
    usuarios = get_user_model().objects
    assert usuarios.filter(username__in=nomes).count() == 3


def test_apagar_sem_nada_carregado():
    """Artesãos de exemplo (design: `apagar_exemplos` roda sempre)."""
    antes = contagens()

    rodar("apagar_exemplos")

    assert contagens() == antes
