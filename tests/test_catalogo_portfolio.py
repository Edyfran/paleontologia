"""Mudança add-catalogo-artesaos, issue #5: portfólio, aprovação, fila e log.

Requisitos "Um portfólio por categoria", "Conteúdo do portfólio", "Portfólio
passa por aprovação" e "Edição por categoria no painel". Os arquivos e o
processamento das imagens estão em test_catalogo_imagens.py.
"""

import copy
import html
import json
import re
import uuid

import pytest
from conftest import (
    ANTES,
    VARIAS_CONEXOES,
    arquivo_enviado,
    arquivos_no_banco,
    arquivos_no_disco,
    artesao_com_portfolio,
    categoria,
    com_imagens,
    conferir_arquivos,
    criar_portfolio,
    decidir,
    efetivando,
    em_paralelo,
    enviar_portfolio,
    envio_pendente,
    itens_do_log,
    pede_login,
    perfil_de,
    perfil_publicado,
    personagem,
    retrato,
    tela_do_portfolio,
    tem_erro,
    texto_visivel,
    vinculo_de,
)
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

FILA = "/painel/aprovacoes/"
REPETIDA = "Você já tem um portfólio nesta categoria."
LINK = "https://exemplo.org/loja"


def base(vinculo):
    return f"/painel/portfolio/{vinculo.pk}/"


def portfolios():
    from catalogo.models import Portfolio

    return list(
        Portfolio.objects.order_by("pk").values(
            "vinculo_id", "categoria_id", "descricao", "links", "foto", "imagens"
        )
    )


def envios():
    from aprovacao.models import Envio

    return Envio.objects


def conteudo(portfolio):
    portfolio.refresh_from_db()
    return portfolio.descricao, portfolio.links, portfolio.imagens


def pagina_de(client, endereco):
    resposta = client.get(endereco)
    assert resposta.status_code == 200, resposta.status_code
    return html.unescape(resposta.content.decode())


def nada_enviado(resposta):
    assert resposta.status_code == 200, resposta.status_code
    assert not envios().exists()


# Criar portfólio.


def test_segunda_categoria(client):
    """Um portfólio por categoria, "Segunda categoria": os dois no mesmo vínculo."""
    _, croche = artesao_com_portfolio(client)
    tecido = categoria("Tecido")
    novo = base(croche.vinculo) + "novo/"

    resposta = client.post(novo, {"categoria": "tecido"})

    assert resposta.status_code == 302
    assert resposta["Location"].endswith(f"{base(croche.vinculo)}?categoria=tecido")
    assert [(p["vinculo_id"], p["categoria_id"]) for p in portfolios()] == [
        (croche.vinculo_id, croche.categoria_id),
        (croche.vinculo_id, tecido.pk),
    ]
    vazio = {"descricao": "", "links": [], "foto": "", "imagens": []}
    assert portfolios()[1] | vazio == portfolios()[1]
    assert not envios().exists()
    item = f"{croche.vinculo.usuario.username} (portfólio de Tecido)"
    assert itens_do_log() == [("criou", item, "", "artesaos")]


def test_categoria_repetida(client):
    """Um portfólio por categoria, "Categoria repetida": recusa e explica."""
    _, croche = artesao_com_portfolio(client)

    resposta = client.post(base(croche.vinculo) + "novo/", {"categoria": "croche"})

    assert resposta.status_code == 200
    assert REPETIDA in html.unescape(resposta.content.decode())
    assert len(portfolios()) == 1
    assert itens_do_log() == []


def test_outro_artesao_usa_a_mesma_categoria(client):
    """Um portfólio por categoria (design: único por vínculo e categoria)."""
    _, primeiro = artesao_com_portfolio()
    outro = personagem("outro_artesao")
    client.force_login(outro)
    vinculo = vinculo_de(outro, "artesaos")

    resposta = client.post(base(vinculo) + "novo/", {"categoria": "croche"})

    assert resposta.status_code == 302
    assert len(portfolios()) == 2


@pytest.mark.parametrize("valor", ["", "nao-existe", "999999"])
def test_portfolio_em_categoria_que_nao_existe(client, valor):
    """Um portfólio por categoria (design: `categoria` é o slug de uma existente)."""
    _, croche = artesao_com_portfolio(client)

    resposta = client.post(base(croche.vinculo) + "novo/", {"categoria": valor})

    assert resposta.status_code == 200
    assert len(portfolios()) == 1


def test_portfolio_nao_nasce_por_get(client):
    """Um portfólio por categoria (CLAUDE.md: nada é criado por GET)."""
    _, croche = artesao_com_portfolio(client)
    categoria("Tecido")

    client.get(base(croche.vinculo) + "novo/", {"categoria": "tecido"})

    assert len(portfolios()) == 1


@VARIAS_CONEXOES
def test_portfolio_criado_duas_vezes_ao_mesmo_tempo():
    """Um portfólio por categoria, "Categoria repetida": pedidos em paralelo."""
    usuario = personagem("artesao")
    vinculo = vinculo_de(usuario, "artesaos")
    categoria()
    clientes = [Client(raise_request_exception=False) for _ in range(4)]
    for client in clientes:
        client.force_login(usuario)

    codigos = em_paralelo(
        lambda c: c.post(base(vinculo) + "novo/", {"categoria": "croche"}).status_code,
        clientes,
        4,
    )

    assert sorted(codigos) == [200, 200, 200, 302]
    assert len(portfolios()) == 1


# Permissões.


@pytest.mark.parametrize(
    "quem",
    [
        "outro_artesao",
        "guia",
        "sem_papel",
        "com_modelos_3d",
        "adm_artesaos",
        "adm_turismo",
        "portal",
    ],
)
def test_portfolio_de_outra_pessoa(client, quem):
    """Edição por categoria no painel (design: só o dono do vínculo)."""
    _, croche = artesao_com_portfolio()
    categoria("Tecido")
    client.force_login(personagem(quem))
    antes = portfolios(), retrato()

    tela = tela_do_portfolio(croche)
    for endereco in (base(croche.vinculo), tela, base(croche.vinculo) + "novo/"):
        assert client.get(endereco).status_code == 403, endereco
    assert enviar_portfolio(client, croche).status_code == 403
    novo = client.post(base(croche.vinculo) + "novo/", {"categoria": "tecido"})

    assert novo.status_code == 403
    assert (portfolios(), retrato()) == antes


def test_portfolio_sem_login(client):
    """Edição por categoria no painel (design: só o dono do vínculo)."""
    _, croche = artesao_com_portfolio()
    antes = portfolios()
    novo = base(croche.vinculo) + "novo/"

    for endereco in (tela_do_portfolio(croche), novo):
        pede_login(client.get(endereco), endereco)
        pede_login(client.post(endereco, {"descricao": "x"}), endereco)

    assert portfolios() == antes


@pytest.mark.parametrize(
    "quem, slug",
    [("guia", "turismo"), ("artesao_guia", "turismo"), ("adm_artesaos", "artesaos")],
)
def test_portfolio_em_vinculo_que_nao_e_de_artesao(client, quem, slug):
    """Edição por categoria no painel (design: portfólio é de vínculo de artesão)."""
    categoria()
    usuario = personagem(quem)
    client.force_login(usuario)
    vinculo = vinculo_de(usuario, slug)

    assert client.get(base(vinculo)).status_code in (403, 404)
    resposta = client.post(base(vinculo) + "novo/", {"categoria": "croche"})

    assert resposta.status_code in (403, 404)
    assert portfolios() == []


def test_portfolio_sem_csrf():
    """Portfólio passa por aprovação (CLAUDE.md: alteração só com o token)."""
    client = Client(enforce_csrf_checks=True)
    _, croche = artesao_com_portfolio(client)
    categoria("Tecido")

    assert enviar_portfolio(client, croche).status_code == 403
    novo = client.post(base(croche.vinculo) + "novo/", {"categoria": "tecido"})

    assert novo.status_code == 403
    assert len(portfolios()) == 1
    assert not envios().exists()


# Painel do artesão.


def test_troca_de_categoria(client):
    """Edição por categoria no painel, "Troca de categoria"."""
    usuario = personagem("artesao")
    client.force_login(usuario)
    vinculo = vinculo_de(usuario, "artesaos")
    perfil_de(vinculo, **ANTES)
    # A de nome maior é criada antes, para a ordem não sair de graça.
    tecido = criar_portfolio(vinculo, categoria("Tecido"), descricao="Só de tecido")
    croche = criar_portfolio(vinculo, categoria(), descricao="Só de crochê")

    primeira = pagina_de(client, base(vinculo))
    segunda = pagina_de(client, tela_do_portfolio(tecido))

    assert "Só de crochê" in primeira and "Só de tecido" not in primeira
    assert "Só de tecido" in segunda and "Só de crochê" not in segunda
    for pagina in (primeira, segunda):
        assert ANTES["nome_publico"] in pagina
        assert ANTES["apresentacao"] in pagina
        assert f'href="/painel/perfil/{vinculo.pk}/"' in pagina
        assert "Crochê" in pagina and "Tecido" in pagina

    enviar_portfolio(client, tecido, "Tecido novo")

    assert envio_pendente(tecido).dados["descricao"] == "Tecido novo"
    assert not envios().exclude(alvo_id=tecido.pk).exists()
    assert conteudo(croche)[0] == "Só de crochê"
    assert perfil_publicado(vinculo) == (ANTES["nome_publico"], ANTES["apresentacao"])


@pytest.mark.parametrize("slug", ["tecido", "nao-existe"])
def test_categoria_sem_portfolio(client, slug):
    """Edição por categoria no painel (design: 404 sem portfólio na categoria)."""
    _, croche = artesao_com_portfolio(client)
    categoria("Tecido")
    endereco = f"{base(croche.vinculo)}?categoria={slug}"

    assert client.get(endereco).status_code == 404
    assert client.post(endereco, {"descricao": "x"}).status_code == 404
    assert len(portfolios()) == 1
    assert not envios().exists()


def test_sem_nenhum_portfolio_convida_a_criar(client):
    """Edição por categoria no painel (design: convida a criar)."""
    usuario = personagem("artesao")
    client.force_login(usuario)
    vinculo = vinculo_de(usuario, "artesaos")
    categoria()

    assert base(vinculo) + "novo/" in pagina_de(client, base(vinculo))


def test_formulario_do_portfolio(client):
    """Conteúdo do portfólio (design: campos do formulário)."""
    _, croche = artesao_com_portfolio(client)
    (uma,) = com_imagens(client, croche)

    pagina = pagina_de(client, tela_do_portfolio(croche))

    assert 'enctype="multipart/form-data"' in pagina
    nomes = ["descricao", "links", "foto-arquivo", "csrfmiddlewaretoken"]
    nomes += [f"imagem-{uma}-descricao", f"imagem-{uma}-remover"]
    nomes += [f"nova-{n}-{c}" for n in (1, 2, 3) for c in ("arquivo", "descricao")]
    for nome in nomes:
        assert f'name="{nome}"' in pagina, nome
    assert 'name="nova-4-arquivo"' not in pagina
    # A marcação de principal deixou de existir; sem foto, não há o que remover.
    assert 'name="principal"' not in pagina
    assert 'name="foto-remover"' not in pagina
    assert f"/painel/imagens/{uma}/" in pagina


# Conteúdo, limites e links.


def test_imagem_com_descricao(client):
    """Conteúdo do portfólio, "Imagem com descrição": guarda as duas coisas."""
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(
        client,
        croche,
        "Bolsas",
        f"{LINK}\r\n\r\nhttp://exemplo.net/x\r\n",
        nova_1=arquivo_enviado(),
        nova_2=arquivo_enviado(),
        nova_2_descricao="Bolsa azul",
        nova_3_descricao="sem arquivo, é ignorada",
    )
    assert resposta.status_code == 302
    decidir(croche)

    descricao, links, imagens = conteudo(croche)
    assert (descricao, links) == ("Bolsas", [LINK, "http://exemplo.net/x"])
    assert [i["descricao"] for i in imagens] == ["", "Bolsa azul"]
    assert set(imagens[0]) == {"id", "descricao"}


@pytest.mark.parametrize(
    "descricao, links",
    [
        ("d" * 2000, ""),
        ("ok", "\n".join(f"{LINK}/{n}" for n in range(5))),
        ("ok", "https://exemplo.org/" + "a" * 280),
    ],
    ids=["descricao", "cinco-links", "link-de-300"],
)
def test_textos_no_limite(client, descricao, links):
    """Conteúdo do portfólio (design: 2.000, 5 links e 300 caracteres)."""
    _, croche = artesao_com_portfolio(client)

    assert enviar_portfolio(client, croche, descricao, links).status_code == 302

    dados = envio_pendente(croche).dados
    assert dados["descricao"] == descricao
    assert dados["links"] == links.split()
    assert (dados["foto"], dados["imagens"]) == ("", [])


@pytest.mark.parametrize(
    "campos",
    [
        {"descricao": ""},
        {"descricao": "   "},
        {"descricao": "d" * 2001},
        {"links": "\n".join(f"{LINK}/{n}" for n in range(6))},
        {"links": "https://exemplo.org/" + "a" * 281},
        {"links": "javascript:alert(1)"},
        {"links": "JavaScript://exemplo.org/%0Aalert(1)"},
        {"links": "data:text/html,<script>alert(1)</script>"},
        {"links": "vbscript:msgbox(1)"},
        {"links": "file:///etc/hosts"},
        {"links": "ftp://exemplo.org/a"},
        {"links": "mailto:alguem@exemplo.org"},
        {"links": f"{LINK}\njavascript:alert(1)"},
        {"nova_1_descricao": "d" * 301},
    ],
    ids=lambda c: f"{next(iter(c))}-{next(iter(c.values()))[:24]!r}",
)
def test_textos_e_links_recusados(client, midia, campos):
    """Conteúdo do portfólio (design: limites e só links `http` e `https`)."""
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(client, croche, nova_1=arquivo_enviado(), **campos)

    nada_enviado(resposta)
    assert tem_erro(resposta)
    conferir_arquivos(midia, [])


def test_descricao_de_imagem_existente_longa(client):
    """Conteúdo do portfólio (design: descrição da imagem até 300)."""
    _, croche = artesao_com_portfolio(client)
    (uma,) = com_imagens(client, croche)
    campo = f"imagem-{uma}-descricao"

    nada = client.post(tela_do_portfolio(croche), {"descricao": "x", campo: "d" * 301})
    assert nada.status_code == 200
    assert not envios().filter(situacao="pendente").exists()

    certo = client.post(tela_do_portfolio(croche), {"descricao": "x", campo: "d" * 300})
    assert certo.status_code == 302
    assert envio_pendente(croche).dados["imagens"][0]["descricao"] == "d" * 300


# Aprovação.


def test_envio_e_aprovacao(client):
    """Portfólio passa por aprovação, "Envio e aprovação"."""
    usuario, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche, "Primeira", LINK)
    decidir(croche)

    enviar_portfolio(client, croche, "Segunda", nova_1=arquivo_enviado())

    assert conteudo(croche) == ("Primeira", [LINK], [])
    envio = envio_pendente(croche)
    assert (envio.autor, envio.secao.slug) == (usuario, "artesaos")
    assert set(envio.dados) == {"descricao", "links", "foto", "imagens"}
    pagina = pagina_de(client, tela_do_portfolio(croche))
    assert "Segunda" in pagina and "Primeira" not in pagina

    admin = Client()
    admin.force_login(personagem("adm_artesaos"))
    resposta = admin.post(f"{FILA}{envio.pk}/aprovar/")

    assert resposta.status_code == 302
    descricao, links, imagens = conteudo(croche)
    assert (descricao, links, len(imagens)) == ("Segunda", [], 1)


@pytest.mark.parametrize("quem", ["artesao", "outro_artesao", "guia", "adm_turismo"])
def test_quem_nao_aprova(client, quem):
    """Portfólio passa por aprovação, "Envio e aprovação": só quem administra."""
    usuario, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche)
    envio = envio_pendente(croche)
    if quem != "artesao":
        client.force_login(personagem(quem))

    for acao in ("aprovar", "recusar"):
        assert client.post(f"{FILA}{envio.pk}/{acao}/").status_code == 403

    assert envio_pendente(croche).pk == envio.pk
    assert conteudo(croche) == ("", [], [])


def test_reenvio_substitui(client):
    """Portfólio passa por aprovação (design: um envio novo substitui o pendente)."""
    _, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche, "Uma")
    antigo = envio_pendente(croche)

    enviar_portfolio(client, croche, "Outra")

    assert envios().count() == 1
    novo = envio_pendente(croche)
    assert novo.pk != antigo.pk and novo.dados["descricao"] == "Outra"


def test_recusa_volta_ao_aprovado(client):
    """Portfólio passa por aprovação (design: a recusa não muda o que vale)."""
    _, croche = artesao_com_portfolio(client)
    enviar_portfolio(client, croche, "Aprovada")
    decidir(croche)
    enviar_portfolio(client, croche, "Recusada")

    decidir(croche, "recusar")

    assert conteudo(croche) == ("Aprovada", [], [])
    pagina = pagina_de(client, tela_do_portfolio(croche))
    assert "Aprovada" in pagina and "Recusada" not in pagina


# Imagens do portfólio: manter, remover e limites.


def resumo(portfolio):
    return [
        (i["id"], i["descricao"]) for i in envio_pendente(portfolio).dados["imagens"]
    ]


def tres(client, portfolio):
    return com_imagens(client, portfolio, 3)


def test_campos_ausentes_mantem_a_imagem(client):
    """Conteúdo do portfólio (design: sem os campos, a imagem fica como está)."""
    _, croche = artesao_com_portfolio(client)
    a, b = com_imagens(client, croche, 2)
    enviar_portfolio(client, croche, **{f"imagem-{b}-descricao": "Do meio"})

    # Parte do pendente, e não do aprovado; a nova entra no fim.
    enviar_portfolio(client, croche, nova_1=arquivo_enviado())

    imagens = resumo(croche)
    assert imagens[:2] == [(a, ""), (b, "Do meio")]
    assert imagens[2][0] not in (a, b)
    assert [i["id"] for i in conteudo(croche)[2]] == [a, b]


@pytest.mark.parametrize("remover", ["a", "b", "c", "ab"])
def test_remover_mantem_a_ordem(client, remover):
    """Conteúdo do portfólio (design: a lista fica na ordem de exibição)."""
    _, croche = artesao_com_portfolio(client)
    ids = dict(zip("abc", tres(client, croche), strict=True))
    campos = {f"imagem-{ids[n]}-remover": "on" for n in remover}

    assert enviar_portfolio(client, croche, **campos).status_code == 302

    assert [i[0] for i in resumo(croche)] == [ids[n] for n in "abc" if n not in remover]


def test_remover_todas(client):
    """Conteúdo do portfólio (design: o portfólio pode ficar sem imagens)."""
    _, croche = artesao_com_portfolio(client)
    (uma,) = com_imagens(client, croche)

    enviar_portfolio(client, croche, **{f"imagem-{uma}-remover": "on"})

    assert resumo(croche) == []
    assert len(conteudo(croche)[2]) == 1


@pytest.mark.parametrize("com_foto", [False, True], ids=["sem-foto", "com-foto"])
def test_quarta_foto(client, midia, com_foto):
    """Conteúdo do portfólio, "Quarta foto": recusa e explica o limite."""
    _, croche = artesao_com_portfolio(client)
    if com_foto:
        enviar_portfolio(client, croche, foto=arquivo_enviado())
    ids = tres(client, croche)
    if com_foto:
        ids.append(croche.foto)

    demais = enviar_portfolio(client, croche, nova_1=arquivo_enviado())

    assert demais.status_code == 200
    assert tem_erro(demais)
    assert re.search(r"máximo\D{0,10}(3|três)", texto_visivel(demais))
    assert not envios().filter(situacao="pendente").exists()
    conferir_arquivos(midia, ids)

    troca = enviar_portfolio(
        client,
        croche,
        nova_1=arquivo_enviado(),
        **{f"imagem-{ids[0]}-remover": "on"},
    )
    assert troca.status_code == 302
    assert len(resumo(croche)) == 3


# A foto do artesão.


def tres_novas():
    return {f"nova_{n}": arquivo_enviado() for n in (1, 2, 3)}


def foto_e_tres(client, portfolio):
    """Foto e três produtos aprovados. Devolve (foto, [produtos])."""
    resposta = enviar_portfolio(
        client, portfolio, foto=arquivo_enviado(), **tres_novas()
    )
    assert resposta.status_code == 302, resposta.status_code
    decidir(portfolio)
    return portfolio.foto, [i["id"] for i in portfolio.imagens]


def test_foto_do_artesao(client, midia):
    """Conteúdo do portfólio, "Foto do artesão": as quatro vão juntas."""
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(client, croche, foto=arquivo_enviado(), **tres_novas())

    assert resposta.status_code == 302
    dados = envio_pendente(croche).dados
    ids = [dados["foto"], *(i["id"] for i in dados["imagens"])]
    assert len(dados["imagens"]) == 3 and len(set(ids)) == 4
    assert envios().count() == 1
    croche.refresh_from_db()
    assert (croche.foto, croche.imagens) == ("", [])
    conferir_arquivos(midia, ids)

    decidir(croche)

    assert croche.foto == dados["foto"]
    assert croche.imagens == dados["imagens"]
    conferir_arquivos(midia, ids)


def test_formulario_com_foto(client):
    """Conteúdo do portfólio (design: `foto-remover` e o aviso de foto pública)."""
    _, croche = artesao_com_portfolio(client)
    foto, _ = foto_e_tres(client, croche)

    resposta = client.get(tela_do_portfolio(croche))

    pagina = resposta.content.decode()
    for nome in ("foto-arquivo", "foto-remover"):
        assert f'name="{nome}"' in pagina, nome
    assert f"/painel/imagens/{foto}/" in pagina
    assert "públic" in texto_visivel(resposta)


def test_sem_os_campos_a_foto_fica(client, midia):
    """Conteúdo do portfólio, "Foto do artesão" (design: fica como está)."""
    _, croche = artesao_com_portfolio(client)
    foto, ids = foto_e_tres(client, croche)

    assert enviar_portfolio(client, croche, "Só o texto").status_code == 302

    assert envio_pendente(croche).dados["foto"] == foto
    decidir(croche)
    assert croche.foto == foto
    conferir_arquivos(midia, [foto, *ids])


@pytest.mark.parametrize("como", ["trocar", "remover"])
def test_trocar_e_remover_a_foto(client, midia, como):
    """Conteúdo do portfólio (design: arquivo novo troca; `foto-remover` tira)."""
    _, croche = artesao_com_portfolio(client)
    foto, ids = foto_e_tres(client, croche)
    campos = {"foto": arquivo_enviado()} if como == "trocar" else {"foto_remover": "on"}

    assert enviar_portfolio(client, croche, **campos).status_code == 302

    nova = envio_pendente(croche).dados["foto"]
    assert nova != foto
    assert bool(nova) == (como == "trocar")
    assert [i[0] for i in resumo(croche)] == ids
    croche.refresh_from_db()
    assert croche.foto == foto
    decidir(croche)
    assert croche.foto == nova
    conferir_arquivos(midia, [*ids, *([nova] if nova else [])])


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
def test_envio_antigo_sem_foto(client, midia, acao):
    """Conteúdo do portfólio (design: envio pendente antigo sem `foto`)."""
    from aprovacao import servicos

    usuario, croche = artesao_com_portfolio(client)
    foto, ids = foto_e_tres(client, croche)
    antigo = {"descricao": "Antigo", "links": [], "imagens": croche.imagens}
    with efetivando():
        servicos.enviar(usuario, croche, croche.vinculo.secao, antigo)
    conferir_arquivos(midia, [foto, *ids])

    decidir(croche, acao)

    assert croche.foto == foto
    conferir_arquivos(midia, [foto, *ids])


def test_formulario_sobre_envio_antigo_sem_foto(client, midia):
    """Conteúdo do portfólio (design: o envio sem `foto` não tira a aprovada)."""
    from aprovacao import servicos

    usuario, croche = artesao_com_portfolio(client)
    foto, ids = foto_e_tres(client, croche)
    antigo = {"descricao": "Antigo", "links": [], "imagens": croche.imagens}
    servicos.enviar(usuario, croche, croche.vinculo.secao, antigo)

    assert f"/painel/imagens/{foto}/" in pagina_de(client, tela_do_portfolio(croche))
    assert enviar_portfolio(client, croche, "De novo").status_code == 302
    decidir(croche)

    assert (croche.descricao, croche.foto) == ("De novo", foto)
    conferir_arquivos(midia, [foto, *ids])


# A migração das imagens antigas.


@VARIAS_CONEXOES
def test_migracao_das_imagens(midia):
    """Conteúdo do portfólio (design: a principal na frente, sem a marcação,
    e as três primeiras, no portfólio e nos envios pendentes; o que saiu dos dois
    é apagado do banco e do disco; dá para voltar atrás).
    """
    from django.contrib.contenttypes.models import ContentType
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    from aprovacao.models import Envio
    from catalogo.models import Portfolio

    pessoas = [personagem("artesao") for _ in range(2)]
    vinculos = [vinculo_de(p, "artesaos") for p in pessoas]

    def antigas(quantas, principal):
        return [
            {"id": str(uuid.uuid4()), "descricao": f"d{n}", "principal": n == principal}
            for n in range(quantas)
        ]

    def novas(itens, *ordem):
        return [{c: itens[n][c] for c in ("id", "descricao")} for n in ordem]

    no_ar, proposta, poucas = antigas(5, 3), antigas(4, 2), antigas(2, 1)
    executor = MigrationExecutor(connection)
    finais = executor.loader.graph.leaf_nodes()
    try:
        antigo = [("catalogo", "0001_initial")]
        executor.migrate(antigo)
        apps = executor.loader.project_state(antigo).apps
        Categoria = apps.get_model("catalogo", "Categoria")
        Antigo = apps.get_model("catalogo", "Portfolio")
        cat = Categoria.objects.create(nome="Barro", slug="barro")
        um, outro = (
            Antigo.objects.create(
                vinculo_id=v.pk, categoria_id=cat.pk, descricao="x", imagens=itens
            )
            for v, itens in zip(vinculos, (no_ar, poucas), strict=True)
        )
        (midia / "portfolios").mkdir(parents=True, exist_ok=True)
        ArquivoAntigo = apps.get_model("catalogo", "Arquivo")
        # O item 4 do que está no ar saiu, mas a proposta pendente o usa.
        proposta[0]["id"] = no_ar[4]["id"]
        for dono, itens in ((um, no_ar), (um, proposta[1:]), (outro, poucas)):
            for item in itens:
                nome = f"portfolios/{item['id']}.jpg"
                (midia / nome).write_bytes(b"jpg")
                ArquivoAntigo.objects.create(
                    pk=item["id"], portfolio_id=dono.pk, arquivo=nome
                )
        Envio.objects.create(
            autor=pessoas[0],
            secao=vinculos[0].secao,
            tipo=ContentType.objects.get_for_model(Portfolio),
            alvo_id=um.pk,
            dados={"descricao": "y", "links": [], "imagens": proposta},
        )
    finally:
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(finais)

    um, outro = (Portfolio.objects.get(pk=p.pk) for p in (um, outro))
    assert um.imagens == novas(no_ar, 3, 0, 1)
    assert outro.imagens == novas(poucas, 1, 0)
    assert um.foto == outro.foto == ""
    dados = Envio.pendentes.get().dados
    assert dados["imagens"] == novas(proposta, 2, 0, 1)
    assert (dados["descricao"], dados["links"]) == ("y", [])
    ficam = {i["id"] for i in um.imagens + outro.imagens + dados["imagens"]}
    assert set(arquivos_no_banco()) == ficam
    assert {c.stem for c in arquivos_no_disco(midia)} == ficam

    try:
        MigrationExecutor(connection).migrate(antigo)
        with connection.cursor() as cursor:
            cursor.execute("SELECT imagens FROM catalogo_portfolio ORDER BY id")
            voltou = [json.loads(linha[0]) for linha in cursor.fetchall()]
        marcas = [[i["principal"] for i in itens] for itens in voltou]
        assert marcas == [[True, False, False], [True, False]]
        voltou = Envio.pendentes.get().dados["imagens"]
        assert [i["principal"] for i in voltou] == [True, False, False]
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(finais)


@pytest.mark.parametrize("campo", ["descricao", "remover"])
def test_imagem_que_sumiu(client, midia, campo):
    """Portfólio passa por aprovação (design: outra aba mudou; recarregar)."""
    _, croche = artesao_com_portfolio(client)
    (uma,) = com_imagens(client, croche)
    enviar_portfolio(client, croche, nova_1=arquivo_enviado())
    sumida = resumo(croche)[1][0]
    # A outra aba tira a imagem que esta ainda mostra.
    enviar_portfolio(client, croche, "Outra aba", **{f"imagem-{sumida}-remover": "on"})

    resposta = enviar_portfolio(
        client,
        croche,
        "Aba velha",
        nova_1=arquivo_enviado(),
        **{f"imagem-{sumida}-{campo}": "on"},
    )

    assert resposta.status_code == 200
    assert "recarreg" in resposta.content.decode().lower()
    assert envio_pendente(croche).dados["descricao"] == "Outra aba"
    conferir_arquivos(midia, [uma])


def test_imagem_de_outro_portfolio_no_formulario(client):
    """Portfólio passa por aprovação (design: todo `id` é daquele portfólio)."""
    outro_cliente = Client()
    _, alheio = artesao_com_portfolio(outro_cliente, "outro_artesao")
    (deles,) = com_imagens(outro_cliente, alheio)
    _, croche = artesao_com_portfolio(client, cat=categoria("Tecido"))

    enviar_portfolio(client, croche, **{f"imagem-{deles}-descricao": "minha"})

    for envio in envios().filter(situacao="pendente"):
        assert envio.dados["imagens"] == []
    assert conteudo(alheio)[2][0]["descricao"] == ""


# O serviço de aprovação confere o conjunto, venha de onde vier.


def estragar(dados, caso, alheia):
    imagens = dados["imagens"]
    trocas = {
        "id de outro portfólio": lambda: imagens[1].update(id=alheia),
        "id inexistente": lambda: imagens[1].update(id=str(uuid.uuid4())),
        "id que não é uuid": lambda: imagens[1].update(id="x"),
        "id de outro tipo": lambda: imagens[1].update(id=7),
        "marcação antiga": lambda: imagens[0].update(principal=True),
        "imagem repetida": lambda: imagens[1].update(id=imagens[0]["id"]),
        "foto repetida nas imagens": lambda: dados.update(foto=imagens[0]["id"]),
        "foto de outro portfólio": lambda: dados.update(foto=alheia),
        "foto inexistente": lambda: dados.update(foto=str(uuid.uuid4())),
        "foto que não é uuid": lambda: dados.update(foto="x"),
        "foto de outro tipo": lambda: dados.update(foto=7),
        "descrição de outro tipo": lambda: imagens[0].update(descricao=3),
        "descrição longa": lambda: imagens[0].update(descricao="d" * 301),
        "chave extra": lambda: imagens[0].update(arquivo="../x"),
        "chave que falta": lambda: imagens[0].pop("descricao"),
        "item de outro tipo": lambda: imagens.append("x"),
        "imagens de outro tipo": lambda: dados.update(imagens="x"),
        "imagens em dicionário": lambda: dados.update(imagens={"a": 1}),
        "quatro imagens": lambda: imagens.extend(
            {**imagens[1], "id": str(uuid.uuid4())} for _ in range(2)
        ),
        "descrição vazia": lambda: dados.update(descricao=""),
        "portfólio longo": lambda: dados.update(descricao="d" * 2001),
        "seis links": lambda: dados.update(links=[LINK] * 6),
        "link javascript": lambda: dados.update(links=["javascript:alert(1)"]),
        "link longo": lambda: dados.update(links=[LINK + "a" * 300]),
        "link de outro tipo": lambda: dados.update(links=[1]),
        "links em texto": lambda: dados.update(links=LINK),
        "campo que não aceita envio": lambda: dados.update(categoria=1),
    }
    trocas[caso]()


CASOS = [
    "id de outro portfólio", "id inexistente", "id que não é uuid",
    "id de outro tipo", "marcação antiga", "imagem repetida",
    "foto repetida nas imagens", "foto de outro portfólio", "foto inexistente",
    "foto que não é uuid", "foto de outro tipo",
    "descrição de outro tipo", "descrição longa",
    "chave extra", "chave que falta", "item de outro tipo",
    "imagens de outro tipo", "imagens em dicionário", "quatro imagens",
    "descrição vazia", "portfólio longo", "seis links", "link javascript",
    "link longo", "link de outro tipo", "links em texto",
    "campo que não aceita envio",
]  # fmt: skip


@pytest.fixture
def conjunto(client, midia):
    """Um portfólio com duas imagens aprovadas e um conteúdo válido para ele."""
    outro_cliente = Client()
    _, alheio = artesao_com_portfolio(outro_cliente, "outro_artesao")
    (deles,) = com_imagens(outro_cliente, alheio)
    usuario, croche = artesao_com_portfolio(client, cat=categoria("Tecido"))
    ids = com_imagens(client, croche, 2)
    dados = {
        "descricao": "Válida",
        "links": [LINK],
        "foto": "",
        "imagens": croche.imagens,
    }
    return usuario, croche, copy.deepcopy(dados), deles, [deles, *ids]


@pytest.mark.parametrize("caso", [None, *CASOS])
def test_servico_confere_o_conjunto(conjunto, midia, caso):
    """Portfólio passa por aprovação (design: conferência do conjunto no envio)."""
    from aprovacao import servicos

    usuario, croche, dados, alheia, ids = conjunto
    secao = croche.vinculo.secao
    if caso is None:
        servicos.enviar(usuario, croche, secao, dados)
        assert envio_pendente(croche).dados == dados
        return
    estragar(dados, caso, alheia)
    antes = retrato()

    with pytest.raises((ValueError, ValidationError, PermissionDenied)):
        servicos.enviar(usuario, croche, secao, dados)

    assert retrato() == antes
    conferir_arquivos(midia, ids)


@pytest.mark.parametrize(
    "caso",
    [
        "id de outro portfólio",
        "foto repetida nas imagens",
        "chave extra",
        "link javascript",
    ],
)
def test_servico_confere_de_novo_na_aprovacao(client, conjunto, midia, caso):
    """Portfólio passa por aprovação (design: conferência também ao aprovar)."""
    from aprovacao import servicos

    usuario, croche, dados, alheia, ids = conjunto
    servicos.enviar(usuario, croche, croche.vinculo.secao, dados)
    envio = envio_pendente(croche)
    estragar(dados, caso, alheia)
    envios().filter(pk=envio.pk).update(dados=dados)
    antes = portfolios()
    client.force_login(personagem("adm_artesaos"))

    resposta = client.post(f"{FILA}{envio.pk}/aprovar/")

    assert resposta.status_code == 302
    assert envio_pendente(croche).pk == envio.pk
    assert portfolios() == antes
    conferir_arquivos(midia, ids)


# Fila e log.


def test_fila_mostra_categoria_links_foto_e_miniaturas(client):
    """Portfólio passa por aprovação (design: fila com o que está no ar e o novo)."""
    _, croche = artesao_com_portfolio(client)
    enviar_portfolio(
        client, croche, "No ar", f"{LINK}/no-ar",
        nova_1=arquivo_enviado(), nova_1_descricao="Legenda no ar",
        foto=arquivo_enviado(),
    )  # fmt: skip
    decidir(croche)
    velha, foto_no_ar = croche.imagens[0]["id"], croche.foto
    enviar_portfolio(
        client, croche, "Proposta", f"{LINK}/proposto",
        nova_1=arquivo_enviado(), nova_1_descricao="Legenda proposta",
        foto=arquivo_enviado(), **{f"imagem-{velha}-remover": "on"},
    )  # fmt: skip
    nova = resumo(croche)[0][0]
    foto_nova = envio_pendente(croche).dados["foto"]
    client.force_login(personagem("adm_artesaos"))

    pagina = pagina_de(client, FILA)

    for texto in (
        "Crochê", "No ar", "Proposta", f"{LINK}/no-ar", f"{LINK}/proposto",
        "Legenda no ar", "Legenda proposta",
    ):  # fmt: skip
        assert texto in pagina, texto
    for uma in (velha, nova, foto_no_ar, foto_nova):
        assert f'src="/painel/imagens/{uma}/"' in pagina


def test_fila_escapa_o_html(client):
    """Portfólio passa por aprovação (design: a fila não executa o que foi escrito)."""
    _, croche = artesao_com_portfolio(client)
    enviar_portfolio(
        client, croche, "<script>alert('d')</script>",
        nova_1=arquivo_enviado(), nova_1_descricao='"><script>alert("i")</script>',
    )  # fmt: skip
    envio = envio_pendente(croche)
    envio.dados["links"] = ['https://exemplo.org/"><script>alert("l")</script>']
    envio.save(update_fields=["dados"])
    client.force_login(personagem("adm_artesaos"))

    for momento in ("proposto", "no ar"):
        resposta = client.get(FILA)
        assert resposta.status_code == 200, momento
        pagina = resposta.content.decode()
        assert "<script>alert" not in pagina, momento
        assert "&lt;script&gt;alert" in pagina, momento
        if momento == "proposto":
            envio.alvo.__class__.objects.filter(pk=croche.pk).update(**envio.dados)


@pytest.mark.parametrize(
    "acao, feito", [("aprovar", "aprovou"), ("recusar", "recusou")]
)
def test_log_do_envio_e_da_decisao(client, acao, feito):
    """Portfólio passa por aprovação (design: tabela do log)."""
    usuario, croche = artesao_com_portfolio(client)

    enviar_portfolio(client, croche, "Texto secreto", LINK)
    decidir(croche, acao)

    item = f"{usuario.username} (portfólio de Crochê)"
    enviou, decidiu = itens_do_log()
    assert (enviou[0], enviou[1], enviou[3]) == ("enviou", item, "artesaos")
    assert (decidiu[0], decidiu[1], decidiu[3]) == (feito, item, "artesaos")
    assert enviou[2], "o envio diz os campos que mudam"
    if acao == "aprovar":
        assert sorted(decidiu[2].split(", ")) == sorted(enviou[2].split(", "))
    for registro in (enviou, decidiu):
        assert "Texto secreto" not in registro[2] and LINK not in registro[2]
