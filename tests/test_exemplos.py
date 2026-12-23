"""Mudança add-dados-ficticios, issue #37: dados inventados e contas de teste.

Spec `dados-ficticios`. Os testes dos dez artesãos continuam em
test_catalogo_comandos.py.
"""

import io
import re
from collections import Counter
from pathlib import Path

import pytest
from conftest import (
    BIBLIOTECA,
    RAIZ,
    VARIAS_CONEXOES,
    artesao_com_portfolio,
    criar_acao,
    criar_local,
    criar_pessoa,
    criar_roteiro,
    efetivando,
    em_paralelo,
    enviar_perfil,
    foto_no_banco,
    modelo_pronto,
    novo_guia,
    pontos_de,
    texto_visivel,
)
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command, get_commands
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

ARTESAOS = [f"exemplo-catalogo-{n:02}" for n in range(1, 11)]
GUIAS = ["exemplo-guia-01", "exemplo-guia-02"]
# A linha "... senha ...: <token_urlsafe(12)>".
SENHA = re.compile(r"enha[^:\n]*:[ \t]*([A-Za-z0-9_-]{16})(?![A-Za-z0-9_-])")
MODELOS = (
    "contas.Usuario",
    "contas.Vinculo",
    "contas.Perfil",
    "contas.FotoDePerfil",
    "catalogo.Portfolio",
    "catalogo.Arquivo",
    "catalogo.Credito",
    "aprovacao.Envio",
    "turismo.Local",
    "turismo.Roteiro",
    "turismo.GuiaDoRoteiro",
    "dinotour.Sitio",
    "dinotour.Midia",
    "acoes.Acao",
    "acoes.Foto",
    "acoes.Numero",
    "modelos3d.Modelo",
    "registro.Registro",
)


@pytest.fixture
def liberado(settings):
    """O ambiente com `PORTAL_EXEMPLOS=1`."""
    settings.EXEMPLOS = True


def modelo(nome):
    return apps.get_model(nome)


def rodar(comando):
    """(saída normal, saída de erro) do comando."""
    saida, erros = io.StringIO(), io.StringIO()
    with efetivando():
        call_command(comando, stdout=saida, stderr=erros)
    return saida.getvalue(), erros.getvalue()


def carregar():
    """Carrega os exemplos e devolve a senha mostrada."""
    saida, _ = rodar("carregar_exemplos")
    achadas = SENHA.findall(saida)
    assert len(achadas) == 1, f"a senha não aparece uma única vez: {saida!r}"
    assert saida.count(achadas[0]) == 1
    return achadas[0]


def contagens():
    return {nome: modelo(nome).objects.count() for nome in MODELOS}


def retrato():
    """Todas as linhas de todos os modelos (sem o último acesso)."""
    linhas = {}
    for nome in (*MODELOS, "catalogo.Categoria"):
        campos = [
            c.attname
            for c in modelo(nome)._meta.concrete_fields
            if c.attname != "last_login"
        ]
        linhas[nome] = list(modelo(nome).objects.order_by("pk").values_list(*campos))
    return linhas


def no_disco(pasta):
    return {c for c in Path(pasta).rglob("*") if c.is_file()}


def arquivos_das_linhas():
    """Os caminhos que o banco aponta, em todas as áreas."""
    campos = (
        ("contas.FotoDePerfil", ("arquivo",)),
        ("catalogo.Arquivo", ("arquivo", "miniatura")),
        ("catalogo.Credito", ("imagem",)),
        ("dinotour.Midia", ("arquivo",)),
        ("acoes.Foto", ("arquivo",)),
        ("modelos3d.Modelo", ("original", "leve")),
    )
    return {
        Path(getattr(linha, campo).path)
        for nome, nomes in campos
        for linha in modelo(nome).objects.all()
        for campo in nomes
        if getattr(linha, campo)
    }


def conta(nome):
    return get_user_model().objects.get(username=nome)


def papeis(usuario):
    return sorted(usuario.vinculos.values_list("papel", "secao__slug"))


def secoes():
    return sorted(modelo("contas.Secao").objects.values_list("slug", flat=True))


def contas_de_teste():
    """Nome -> (papéis, superusuário, biblioteca 3D, infográfico)."""
    nada = (False, False, False)
    return {
        "teste-administrador": ([], True, False, False),
        **{f"teste-admin-{s}": ([("administrador", s)], *nada) for s in secoes()},
        "teste-artesao": ([("artesao", "artesaos")], *nada),
        "teste-guia": ([("guia", "turismo")], *nada),
        "teste-modelos-3d": ([], False, True, False),
        "teste-infografico": ([], False, False, True),
    }


def estado(nome):
    u = conta(nome)
    return papeis(u), u.is_superuser, u.pode_modelos_3d, u.pode_infografico


def entrar(nome, senha):
    """O `Client` com a sessão, ou None se o portal recusou a entrada."""
    client = Client()
    resposta = client.post("/entrar/", {"username": nome, "password": senha})
    return client if resposta.status_code == 302 else None


def abrir(endereco):
    resposta = Client().get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return resposta


def texto(endereco):
    return texto_visivel(abrir(endereco))


def entregue(endereco):
    resposta = abrir(endereco)
    corpo = (
        b"".join(resposta.streaming_content) if resposta.streaming else resposta.content
    )
    assert corpo, endereco


def midias_de(sitio):
    return Counter(sitio.midias.values_list("tipo", flat=True))


def sitios_de_exemplo():
    """(com 360, com duas fotos, sem mídia, oculto)."""
    todos = list(modelo("dinotour.Sitio").objects.filter(slug__startswith="exemplo-"))
    assert len(todos) == 4
    esperado = (
        ({"foto360": 1, "foto": 2}, False),
        ({"foto": 2}, False),
        ({}, False),
        ({"foto": 1}, True),
    )
    achados = []
    for midias, oculto in esperado:
        um = [
            s
            for s in todos
            if midias_de(s) == Counter(midias) and s.ocultar_coordenadas == oculto
        ]
        assert len(um) == 1, (midias, oculto)
        achados.append(um[0])
    return achados


def local_ligado():
    """O local de exemplo que aponta para um sítio do Dinotour."""
    return modelo("turismo.Local").objects.get(
        sitio__isnull=False, slug__startswith="exemplo-"
    )


def locais_soltos():
    return list(
        modelo("turismo.Local")
        .objects.filter(sitio__isnull=True, slug__startswith="exemplo-")
        .order_by("slug")
    )


# Dados fictícios em todas as áreas


@pytest.mark.usefixtures("liberado")
def test_portal_vazio_recebe_todas_as_areas(midia, monkeypatch):
    """Dados fictícios em todas as áreas, "Portal vazio"; Nada de verdade nos
    exemplos, "Reconhecer um exemplo" (design: tabela "O que é criado").
    """
    from acoes import rostos

    def sem_deteccao(*a, **k):
        raise AssertionError("os exemplos não passam pela detecção de rostos")

    monkeypatch.setattr(rostos, "procurar", sem_deteccao)

    carregar()

    assert get_commands()["carregar_exemplos"] == "exemplos"
    assert get_commands()["apagar_exemplos"] == "exemplos"
    usuarios = set(get_user_model().objects.values_list("username", flat=True))
    assert usuarios == {*ARTESAOS, *GUIAS, *contas_de_teste()}
    assert modelo("registro.Registro").objects.count() == 0
    assert arquivos_das_linhas() == no_disco(midia)

    # Equipe do catálogo
    equipe = modelo("catalogo.Credito").objects.all()
    assert [c.grupo for c in equipe] == ["equipe"] * 5
    assert len({c.nome for c in equipe}) == 5
    for pessoa in equipe:
        assert "Exemplo" in pessoa.nome and pessoa.imagem

    # Guias
    for nome in GUIAS:
        guia = conta(nome)
        assert not guia.has_usable_password() and not guia.is_superuser
        assert papeis(guia) == [("guia", "turismo")]
        perfil = guia.vinculos.get().perfil
        assert "Exemplo" in perfil.nome_publico
        assert "invent" in perfil.apresentacao.lower()
        assert perfil.telefone.startswith("(83) 90000-")
        assert perfil.redes and all("example.com" in str(r) for r in perfil.redes)
    pagina = texto("/turismo/guias/")
    fonte = abrir("/turismo/guias/").content.decode()
    for nome in GUIAS:
        perfil = conta(nome).vinculos.get().perfil
        assert perfil.nome_publico in pagina
        # Foto do guia (mudança add-foto-guia), "Guias com foto".
        assert perfil.foto
        endereco = f"/turismo/guias/fotos/{perfil.foto}.jpg"
        assert f'src="{endereco}"' in fonte
        entregue(endereco)

    # Dinotour
    sitios = sitios_de_exemplo()
    com_360, *_, oculto = sitios
    assert modelo("dinotour.Sitio").objects.count() == 4
    foto_360 = com_360.midias.get(tipo="foto360")
    assert (foto_360.largura, foto_360.altura) == (2000, 1000)
    lista = texto("/dinotour/")
    for sitio in sitios:
        assert "Exemplo" in sitio.nome and "invent" in sitio.descricao.lower()
        assert sitio.nome in lista
        assert sitio.nome in texto(f"/dinotour/{sitio.slug}/")
        for midia_do_sitio in sitio.midias.all():
            entregue(f"/dinotour/fotos/{midia_do_sitio.pk}.jpg")

    # Locais
    Local = modelo("turismo.Local")
    locais = list(Local.objects.all())
    assert Counter(x.tipo for x in locais) == {
        "ponto": 2,
        "restaurante": 2,
        "sitio": 2,
    }
    assert local_ligado().sitio_id == com_360.pk
    lista = texto("/turismo/")
    for local in locais:
        assert local.slug.startswith("exemplo-")
        assert "Exemplo" in local.nome and "invent" in local.descricao.lower()
        assert local.nome in lista
        assert local.nome in texto(f"/turismo/locais/{local.slug}/")
    for lugar in [*locais, *sitios]:
        assert -6.80 <= float(lugar.latitude) <= -6.70, lugar
        assert -38.40 <= float(lugar.longitude) <= -38.10, lugar

    # Coordenadas do sítio oculto
    latitude, longitude = f"{oculto.latitude:f}", f"{oculto.longitude:f}"
    pagina = abrir(f"/dinotour/{oculto.slug}/").content.decode()
    assert latitude not in pagina and longitude not in pagina
    assert "google.com/maps" not in pagina
    lista = abrir("/dinotour/").content.decode()
    assert f"{latitude}, {longitude}" not in lista
    assert f"destination={latitude},{longitude}" not in lista

    # Roteiros
    publicados = list(modelo("turismo.Roteiro").objects.exclude(nome=""))
    assert sorted(len(r.pontos) for r in publicados) == [3, 4]
    assert {r.criador.usuario.username for r in publicados} == set(GUIAS)
    quem_faz = [{g.vinculo.usuario.username for g in r.guias.all()} for r in publicados]
    assert sorted(len(q) for q in quem_faz) == [1, 2]
    for roteiro, guias in zip(publicados, quem_faz, strict=True):
        assert roteiro.criador.usuario.username in guias
    lista = texto("/turismo/roteiros/")
    for roteiro in publicados:
        assert roteiro.slug.startswith("exemplo-")
        assert "Exemplo" in roteiro.nome and "invent" in roteiro.descricao.lower()
        assert roteiro.nome in lista
        assert roteiro.nome in texto(f"/turismo/roteiros/{roteiro.slug}/")

    # Ações e infográfico
    from acoes.areas import secoes as areas

    assert modelo("acoes.Acao").objects.count() == 3 * len(areas())
    for area in areas():
        acoes = list(area.acoes.all())
        publicadas = [a for a in acoes if a.publicada]
        rascunhos = [a for a in acoes if not a.publicada]
        assert (len(publicadas), len(rascunhos)) == (2, 1), area.slug
        assert rascunhos[0].fotos.count() == 0
        assert Client().get(f"/acoes/{area.slug}/{rascunhos[0].slug}/").status_code == (
            404
        )
        lista = texto(f"/acoes/{area.slug}/")
        assert rascunhos[0].titulo not in lista
        for acao in acoes:
            assert acao.slug.startswith("exemplo--") and "Exemplo" in acao.titulo
            assert "invent" in acao.relato.lower()
        for acao in publicadas:
            assert acao.titulo in lista
            assert acao.titulo in texto(f"/acoes/{area.slug}/{acao.slug}/")
            fotos = list(acao.fotos.all())
            assert len(fotos) == 2
            for foto in fotos:
                assert foto.pronta and foto.confirmada_por_id is None
                entregue(f"/acoes/fotos/{foto.pk}.jpg")
    numeros = list(modelo("acoes.Numero").objects.all())
    assert len(numeros) == 4
    pagina = texto("/acoes/reflorestamento/")
    for numero in numeros:
        assert numero.rotulo.endswith("(exemplo)")
        assert numero.rotulo in pagina

    # Modelos 3D
    modelos_3d = list(modelo("modelos3d.Modelo").objects.all())
    assert len(modelos_3d) == 3
    lista = texto(BIBLIOTECA)
    for peca in modelos_3d:
        assert peca.slug.startswith("exemplo-") and "Exemplo" in peca.nome
        assert "invent" in peca.descricao.lower()
        assert (peca.autor, peca.licenca) == ("Portal (exemplo)", "cc0")
        assert peca.triangulos > 0
        assert peca.nome in lista
        assert peca.nome in texto(f"{BIBLIOTECA}{peca.slug}/")
        entregue(f"{BIBLIOTECA}{peca.slug}/leve.stl")
        entregue(f"{BIBLIOTECA}{peca.slug}/original.stl")

    # Aprovação: um perfil e um roteiro esperando, e nada deles no site.
    Envio = modelo("aprovacao.Envio")
    envios = {(e.autor.username, e.tipo.model, e.situacao) for e in Envio.objects.all()}
    assert Envio.objects.count() == 2
    assert envios == {
        ("teste-artesao", "perfil", "pendente"),
        ("teste-guia", "roteiro", "pendente"),
    }
    for nome in ("teste-artesao", "teste-guia"):
        assert conta(nome).vinculos.get().perfil.nome_publico == ""
    pendente = modelo("turismo.Roteiro").objects.get(nome="")
    assert Client().get(f"/turismo/roteiros/{pendente.slug}/").status_code == 404
    portfolio = conta("teste-artesao").vinculos.get().portfolios.get()
    assert (portfolio.descricao, portfolio.foto, portfolio.imagens) == ("", "", [])

    # Os dois envios têm conteúdo válido: dá para aprovar.
    from aprovacao import servicos

    with efetivando():
        for envio in Envio.objects.all():
            servicos.aprovar(envio, conta("teste-administrador"))
    assert set(Envio.objects.values_list("situacao", flat=True)) == {"aprovado"}


# Rodar de novo


@pytest.mark.usefixtures("liberado")
def test_rodar_de_novo_nao_duplica_e_repoe_so_o_que_falta(midia):
    """Dados fictícios em todas as áreas, "Rodar de novo"."""
    carregar()
    antes = contagens(), no_disco(midia)

    carregar()

    assert (contagens(), no_disco(midia)) == antes

    com_360, duas_fotos, sem_midia, _ = sitios_de_exemplo()
    local, outro_local = locais_soltos()[:2]
    roteiro, outro_roteiro = modelo("turismo.Roteiro").objects.exclude(nome="")
    acao, outra_acao = modelo("acoes.Acao").objects.filter(
        secao__slug="reflorestamento", publicada=True
    )
    peca, outra_peca = modelo("modelos3d.Modelo").objects.all()[:2]
    perfil = conta("exemplo-guia-01").vinculos.get().perfil
    slugs = (local.slug, roteiro.slug, acao.slug, peca.slug, sem_midia.slug)

    # Editados: ficam como estão.
    duas_fotos.descricao = "Editado no painel"
    duas_fotos.save()
    outro_local.nome = "Local editado"
    outro_local.save()
    outro_roteiro.pontos = outro_roteiro.pontos[:2]
    outro_roteiro.save()
    outra_acao.titulo = "Ação editada"
    outra_acao.save()
    outra_peca.nome = "Peça editada"
    outra_peca.save()
    perfil.nome_publico = "Guia editado"
    perfil.save()
    # Faltando dentro de um item que existe: não volta.
    with efetivando():
        duas_fotos.midias.first().delete()
        outra_acao.fotos.first().delete()
        # Faltando por inteiro: volta.
        for item in (local, roteiro, acao, peca, sem_midia):
            item.delete()
        modelo("acoes.Numero").objects.first().delete()
    conta("teste-admin-turismo").vinculos.all().delete()
    get_user_model().objects.filter(
        username__in=["teste-administrador", "teste-modelos-3d", "teste-infografico"]
    ).update(is_superuser=False, pode_modelos_3d=False, pode_infografico=False)

    carregar()

    voltaram = zip(
        ("turismo.Local", "turismo.Roteiro", "acoes.Acao", "modelos3d.Modelo"),
        slugs[:4],
        strict=True,
    )
    for nome, slug in (*voltaram, ("dinotour.Sitio", slugs[4])):
        assert modelo(nome).objects.filter(slug=slug).count() == 1, slug
    depois = contagens()
    for nome, total in antes[0].items():
        if nome in ("dinotour.Midia", "acoes.Foto", "acoes.Numero"):
            assert depois[nome] == total - 1, nome
        else:
            assert depois[nome] == total, nome
    for item, campo, valor in (
        (duas_fotos, "descricao", "Editado no painel"),
        (outro_local, "nome", "Local editado"),
        (outra_acao, "titulo", "Ação editada"),
        (outra_peca, "nome", "Peça editada"),
        (perfil, "nome_publico", "Guia editado"),
    ):
        item.refresh_from_db()
        assert getattr(item, campo) == valor
    assert duas_fotos.midias.count() == 1
    assert outra_acao.fotos.count() == 1
    outro_roteiro.refresh_from_db()
    assert len(outro_roteiro.pontos) == 2
    for nome, esperado in contas_de_teste().items():
        assert estado(nome) == esperado, nome
    assert arquivos_das_linhas() == no_disco(midia)


@pytest.mark.usefixtures("liberado")
def test_conta_desativada_por_uma_pessoa_continua_desativada():
    """Rodar de novo (design: quem uma pessoa desativou ainda tem papel)."""
    carregar()
    nomes = [
        "teste-administrador",
        "teste-admin-turismo",
        "teste-modelos-3d",
        "teste-infografico",
        "exemplo-guia-01",
        "exemplo-catalogo-01",
    ]
    get_user_model().objects.filter(username__in=nomes).update(is_active=False)
    antes = {nome: estado(nome) for nome in nomes}

    carregar()

    for nome in nomes:
        assert not conta(nome).is_active, nome
        assert estado(nome) == antes[nome], nome


def quebrar_a_conversao(monkeypatch):
    """A geração da versão leve do modelo 3D passa a falhar."""
    from modelos3d import conversao

    chamadas = []

    def falhar(*args, **kwargs):
        chamadas.append(1)
        raise RuntimeError("falha de teste")

    monkeypatch.setattr(conversao, "gerar_leve", falhar)
    # Vale também se o comando importou `gerar_leve` pelo nome.
    monkeypatch.setattr(conversao, "_rodar", falhar)
    return chamadas


def carregar_e_falhar(chamadas):
    saida = io.StringIO()
    with pytest.raises(Exception, match="falha de teste"), efetivando():
        call_command("carregar_exemplos", stdout=saida, stderr=io.StringIO())
    assert chamadas
    assert not SENHA.search(saida.getvalue())


@pytest.mark.usefixtures("liberado")
def test_falha_no_meio_nao_deixa_nada(midia, monkeypatch):
    """Dados fictícios em todas as áreas, "Falha no meio"."""
    antes = retrato()
    chamadas = quebrar_a_conversao(monkeypatch)

    carregar_e_falhar(chamadas)

    assert retrato() == antes
    assert no_disco(midia) == set()


@pytest.mark.usefixtures("liberado")
def test_falha_ao_rodar_de_novo_nao_muda_o_que_havia(midia, monkeypatch):
    """ "Falha no meio": nem banco (senha incluída) nem disco mudam."""
    senha = carregar()
    with efetivando():
        modelo("modelos3d.Modelo").objects.first().delete()
        modelo("acoes.Acao").objects.filter(publicada=True).first().delete()
    antes = retrato(), no_disco(midia)
    chamadas = quebrar_a_conversao(monkeypatch)

    carregar_e_falhar(chamadas)

    assert (retrato(), no_disco(midia)) == antes
    assert entrar("teste-administrador", senha)


@VARIAS_CONEXOES
@pytest.mark.usefixtures("liberado")
def test_duas_execucoes_ao_mesmo_tempo(midia):
    """Rodar de novo (design: uma execução por vez, com trava no banco)."""

    def uma(_):
        call_command("carregar_exemplos", stdout=io.StringIO(), stderr=io.StringIO())

    em_paralelo(uma, range(2), 2)

    totais = contagens()
    assert totais["dinotour.Sitio"] == 4
    assert totais["turismo.Local"] == 6
    assert totais["turismo.Roteiro"] == 3
    assert totais["modelos3d.Modelo"] == 3
    assert totais["aprovacao.Envio"] == 2
    assert arquivos_das_linhas() == no_disco(midia)


@pytest.mark.usefixtures("liberado")
def test_guia_de_exemplo_que_ja_existe_fica_sem_foto(midia):
    """Foto dos guias de exemplo, "Guias com foto" (design: o guia que já existe
    fica como está).
    """
    carregar()
    perfil = conta("exemplo-guia-01").vinculos.get().perfil
    with efetivando():
        modelo("contas.FotoDePerfil").objects.get(pk=perfil.foto).delete()
    modelo("contas.Perfil").objects.filter(pk=perfil.pk).update(foto="")

    carregar()

    perfil.refresh_from_db()
    assert perfil.foto == ""
    assert modelo("contas.FotoDePerfil").objects.count() == 1


# Contas de teste

# Tela do painel -> quem a abre.
TELAS = {
    "/painel/locais/": {"teste-admin-turismo"},
    "/painel/roteiros/": {"teste-admin-turismo", "teste-guia"},
    "/painel/dinotour/": {"teste-admin-dinotour"},
    "/painel/acoes/": {"teste-admin-reflorestamento", "teste-admin-educacao"},
    "/painel/modelos/": {"teste-admin-biblioteca-3d", "teste-modelos-3d"},
    "/painel/infografico/": {"teste-infografico"},
    "/painel/categorias/": {"teste-admin-artesaos"},
}


@pytest.mark.usefixtures("liberado")
def test_entrar_com_cada_papel():
    """Contas de teste, "Entrar com cada papel"."""
    senha = carregar()

    esperadas = contas_de_teste()
    existentes = get_user_model().objects.filter(username__startswith="teste-")
    assert set(existentes.values_list("username", flat=True)) == set(esperadas)
    for nome, esperado in esperadas.items():
        usuario = conta(nome)
        assert estado(nome) == esperado, nome
        assert usuario.email == f"{nome}@exemplos.invalid"
        assert usuario.is_active and not usuario.deve_trocar_senha
        assert usuario.password != senha and usuario.check_password(senha)

        client = entrar(nome, senha)
        assert client, nome
        assert client.get("/painel/").status_code == 200, nome
        for tela, quem in TELAS.items():
            pode = nome == "teste-administrador" or nome in quem
            assert client.get(tela).status_code == (200 if pode else 403), (nome, tela)
        administra = nome == "teste-administrador" or nome.startswith("teste-admin-")
        resposta = client.get("/painel/pessoas/")
        assert resposta.status_code == (200 if administra else 403), nome
    for nome in ("teste-artesao", "teste-guia"):
        assert conta(nome).vinculos.get().perfil


@pytest.mark.usefixtures("liberado")
def test_senha_perdida():
    """Contas de teste, "Senha perdida": outra senha, sorteada, e a anterior cai.

    A senha também não está no repositório.
    """
    antiga = carregar()
    aberta = entrar("teste-administrador", antiga)
    assert aberta

    nova = carregar()

    assert nova != antiga
    for nome in contas_de_teste():
        assert not entrar(nome, antiga), nome
        assert entrar(nome, nova), nome
    assert aberta.get("/painel/").status_code == 302

    pulos = {".git", "node_modules", "__pycache__", "media", ".venv", "dist"}
    tipos = {".py", ".md", ".html", ".yaml", ".yml", ".sh", ".toml", ".json", ".sql"}
    assert (RAIZ / "exemplos").is_dir()
    for arquivo in RAIZ.rglob("*"):
        if pulos & set(arquivo.parts) or not arquivo.is_file():
            continue
        if arquivo.suffix in tipos or arquivo.name.startswith((".env", "Docker")):
            conteudo = arquivo.read_text(encoding="utf-8", errors="ignore")
            assert antiga not in conteudo and nova not in conteudo, arquivo


@pytest.mark.usefixtures("liberado")
def test_conta_de_alguem_com_o_mesmo_nome():
    """Contas de teste, "Conta de alguém com o mesmo nome", no carregar e no
    apagar (design: nome exato e e-mail `<nome>@exemplos.invalid`).
    """
    Usuario = get_user_model()
    alheias = {"teste-administrador": "pessoa@example.org", "teste-guia": ""}
    for nome, email in alheias.items():
        Usuario.objects.create_user(username=nome, email=email, password="x" * 20)

    def linhas():
        return list(
            Usuario.objects.filter(username__in=alheias).order_by("pk").values()
        )

    antes = linhas()

    saida, erros = rodar("carregar_exemplos")

    for nome in alheias:
        assert nome in saida + erros
        assert papeis(conta(nome)) == []
    assert linhas() == antes
    assert conta("teste-artesao").email == "teste-artesao@exemplos.invalid"

    rodar("apagar_exemplos")

    assert linhas() == antes
    assert Usuario.objects.count() == 2


# Apagar os exemplos


def conteudo_de_verdade(midia):
    """Algo de verdade em cada área, com nomes parecidos com os de exemplo."""
    from dinotour.models import Midia, Sitio

    criar_pessoa("exemplo-de-verdade", ("artesao", "artesaos"))
    artesao, portfolio = artesao_com_portfolio()
    portfolio.descricao = "Exemplo de verdade"
    portfolio.save()
    enviar_perfil(artesao)
    _, guia = novo_guia("Exemplo de verdade")
    sitio = Sitio.objects.create(
        nome="Exemplo de verdade",
        slug="exemplo-de-verdade",
        latitude="-6.750000",
        longitude="-38.200000",
    )
    (midia / "dinotour").mkdir(parents=True, exist_ok=True)
    (midia / "dinotour" / "real.jpg").write_bytes(b"foto")
    Midia.objects.create(
        sitio=sitio, tipo="foto", titulo="Foto", arquivo="dinotour/real.jpg"
    )
    local = criar_local("Exemplo de verdade", slug="exemplo-de-verdade", sitio=sitio)
    criar_roteiro(
        guia,
        [local, criar_local("Outro", "ponto")],
        "Exemplo de verdade",
        slug="exemplo-de-verdade",
    )
    acao = criar_acao(titulo="Exemplo de verdade", publicada=True)
    # `slug`, em `criar_acao`, é o da área.
    modelo("acoes.Acao").objects.filter(pk=acao.pk).update(slug="exemplo-de-verdade")
    foto_no_banco(midia, acao, pronta=True)
    modelo("acoes.Numero").objects.create(valor="10", rotulo="mudas", ordem=1)
    modelo_pronto(midia, "Exemplo de verdade")
    for grupo in ("equipe", "realizador"):
        modelo("catalogo.Credito").objects.create(grupo=grupo, nome="De verdade")


@pytest.mark.usefixtures("liberado")
def test_portal_so_com_exemplos(settings, midia):
    """Apagar os exemplos, "Portal só com exemplos" (roda sem a permissão)."""
    carregar()
    categorias = list(modelo("catalogo.Categoria").objects.values_list())
    settings.EXEMPLOS = False

    saida, _ = rodar("apagar_exemplos")

    assert contagens() == dict.fromkeys(MODELOS, 0)
    assert no_disco(midia) == set()
    assert list(modelo("catalogo.Categoria").objects.values_list()) == categorias
    for area in ("roteiro", "modelo", "loca"):
        assert area in saida.lower(), area


@pytest.mark.usefixtures("liberado")
def test_conteudo_de_verdade_continua_como_estava(midia):
    """Apagar os exemplos, "Conteúdo de verdade"; o infográfico que já tem número
    e a equipe que já tem alguém não recebem outros.
    """
    conteudo_de_verdade(midia)
    antes, arquivos = retrato(), no_disco(midia)
    categorias = antes.pop("catalogo.Categoria")

    carregar()
    assert modelo("acoes.Numero").objects.count() == 1
    assert modelo("catalogo.Credito").objects.count() == 2

    rodar("apagar_exemplos")

    depois = retrato()
    assert set(categorias) <= set(depois.pop("catalogo.Categoria"))
    assert depois == antes
    assert no_disco(midia) == arquivos


@pytest.mark.usefixtures("liberado")
def test_exemplo_usado_por_conteudo_de_verdade(midia):
    """Apagar os exemplos, "Exemplo usado por conteúdo de verdade" (design: passos
    2 a 4).
    """
    from aprovacao import servicos

    carregar()
    com_360, _, sem_midia, _ = sitios_de_exemplo()
    ligado = local_ligado()
    do_roteiro, do_envio = locais_soltos()[:2]
    autor, guia = novo_guia("Guia de verdade")
    proprio = criar_local("Ponto de verdade", "ponto")
    de_verdade = criar_roteiro(guia, [proprio, do_roteiro, ligado], "Passeio real")
    pendente = modelo("turismo.Roteiro").objects.create(criador=guia, slug="real-2")
    dados = {"nome": "Outro real", "descricao": "", "pontos": []}
    dados["pontos"] = pontos_de(proprio, do_envio)
    servicos.enviar(autor, pendente, guia.secao, dados)
    real = criar_local("Sítio de verdade", sitio=sem_midia)
    # Roteiro de uma conta de teste, com outro slug: sai junto.
    criar_roteiro(
        conta("teste-guia").vinculos.get(), [proprio, do_roteiro], "Feito no teste"
    )
    arquivos_360 = {Path(m.arquivo.path) for m in com_360.midias.all()}

    saida, erros = rodar("apagar_exemplos")

    Local, Sitio = modelo("turismo.Local"), modelo("dinotour.Sitio")
    assert set(Local.objects.values_list("pk", flat=True)) == {
        x.pk for x in (do_roteiro, do_envio, ligado, proprio, real)
    }
    for ficou in (do_roteiro, do_envio, ligado, com_360, sem_midia):
        assert ficou.nome in saida + erros
    assert "roteiro" in (saida + erros).lower()
    assert set(Sitio.objects.values_list("pk", flat=True)) == {com_360.pk, sem_midia.pk}
    ligado.refresh_from_db()
    real.refresh_from_db()
    assert (ligado.sitio_id, real.sitio_id) == (com_360.pk, sem_midia.pk)
    assert set(modelo("turismo.Roteiro").objects.values_list("pk", flat=True)) == {
        de_verdade.pk,
        pendente.pk,
    }
    assert modelo("aprovacao.Envio").objects.get().dados == dados
    assert no_disco(midia) == arquivos_360
    assert com_360.midias.count() == 3


@pytest.mark.usefixtures("liberado")
def test_conta_que_ja_fez_algo_fica_sem_acesso_e_volta_ao_carregar(midia):
    """Apagar os exemplos, "Conta que já fez algo"; rodar de novo reativa a conta
    que `apagar_exemplos` desativou.
    """
    from django.contrib.auth.models import Permission

    from registro.servicos import registrar

    senha = carregar()
    no_log = [
        "teste-administrador",
        "teste-admin-turismo",
        "teste-modelos-3d",
        "teste-infografico",
        "exemplo-catalogo-01",
        "exemplo-guia-01",
    ]
    for nome in no_log:
        registrar(conta(nome), "alterou", "um item de verdade")
    # Sem log: só a foto confirmada, ou só o envio decidido.
    confirmou, decidiu = "teste-admin-reflorestamento", "teste-admin-artesaos"
    foto = foto_no_banco(
        midia, criar_acao(), pronta=True, confirmada_por=conta(confirmou)
    )
    artesao, _ = artesao_com_portfolio()
    envio = enviar_perfil(artesao)
    modelo("aprovacao.Envio").objects.filter(pk=envio.pk).update(
        situacao="recusado", decidido_por=conta(decidiu)
    )
    conta("teste-admin-turismo").user_permissions.add(Permission.objects.first())
    log = retrato()["registro.Registro"]
    ficam = [*no_log, confirmou, decidiu]
    # `foto_no_banco` cria uma pessoa que não é exemplo.
    outras = {
        nome
        for nome in get_user_model().objects.values_list("username", flat=True)
        if not nome.startswith(("teste-", "exemplo-"))
    }

    rodar("apagar_exemplos")

    assert retrato()["registro.Registro"] == log
    # A foto sai com o perfil, mesmo quando a conta fica (add-foto-guia).
    assert not modelo("contas.FotoDePerfil").objects.exists()
    usuarios = set(get_user_model().objects.values_list("username", flat=True))
    assert artesao.username in outras
    assert usuarios == {*ficam, *outras}
    for nome in ficam:
        usuario = conta(nome)
        assert not usuario.is_active, nome
        assert not usuario.has_usable_password(), nome
        assert estado(nome) == ([], False, False, False), nome
        assert not usuario.user_permissions.exists() and not usuario.groups.exists()
        assert not entrar(nome, senha)
    foto.refresh_from_db()
    assert foto.confirmada_por == conta(confirmou)
    assert modelo("aprovacao.Envio").objects.get().decidido_por == conta(decidiu)

    nova = carregar()

    esperadas = contas_de_teste()
    for nome in ficam:
        assert conta(nome).is_active, nome
        if nome in esperadas:
            assert estado(nome) == esperadas[nome], nome
            assert entrar(nome, nova), nome
    artesao_de_exemplo = conta("exemplo-catalogo-01")
    assert not artesao_de_exemplo.has_usable_password()
    vinculo = artesao_de_exemplo.vinculos.get()
    assert papeis(artesao_de_exemplo) == [("artesao", "artesaos")]
    assert "Exemplo" in vinculo.perfil.nome_publico
    assert len(vinculo.portfolios.get().imagens) == 3
    guia = conta("exemplo-guia-01")
    assert not guia.has_usable_password()
    assert papeis(guia) == [("guia", "turismo")]
    assert "Exemplo" in guia.vinculos.get().perfil.nome_publico
    assert guia.vinculos.get().perfil.foto
    assert guia.vinculos.get().roteiros.exclude(nome="").count() == 1


@pytest.mark.usefixtures("liberado")
def test_conta_de_exemplo_que_ganhou_senha():
    """Apagar os exemplos, "Conta de exemplo que ganhou senha"."""
    from contas.servicos import redefinir_senha

    carregar()
    nomes = ("exemplo-guia-01", "exemplo-catalogo-01")
    for nome in nomes:
        redefinir_senha(conta("teste-administrador"), conta(nome), "Provisoria-2026-x")
        assert entrar(nome, "Provisoria-2026-x")

    carregar()
    assert all(papeis(conta(nome)) for nome in nomes)
    _, erros = rodar("apagar_exemplos")

    assert not get_user_model().objects.filter(username__in=nomes).exists()
    assert not any(nome in erros for nome in nomes)


@pytest.mark.usefixtures("liberado")
def test_pessoa_que_uma_conta_de_teste_mudou():
    """Apagar os exemplos, "Pessoa cadastrada por uma conta de teste"."""
    from contas.servicos import dar_papel, redefinir_senha, salvar_permissoes

    carregar()
    adm = conta("teste-administrador")
    intocada = criar_pessoa("intocada", ("guia", "turismo"))
    com_papel, com_senha, com_permissao = (
        criar_pessoa(n) for n in ("papel", "senha", "permissao")
    )
    dar_papel(com_papel, "administrador", "turismo", adm)
    redefinir_senha(adm, com_senha, "Provisoria-2026-x")
    salvar_permissoes(
        adm, com_permissao, pode_modelos_3d=True, pode_infografico=False, is_active=True
    )
    # Mexer em outro exemplo não pede conferência.
    redefinir_senha(adm, conta("exemplo-guia-01"), "Provisoria-2026-x")
    mudadas = (com_papel, com_senha, com_permissao)
    antes = [estado(p.username) for p in mudadas]

    _, erros = rodar("apagar_exemplos")

    for pessoa in mudadas:
        assert pessoa.username in erros
        assert conta(pessoa.username).is_active
    assert [estado(p.username) for p in mudadas] == antes
    assert intocada.username not in erros and "exemplo-guia-01" not in erros


@pytest.mark.usefixtures("liberado")
def test_conta_de_teste_sem_papel_desativada_por_uma_pessoa():
    """Contas de teste, "Conta desativada por uma pessoa": mesmo sem papel."""
    carregar()
    conta("teste-admin-turismo").vinculos.all().delete()
    get_user_model().objects.filter(username="teste-admin-turismo").update(
        is_active=False
    )

    for _ in range(2):
        carregar()
        assert not conta("teste-admin-turismo").is_active
        assert papeis(conta("teste-admin-turismo")) == []


def test_slug_que_o_painel_nao_gera():
    """Apagar os exemplos, "Conteúdo de verdade" (design: `exemplo--`)."""
    from django.utils.text import slugify

    from exemplos import dinotour, modelos3d, turismo

    slugs = [
        *turismo.SLUGS_DOS_LOCAIS,
        *turismo.SLUGS_DOS_ROTEIROS,
        turismo.ROTEIRO_PENDENTE,
        *dinotour.SLUGS,
        *(slug for slug, *_ in modelos3d.MODELOS),
    ]
    for slug in slugs:
        assert slug.startswith("exemplo--") and slugify(slug) != slug


# Fora de produção


def test_portal_de_verdade(settings, midia):
    """Fora de produção, "Portal de verdade": recusa e não grava nada."""
    settings.EXEMPLOS = False
    antes = retrato()

    with pytest.raises((CommandError, SystemExit)):
        rodar("carregar_exemplos")

    assert retrato() == antes
    assert no_disco(midia) == set()


# Documentação e imagem


def test_secao_propria_na_documentacao():
    """Design, "Proteção": seção fora do catálogo, com os comandos, as contas e o
    aviso de apagar antes de publicar.
    """
    documento = (RAIZ / "docs" / "desenvolvimento.md").read_text(encoding="utf-8")
    necessarios = (
        *(
            rf"docker compose exec[^\n]* web python manage\.py {c}"
            for c in ("carregar_exemplos", "apagar_exemplos")
        ),
        "teste-administrador",
        "teste-admin-",
        "teste-artesao",
        "teste-guia",
        "teste-modelos-3d",
        "teste-infografico",
        "PORTAL_EXEMPLOS",
        "(?i)antes de publicar",
    )
    proprias = [
        secao
        for secao in re.split(r"(?m)^## ", documento)[1:]
        if "catálogo" not in secao.splitlines()[0].lower()
        and all(re.search(n.removeprefix("(?i)"), secao, re.I) for n in necessarios)
    ]
    assert proprias, "falta a seção dos dados de exemplo"


def test_dockerfile_copia_o_app():
    """Design, "Onde fica": o `Dockerfile` copia a pasta."""
    dockerfile = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"(?m)^COPY exemplos exemplos$", dockerfile)
