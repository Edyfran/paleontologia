"""Mudança add-catalogo-artesaos, issue #6: páginas públicas e imagens.

Requisito "Página pública da categoria".
"""

import html
import re
import uuid

import pytest
from conftest import (
    arquivo_enviado,
    artesao_com_portfolio,
    artesao_no_site,
    categoria_com_cor,
    com_imagens,
    criar_portfolio,
    decidir,
    efetivando,
    enviar_perfil,
    enviar_portfolio,
    envio_pendente,
    foto_no_ar,
    imagem_no_ar,
    novo_guia,
    perfil_de,
    personagem,
    texto_visivel,
    textos_de,
    vinculo_de,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

LISTA = "/artesanato/"
COMPLETO = "/artesanato/catalogo.pdf"
VAZIA = "Nenhum artesão publicado ainda."
REL = "noopener noreferrer nofollow"


def pagina_da(cat):
    return f"/artesanato/{cat.slug}/"


def pdf_da(cat):
    return f"/artesanato/{cat.slug}/catalogo.pdf"


def tres_enderecos(pk):
    base = f"/artesanato/imagens/{pk}"
    return [f"{base}/", f"{base}.jpg", f"{base}/miniatura.jpg"]


def ler(endereco, client=None):
    resposta = (client or Client()).get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return resposta


def fonte(endereco):
    return ler(endereco).content.decode()


def publicados():
    from catalogo import publico

    return {p.pk for p in publico.publicados()}


def test_artesao_em_duas_categorias(midia):
    """Página pública da categoria, "Artesão em duas categorias"."""
    croche, tecido = categoria_com_cor(), categoria_com_cor("Tecido", "azul")
    um = artesao_no_site(croche, descricao="Bolsas de croche")
    dois = criar_portfolio(um.vinculo, tecido, descricao="Colchas de tecido")

    primeira, segunda = (texto_visivel(ler(pagina_da(c))) for c in (croche, tecido))

    assert "Ana de Exemplo" in primeira and "Ana de Exemplo" in segunda
    assert "Bolsas de croche" in primeira and "Colchas" not in primeira
    assert "Colchas de tecido" in segunda and "Bolsas" not in segunda
    assert publicados() == {um.pk, dois.pk}


def test_quadro_do_artesao(midia):
    """Página pública da categoria (design: o que o quadro mostra)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(
        cat,
        links=["https://example.org/loja"],
        apresentacao="Faço peças desde cedo.",
        telefone="(83) 3333-0000",
        whatsapp="(83) 98888-0000",
        email_publico="atelie@example.org",
        redes=["https://example.net/perfil"],
        endereco="Rua de Exemplo, 10",
        publicar_endereco=True,
        cidade="Cajazeiras - PB",
    )
    foto = foto_no_ar(midia, portfolio, cor="green")
    primeira = imagem_no_ar(midia, portfolio, descricao="Bolsa azul")
    outra = imagem_no_ar(midia, portfolio, cor="blue")

    resposta = ler(pagina_da(cat))
    texto, pagina = texto_visivel(resposta), resposta.content.decode()

    for trecho in (
        "Crochê",
        "Ana de Exemplo",
        "Faço peças desde cedo.",
        "Peças de exemplo.",
        "(83) 3333-0000",
        "Rua de Exemplo, 10",
        "Cajazeiras - PB",
    ):
        assert trecho in texto, trecho
    assert 'href="https://wa.me/5583988880000"' in pagina
    assert 'href="mailto:atelie@example.org"' in pagina
    for link in ("https://example.org/loja", "https://example.net/perfil"):
        (marca,) = re.findall(rf'<a\b[^>]*href="{re.escape(link)}"[^>]*>', pagina)
        assert f'rel="{REL}"' in marca
    assert 'alt="Bolsa azul"' in pagina
    assert 'alt="Trabalho de Ana de Exemplo"' in pagina
    assert 'alt="Foto de Ana de Exemplo"' in pagina
    assert f"/artesanato/imagens/{foto.pk}" in pagina
    assert f'/artesanato/imagens/{outra.pk}/miniatura.jpg"' in pagina
    assert f'href="{pdf_da(cat)}"' in pagina
    for arquivo in (primeira, outra):
        assert f'href="/artesanato/imagens/{arquivo.pk}/"' in pagina


def test_o_que_esta_vazio_nao_deixa_rotulo():
    """Página pública da categoria (design: vazio não deixa rótulo)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)

    pagina = fonte(pagina_da(cat))

    # Sem foto e sem produtos, não há moldura de imagem.
    assert "/artesanato/imagens/" not in pagina
    assert "Foto de" not in pagina
    for trecho in ("WhatsApp", "Telefone", "E-mail", "Endereço", "Redes"):
        assert trecho not in pagina, trecho
    for trecho in ("wa.me", "mailto:", "tel:"):
        assert trecho not in pagina, trecho


def test_endereco_sem_a_opcao(midia):
    """Página pública da categoria (design: só `endereco_publico`)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat, endereco="Rua Reservada, 7")
    arquivo = imagem_no_ar(midia, portfolio)

    for endereco in (LISTA, pagina_da(cat), f"/artesanato/imagens/{arquivo.pk}/"):
        assert "Rua Reservada" not in fonte(endereco), endereco


def test_abrir_imagem(midia):
    """Página pública da categoria, "Abrir imagem": abre com a descrição."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    arquivo = imagem_no_ar(midia, portfolio, descricao="Bolsa de fio azul")
    endereco = f"/artesanato/imagens/{arquivo.pk}/"
    assert f'href="{endereco}"' in fonte(pagina_da(cat))

    resposta = ler(endereco)

    texto, pagina = texto_visivel(resposta), resposta.content.decode()
    assert "Bolsa de fio azul" in texto and "Ana de Exemplo" in texto
    assert f'src="/artesanato/imagens/{arquivo.pk}.jpg"' in pagina
    assert f'href="{pagina_da(cat)}' in pagina
    arquivo_publico = ler(f"{endereco[:-1]}.jpg")
    assert arquivo_publico["Content-Type"] == "image/jpeg"
    assert arquivo_publico["X-Content-Type-Options"] == "nosniff"
    with open(arquivo.arquivo.path, "rb") as gravado:
        assert b"".join(arquivo_publico.streaming_content) == gravado.read()


def test_so_o_que_foi_aprovado(client):
    """Página pública da categoria, "Só o que foi aprovado"."""
    from catalogo import pdf

    _, croche = artesao_com_portfolio(client)
    cat = croche.categoria
    perfil_de(croche.vinculo, nome_publico="Nome aprovado")
    enviar_portfolio(client, croche, "Texto aprovado", nova_1=arquivo_enviado())
    decidir(croche)
    aprovada = croche.imagens[0]["id"]
    enviar_portfolio(
        client,
        croche,
        "Texto pendente",
        "https://example.org/pendente",
        nova_1=arquivo_enviado(),
        nova_1_descricao="Legenda pendente",
        foto=arquivo_enviado(),
    )
    enviar_perfil(
        croche.vinculo.usuario,
        dados={"nome_publico": "Nome proposto", "apresentacao": "Proposta"},
    )
    perfil_de(croche.vinculo, nome_publico="Nome aprovado")
    nova = envio_pendente(croche).dados["imagens"][1]["id"]
    foto = envio_pendente(croche).dados["foto"]

    paginas = fonte(LISTA) + fonte(pagina_da(cat))
    paginas += fonte(f"/artesanato/imagens/{aprovada}/")
    no_pdf = textos_de(pdf.dados(cat))

    for trecho in ("pendente", "Nome proposto", "Proposta", nova, foto):
        assert trecho not in paginas, trecho
        assert trecho not in no_pdf, trecho
    assert "Texto aprovado" in paginas and "Texto aprovado" in no_pdf
    visitante = Client()
    for endereco in [*tres_enderecos(nova), *tres_enderecos(foto)]:
        assert visitante.get(endereco).status_code == 404, endereco


@pytest.mark.parametrize("quem", ["visitante", "dono", "adm_artesaos", "portal"])
def test_imagem_pendente_no_endereco_publico(client, quem):
    """Página pública da categoria (design: 404 também para dono e quem aprova)."""
    usuario, croche = artesao_com_portfolio(client)
    perfil_de(croche.vinculo, nome_publico="Ana de Exemplo")
    croche.descricao = "Aprovada"
    croche.save()
    (pendente,) = com_imagens(client, croche, aprovar=False)
    leitor = Client()
    if quem != "visitante":
        leitor.force_login(usuario if quem == "dono" else personagem(quem))

    for endereco in tres_enderecos(pendente):
        assert leitor.get(endereco).status_code == 404, endereco


def test_imagem_inexistente_ou_fora_da_lista(midia):
    """Página pública da categoria (design: só o que está em `imagens` ou `foto`)."""
    portfolio = artesao_no_site(categoria_com_cor())
    arquivo = imagem_no_ar(midia, portfolio)
    foto = foto_no_ar(midia, portfolio)
    portfolio.imagens, portfolio.foto = [], ""
    portfolio.save()

    for pk in (arquivo.pk, foto.pk, uuid.uuid4()):
        for endereco in tres_enderecos(pk):
            assert Client().get(endereco).status_code == 404, endereco


def desativar(portfolio):
    usuario = portfolio.vinculo.usuario
    usuario.is_active = False
    usuario.save()


def retirar_papel(portfolio):
    from contas.servicos import remover_papel

    with efetivando():
        remover_papel(portfolio.vinculo, personagem("portal"))


def tirar_o_nome(portfolio):
    perfil_de(portfolio.vinculo, nome_publico="")


def tirar_a_descricao(portfolio):
    portfolio.descricao = ""
    portfolio.save()


FORA = {
    "conta desativada": desativar,
    "papel retirado": retirar_papel,
    "sem nome público": tirar_o_nome,
    "sem descrição": tirar_a_descricao,
}


@pytest.mark.parametrize("motivo", FORA)
def test_quem_sai_do_site(midia, motivo):
    """Página pública da categoria, "Papel retirado" (e o que é público, design)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    arquivo = imagem_no_ar(midia, portfolio)
    foto = foto_no_ar(midia, portfolio)
    enderecos = [*tres_enderecos(arquivo.pk), *tres_enderecos(foto.pk)]
    for endereco in enderecos:
        ler(endereco)

    FORA[motivo](portfolio)

    assert publicados() == set()
    for endereco in enderecos:
        assert Client().get(endereco).status_code == 404, endereco
    pagina = ler(pagina_da(cat))
    assert "Ana de Exemplo" not in pagina.content.decode()
    assert VAZIA in texto_visivel(pagina)
    assert pagina_da(cat) not in fonte(LISTA)


def test_portfolio_de_guia_nao_aparece():
    """Página pública da categoria (design: o vínculo é de artesão)."""
    cat = categoria_com_cor()
    _, vinculo = novo_guia("Guia de Exemplo")
    criar_portfolio(vinculo, cat, descricao="Passeios")

    assert publicados() == set()
    assert "Guia de Exemplo" not in fonte(pagina_da(cat))


def test_lista_de_categorias():
    """Página pública da categoria (design: `/artesanato/`)."""
    madeira = categoria_com_cor("Madeira", "ocre")
    barro = categoria_com_cor("Barro", "azul")
    vazia = categoria_com_cor("Vime", "roxo")
    for n in range(7):
        usuario = personagem("artesao")
        artesao_no_site(barro, nome=f"Pessoa {'ABCDEFG'[n]}", usuario=usuario)
    artesao_no_site(madeira)

    resposta = ler(LISTA)

    pagina, texto = resposta.content.decode(), texto_visivel(resposta)
    assert texto.index("Barro") < texto.index("Madeira")
    assert "Vime" not in texto and pagina_da(vazia) not in pagina
    assert "7" in texto
    for cat in (barro, madeira):
        assert f'href="{pagina_da(cat)}"' in pagina
    assert f'href="{COMPLETO}"' in pagina


def test_categoria_sem_ninguem():
    """Página pública da categoria (design: vazia abre sem link de PDF)."""
    cat = categoria_com_cor()

    resposta = ler(pagina_da(cat))

    assert VAZIA in texto_visivel(resposta)
    assert "catalogo.pdf" not in resposta.content.decode()
    assert Client().get(pdf_da(cat)).status_code == 404
    assert Client().get(COMPLETO).status_code == 404
    assert pagina_da(cat) not in fonte(LISTA)


@pytest.mark.parametrize(
    "endereco", ["/artesanato/nao-existe/", "/artesanato/nao-existe/catalogo.pdf"]
)
def test_categoria_que_nao_existe(endereco):
    """Página pública da categoria (design: slug que não existe, 404)."""
    assert Client().get(endereco).status_code == 404


def test_paginacao_por_nome():
    """Página pública da categoria (design: 12 por página, por nome)."""
    cat = categoria_com_cor()
    nomes = [f"Pessoa {letra}" for letra in "ABCDEFGHIJKLM"]
    for nome in reversed(nomes):
        artesao_no_site(cat, nome=nome)

    primeira = texto_visivel(ler(pagina_da(cat)))
    segunda = texto_visivel(ler(pagina_da(cat) + "?pagina=2"))

    posicoes = [primeira.index(nome) for nome in nomes[:12]]
    assert posicoes == sorted(posicoes)
    assert nomes[12] not in primeira
    assert nomes[12] in segunda
    assert not [n for n in nomes[:12] if n in segunda]
    assert "pagina=2" in fonte(pagina_da(cat))


def test_texto_do_artesao_e_escapado(midia):
    """Página pública da categoria (design: texto de quem envia é escapado)."""
    ataque = '"><script>alert(1)</script>'
    cat = categoria_com_cor()
    portfolio = artesao_no_site(
        cat, nome=f"N{ataque}", descricao=f"D{ataque}", apresentacao=f"A{ataque}"
    )
    arquivo = imagem_no_ar(midia, portfolio, descricao=f"L{ataque}")

    for endereco in (LISTA, pagina_da(cat), f"/artesanato/imagens/{arquivo.pk}/"):
        assert "<script>alert" not in fonte(endereco), endereco
    assert f"D{ataque}" in html.unescape(fonte(pagina_da(cat)))


@pytest.mark.parametrize("metodo", ["post", "put", "delete"])
def test_so_get_e_head(midia, metodo):
    """Página pública da categoria (design: endereços públicos só GET e HEAD)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    arquivo = imagem_no_ar(midia, portfolio)
    enderecos = [LISTA, pagina_da(cat), *tres_enderecos(arquivo.pk)]

    for endereco in [*enderecos, COMPLETO, pdf_da(cat)]:
        assert getattr(Client(), metodo)(endereco).status_code == 405, endereco


def test_nada_fica_em_cache(midia):
    """Página pública da categoria, "Papel retirado" (design: `no-cache`)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    arquivo = imagem_no_ar(midia, portfolio)

    for endereco in (LISTA, pagina_da(cat), *tres_enderecos(arquivo.pk)):
        assert "no-cache" in ler(endereco)["Cache-Control"], endereco
        assert Client().head(endereco).status_code == 200, endereco


@pytest.mark.parametrize(("sufixo", "campo"), [(".jpg", 0), ("/miniatura.jpg", 1)])
def test_nginx_entrega_a_imagem(client, settings, sufixo, campo):
    """Página pública da categoria (design: saem por `config.comum.entregar`)."""
    from catalogo.models import Arquivo

    _, croche = artesao_com_portfolio(client)
    perfil_de(croche.vinculo, nome_publico="Ana de Exemplo")
    croche.descricao = "Aprovada"
    croche.save()
    (uma,) = com_imagens(client, croche)
    settings.NGINX_ENTREGA = True

    resposta = Client().get(f"/artesanato/imagens/{uma}{sufixo}")

    arquivo = Arquivo.objects.get()
    nome = (arquivo.arquivo, arquivo.miniatura)[campo].name
    assert resposta.status_code == 200
    assert resposta["X-Accel-Redirect"] == f"/_enviados/{nome}"
    assert nome.startswith("portfolios/")
    assert not resposta.streaming and resposta.content == b""


def test_artesanato_no_menu_publico():
    """Página pública da categoria (design: "Artesanato" no menu público)."""
    pagina = fonte("/acoes/")
    nav = re.search(r"<nav\b.*?</nav>", pagina, re.DOTALL)[0]
    assert re.search(rf'href="{LISTA}"[^>]*>\s*Artesanato\s*<', nav)


def test_painel_continua_fechado(midia):
    """Página pública da categoria (design: o endereço do painel não mudou)."""
    portfolio = artesao_no_site(categoria_com_cor())
    arquivo = imagem_no_ar(midia, portfolio)
    assert vinculo_de(portfolio.vinculo.usuario, "artesaos")

    resposta = Client().get(f"/painel/imagens/{arquivo.pk}/")

    assert resposta.status_code in (302, 403)


def test_foto_do_artesao_publica(midia):
    """Página pública da categoria (design: a foto aprovada, "Foto de <nome>")."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    foto = foto_no_ar(midia, portfolio)

    for endereco in tres_enderecos(foto.pk):
        ler(endereco)
    pagina = fonte(f"/artesanato/imagens/{foto.pk}/")
    assert 'alt="Foto de Ana de Exemplo"' in pagina
    assert 'alt="Foto de Ana de Exemplo"' in fonte(pagina_da(cat))


def test_pegada_e_tecnicas_na_pagina_da_categoria():
    """Página pública da categoria (design: a pegada na cor dela e as técnicas)."""
    cat = categoria_com_cor("Tecido", "verde")
    cat.tecnicas = "Crochê, Macramê"
    cat.save()
    artesao_no_site(cat)

    resposta = ler(pagina_da(cat))

    assert "Crochê, Macramê" in texto_visivel(resposta)
    pagina = resposta.content.decode()
    assert "catalogo/pegada-verde" in pagina
    assert "catalogo/pegada-roxo" not in pagina
