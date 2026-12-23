"""Mudança add-catalogo-artesaos, issue #6: o conteúdo do PDF.

Requisitos "PDF pronto para baixar", "Ficha do artesão no PDF" e "Equipe e
realizadores". O texto do PDF é conferido em `catalogo.pdf.dados()`; no arquivo,
só o formato, as folhas e as imagens.
"""

import base64
import html
import json
import re
from collections import Counter

import pytest
from conftest import (
    CORES,
    RAIZ,
    _descomprimido,
    artesao_no_site,
    atualizar_pdfs,
    bytes_de_imagem,
    categoria_com_cor,
    criar_portfolio,
    folhas,
    foto_no_ar,
    imagem_no_ar,
    larguras_das_imagens,
    pdfs_guardados,
    personagem,
    textos_de,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

# Larguras que nenhuma arte tem, para achar as fotos entre as imagens do PDF.
FOTO, PRODUTOS = 37, (38, 39, 41)


def dados(cat):
    from catalogo import pdf

    return pdf.dados(cat)


def gerados():
    """{id da categoria ou None: bytes do PDF}, depois de gerar."""
    atualizar_pdfs()
    return {k: caminho.read_bytes() for k, (_, caminho) in pdfs_guardados().items()}


def credito(grupo, nome, ordem=1, **campos):
    from catalogo.models import Credito

    return Credito.objects.create(grupo=grupo, nome=nome, ordem=ordem, **campos)


def fotos_completas(pasta, portfolio):
    """A foto do artesão e três produtos, cada um com a sua largura."""
    foto_no_ar(pasta, portfolio, tamanho=(FOTO, 30))
    for largura, cor in zip(PRODUTOS, ("red", "green", "yellow"), strict=True):
        imagem_no_ar(pasta, portfolio, cor=cor, tamanho=(largura, 30))


@pytest.fixture
def montados(monkeypatch):
    """O que o WeasyPrint recebe: o HTML de cada PDF e o que ele abre."""
    import weasyprint

    vistos = {"html": [], "abertos": []}
    original = weasyprint.HTML.__init__

    def espiar(self, *args, **kwargs):
        original(self, *args, **kwargs)
        vistos["html"].append(kwargs.get("string") or args[0])
        buscar = self.url_fetcher.fetch

        def fetch(url, *a, **k):
            vistos["abertos"].append(url)
            return buscar(url, *a, **k)

        self.url_fetcher.fetch = fetch

    monkeypatch.setattr(weasyprint.HTML, "__init__", espiar)
    return vistos


def texto_de(pagina):
    """O texto que sai no PDF, sem marcação, com os espaços juntados."""
    pagina = re.sub(r"(?s)<(style|head)\b.*?</\1>", " ", pagina)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", pagina)).split())


def test_dados_em_listas_e_textos_simples(midia):
    """PDF sempre em dia (design: `dados` devolve listas e textos simples)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    fotos_completas(midia, portfolio)
    credito("equipe", "Pessoa da equipe")

    json.dumps(dados(cat))


def test_ficha_do_artesao():
    """Ficha do artesão no PDF: nome, categoria, descrição e contato público."""
    cat = categoria_com_cor("Bordado", "roxo")
    usuario = personagem("artesao", email="conta-de-acesso@example.com")
    artesao_no_site(
        cat,
        usuario=usuario,
        descricao="Toalhas bordadas",
        telefone="(83) 3333-0000",
        whatsapp="(83) 98888-0000",
        email_publico="atelie@example.org",
        redes=["https://example.net/perfil"],
        endereco="Rua de Exemplo, 10",
        publicar_endereco=True,
        cidade="Cajazeiras - PB",
    )

    texto = textos_de(dados(cat))

    for trecho in (
        "Ana de Exemplo",
        "Bordado",
        "Toalhas bordadas",
        "(83) 3333-0000",
        "(83) 98888-0000",
        "atelie@example.org",
        "https://example.net/perfil",
        "Rua de Exemplo, 10",
        "Cajazeiras - PB",
    ):
        assert trecho in texto, trecho
    assert "conta-de-acesso@example.com" not in texto


def test_endereco_nao_publicado():
    """Ficha do artesão no PDF, "Endereço não publicado"."""
    cat = categoria_com_cor()
    artesao_no_site(cat, endereco="Rua Reservada, 7", publicar_endereco=False)

    assert "Rua Reservada" not in textos_de(dados(cat))


def test_ficha_completa(midia):
    """Ficha do artesão no PDF, "Ficha completa": a foto e os três produtos."""
    cat = categoria_com_cor()
    fotos_completas(midia, artesao_no_site(cat))

    for pdf in gerados().values():
        larguras = larguras_das_imagens(pdf)
        for largura in (FOTO, *PRODUTOS):
            assert larguras.count(largura) == 1, largura


@pytest.mark.parametrize("o_que", ["foto", "produto"])
def test_cada_foto_entra_nos_dados(midia, o_que):
    """Ficha do artesão no PDF: mudar qualquer das fotos muda o que o PDF mostra."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    antes = dados(cat)

    (foto_no_ar if o_que == "foto" else imagem_no_ar)(midia, portfolio)

    assert dados(cat) != antes


def test_fotos_faltando(midia, montados):
    """Ficha do artesão no PDF, "Fotos faltando": completa no resto, sem moldura
    vazia; o quadro da foto mostra a pegada da categoria.
    """
    cat = categoria_com_cor("Tecido", "verde")
    portfolio = artesao_no_site(cat, telefone="(83) 3333-0000")
    atualizar_pdfs()
    sem = montados["html"][-1]

    texto = texto_de(sem)
    for trecho in ("Ana de Exemplo", "Peças de exemplo.", "(83) 3333-0000"):
        assert trecho in texto, trecho
    for marca in re.findall(r"<img\b[^>]*>", sem):
        assert re.search(r'\bsrc="[^"]+"', marca), marca
    assert "Foto de" not in sem and "Trabalho de" not in sem

    foto_no_ar(midia, portfolio, tamanho=(FOTO, 30))
    atualizar_pdfs()
    com = montados["html"][-1]

    assert sem.count("pegada-verde") == com.count("pegada-verde") + 1


@pytest.mark.parametrize(
    "quantos, frase",
    [(1, "1 artesão neste capítulo"), (2, "2 artesãos neste capítulo")],
)
def test_abertura_da_categoria(montados, quantos, frase):
    """Abertura da categoria no PDF, "Técnicas": as duas e quantos artesãos há."""
    cat = categoria_com_cor("Têxtil", "azul")
    cat.tecnicas = "Crochê, Macramê"
    cat.save()
    for n in range(quantos):
        artesao_no_site(cat, nome=f"Pessoa {n}")

    atualizar_pdfs()

    assert "Crochê, Macramê" in textos_de(dados(cat))
    assert len(montados["html"]) == 2
    for pagina in montados["html"]:
        texto = texto_de(pagina)
        assert "Têxtil" in texto and "Crochê, Macramê" in texto
        assert frase in texto
        assert "Sousa · PB" in texto


def test_titulos_das_ultimas_paginas(montados):
    """Equipe e realizadores: cada grupo com alguém tem a sua página, com o título."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    titulos = ("Quem desenvolveu este livro", "Realizadores")
    atualizar_pdfs()
    assert not any(t in texto_de(montados["html"][-1]) for t in titulos)

    credito("equipe", "Pessoa da equipe")
    credito("realizador", "Instituição de Exemplo")
    atualizar_pdfs()

    assert all(t in texto_de(montados["html"][-1]) for t in titulos)


def test_contato_com_texto_alternativo(montados):
    """Ficha do artesão no PDF (design: ícones com texto alternativo)."""
    cat = categoria_com_cor()
    artesao_no_site(
        cat,
        telefone="(83) 3333-0000",
        whatsapp="(83) 98888-0000",
        email_publico="atelie@example.org",
    )

    atualizar_pdfs()

    for rotulo in ("Telefone", "WhatsApp", "E-mail"):
        assert rotulo in montados["html"][-1], rotulo


def test_pagina_em_16_por_9():
    """PDF pronto para baixar (design: a proporção do catálogo de referência)."""
    artesao_no_site(categoria_com_cor())

    for pdf in gerados().values():
        caixas = re.findall(
            rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)", _descomprimido(pdf)
        )
        assert caixas
        for largura, altura in caixas:
            assert float(largura) / float(altura) == pytest.approx(16 / 9, rel=0.01)


def test_imagens_reduzidas_no_pdf(midia):
    """Ficha do artesão no PDF (design: as imagens entram reduzidas)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    sem = {k: Counter(larguras_das_imagens(p)) for k, p in gerados().items()}
    foto_no_ar(midia, portfolio, tamanho=(2000, 1500))
    imagem_no_ar(midia, portfolio, tamanho=(2000, 1600))

    for chave, pdf in gerados().items():
        novas = list((Counter(larguras_das_imagens(pdf)) - sem[chave]).elements())
        assert len(novas) == 2, novas
        assert all(largura < 2000 for largura in novas), novas


def test_so_o_que_esta_no_site(midia):
    """PDF pronto para baixar (design: vale a mesma regra das páginas)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    saiu = artesao_no_site(cat, nome="Quem saiu")
    usuario = saiu.vinculo.usuario
    usuario.is_active = False
    usuario.save()
    artesao_no_site(cat, nome="Sem texto", descricao="")

    texto = textos_de(dados(cat))

    assert "Ana de Exemplo" in texto
    assert "Quem saiu" not in texto and "Sem texto" not in texto


def test_fichas_por_nome():
    """Ficha do artesão no PDF (design: uma ficha por artesão, por nome)."""
    cat = categoria_com_cor()
    for nome in ("Zulmira", "Bento", "Marta"):
        artesao_no_site(cat, nome=nome)

    texto = textos_de(dados(cat))

    assert texto.index("Bento") < texto.index("Marta") < texto.index("Zulmira")


def test_pdf_completo_e_por_categoria():
    """PDF pronto para baixar, "PDF completo": separado, o artesão nas duas."""
    croche, tecido = categoria_com_cor(), categoria_com_cor("Tecido", "azul")
    um = artesao_no_site(croche)
    criar_portfolio(um.vinculo, tecido, descricao="Colchas")
    categoria_com_cor("Vime", "roxo")

    pdfs = gerados()

    assert set(pdfs) == {croche.pk, tecido.pk, None}
    for pdf in pdfs.values():
        assert pdf.startswith(b"%PDF-")
        assert len(pdf) > 1000
    # Capa, abertura e ficha; no completo, também o índice e a segunda categoria.
    assert folhas(pdfs[croche.pk]) == 3
    assert folhas(pdfs[tecido.pk]) == 3
    assert folhas(pdfs[None]) == 6


def test_sem_ninguem_cadastrado():
    """Equipe e realizadores, "Sem ninguém cadastrado": sem a página."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    sem = {k: folhas(p) for k, p in gerados().items()}
    assert sem == {cat.pk: 3, None: 4}

    credito("equipe", "Pessoa da equipe")
    so_equipe = {k: folhas(p) for k, p in gerados().items()}
    credito("realizador", "Instituição de Exemplo")
    os_dois = {k: folhas(p) for k, p in gerados().items()}

    assert so_equipe == {cat.pk: 4, None: 5}
    assert os_dois == {cat.pk: 5, None: 6}


def test_equipe_e_realizadores_no_pdf(midia):
    """Equipe e realizadores: o PDF traz o nome e a imagem de cada um."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    (midia / "catalogo-creditos").mkdir(parents=True)
    (midia / "catalogo-creditos" / "um.jpg").write_bytes(
        bytes_de_imagem(tamanho=(FOTO, 30), cor="green")
    )
    credito("equipe", "Segunda na ordem", ordem=2)
    credito("equipe", "Zélia primeira", ordem=1)
    credito("realizador", "Instituição de Exemplo", imagem="catalogo-creditos/um.jpg")

    texto = textos_de(dados(cat))

    assert "Instituição de Exemplo" in texto
    assert texto.index("Zélia primeira") < texto.index("Segunda na ordem")
    for pdf in gerados().values():
        assert larguras_das_imagens(pdf).count(FOTO) == 1


def ultima_folha(pagina):
    """O HTML da folha dos realizadores."""
    return pagina.split('class="realizadores"')[-1]


def test_final_do_catalogo(midia, montados):
    """Equipe e realizadores, "Final do catálogo": a equipe com nome, depois as
    logos em linha, sem o nome escrito embaixo.
    """
    artesao_no_site(categoria_com_cor())
    (midia / "catalogo-creditos").mkdir(parents=True)
    for nome in ("pessoa", "logo"):
        (midia / "catalogo-creditos" / f"{nome}.jpg").write_bytes(
            bytes_de_imagem(tamanho=(FOTO, 30))
        )
    credito("equipe", "Pessoa da equipe", imagem="catalogo-creditos/pessoa.jpg")
    credito("realizador", "Com logo", imagem="catalogo-creditos/logo.jpg")
    credito("realizador", "Sem logo", ordem=2)

    atualizar_pdfs()

    pagina = montados["html"][-1]
    texto = texto_de(pagina)
    assert texto.index("Pessoa da equipe") < texto.index("Realizadores")
    folha = ultima_folha(pagina)
    assert 'alt="Com logo"' in folha
    assert "Com logo" not in texto_de(folha)
    assert "Sem logo" in texto_de(folha)


@pytest.mark.parametrize("quantas, tamanho", [(1, (600, 423)), (6, (900, 300))])
def test_logos_cabem_na_folha(midia, montados, quantas, tamanho):
    """Equipe e realizadores, "Final do catálogo" (design: até 291 por 225 cada, até
    1300 na linha, sem mudar a proporção).
    """
    artesao_no_site(categoria_com_cor())
    (midia / "catalogo-creditos").mkdir(parents=True)
    (midia / "catalogo-creditos" / "logo.jpg").write_bytes(
        bytes_de_imagem(tamanho=tamanho)
    )
    for n in range(quantas):
        credito("realizador", f"Logo {n}", imagem="catalogo-creditos/logo.jpg")

    atualizar_pdfs()

    medidas = [
        (float(largura), float(altura))
        for largura, altura in re.findall(
            r"width: ?([\d.]+)px; ?height: ?([\d.]+)px",
            ultima_folha(montados["html"][-1]),
        )
    ]
    assert len(medidas) == quantas
    assert sum(m[0] for m in medidas) + 28 * (quantas - 1) <= 1301
    for largura, altura in medidas:
        assert largura <= 291 and altura <= 225
        assert largura / altura == pytest.approx(tamanho[0] / tamanho[1], rel=0.02)
    if quantas == 1:
        assert medidas[0][0] == pytest.approx(291, abs=1)


def test_logo_que_sumiu_do_disco(montados):
    """Equipe e realizadores (design: sem a imagem, o nome no lugar da logo; o PDF
    sai mesmo assim).
    """
    artesao_no_site(categoria_com_cor())
    credito("realizador", "Logo perdida", imagem="catalogo-creditos/sumiu.jpg")

    atualizar_pdfs()

    folha = ultima_folha(montados["html"][-1])
    assert "Logo perdida" in texto_de(folha)
    assert "<img" not in folha


def test_logo_sem_quadro_branco(midia):
    """Equipe e realizadores, "Final do catálogo": o branco da logo vira o fundo."""
    import io

    from PIL import Image

    from catalogo import montagem

    (midia / "catalogo-creditos").mkdir(parents=True)
    (midia / "catalogo-creditos" / "logo.jpg").write_bytes(
        bytes_de_imagem(tamanho=(40, 40), cor="white")
    )

    corpo, tipo = montagem._logo("catalogo-creditos/logo.jpg", 500)

    assert tipo == "image/jpeg"
    with Image.open(io.BytesIO(corpo)) as logo:
        ponto = logo.convert("RGB").getpixel((20, 20))
    assert ponto == pytest.approx((0xE9, 0xE2, 0xD0), abs=2)


def test_indice_com_links(montados):
    """Índice com links no PDF: "Do índice à categoria", "Volta ao índice" e "PDF
    de uma categoria".
    """
    croche, tecido = categoria_com_cor(), categoria_com_cor("Tecido", "azul")
    artesao_no_site(croche)
    artesao_no_site(tecido, nome="Outra pessoa")

    pdfs = gerados()

    completo = next(p for p in montados["html"] if 'class="indice"' in p)
    for cat in (croche, tecido):
        assert completo.count(f'href="#categoria-{cat.pk}"') == 1
        assert completo.count(f'id="categoria-{cat.pk}"') == 1
        assert f"/Dest (categoria-{cat.pk})".encode() in _descomprimido(pdfs[None])
    # Duas aberturas e duas fichas.
    assert completo.count('id="indice"') == 1
    assert completo.count('href="#indice"') == 4
    assert _descomprimido(pdfs[None]).count(b"/Dest (indice)") >= 4
    for pagina in montados["html"]:
        if pagina is not completo:
            assert "#indice" not in pagina


def test_contatos_com_link():
    """Índice com links no PDF, "Contatos": os quatro abrem o endereço certo."""
    artesao_no_site(
        categoria_com_cor(),
        telefone="(83) 3333-0000",
        whatsapp="(83) 98888-0000",
        email_publico="atelie@example.org",
        redes=["https://example.org/atelie"],
    )

    for pdf in gerados().values():
        conteudo = _descomprimido(pdf)
        for link in (
            b"tel:+558333330000",
            b"https://wa.me/5583988880000",
            b"mailto:atelie@example.org",
            b"https://example.org/atelie",
        ):
            assert b"/URI (" + link + b")" in conteudo, link


def test_email_do_pdf_nao_leva_parametros():
    """Ficha do artesão no PDF: o endereço não escolhe cópia nem mensagem."""
    cat = categoria_com_cor()
    artesao_no_site(cat, email_publico="ana?cc=golpe&body=pague@example.com")

    for pdf in gerados().values():
        assert b"mailto:ana%3Fcc%3Dgolpe%26body%3Dpague@example.com" in _descomprimido(
            pdf
        )


def test_texto_do_artesao_nao_vira_marcacao(midia):
    """Ficha do artesão no PDF (design: todo texto é escapado)."""
    foto = base64.b64encode(bytes_de_imagem(tamanho=(FOTO, 30))).decode()
    cat = categoria_com_cor()
    artesao_no_site(
        cat,
        nome='<img src="file:///etc/hosts">',
        descricao=f'<img src="data:image/jpeg;base64,{foto}">',
    )

    for pdf in gerados().values():
        assert FOTO not in larguras_das_imagens(pdf)


def test_buscador_recusa_o_que_nao_e_do_catalogo(midia, monkeypatch):
    """PDF pronto para baixar (design: o WeasyPrint não abre nada de fora)."""
    import weasyprint

    buscadores = []
    original = weasyprint.HTML.__init__

    def espiar(self, *args, **kwargs):
        original(self, *args, **kwargs)
        buscadores.append(self.url_fetcher)

    monkeypatch.setattr(weasyprint.HTML, "__init__", espiar)
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    fora = imagem_no_ar(midia, portfolio)
    # O arquivo existe, mas não está em `imagens`: é como uma imagem pendente.
    portfolio.imagens = []
    portfolio.save()

    atualizar_pdfs()

    assert buscadores
    proibidos = [
        "https://example.org/a.png",
        "http://127.0.0.1/",
        "file:///etc/hosts",
        (RAIZ / "manage.py").as_uri(),
        f"file://{fora.arquivo.path}",
    ]
    for buscar in buscadores:
        for endereco in proibidos:
            with pytest.raises(Exception):  # noqa: B017, PT011
                buscar(endereco)


ARTES = [
    "capa.jpg",
    "faixa.png",
    "morro-areia.png",
    "morro-claro.png",
    "morro-ocre.png",
    "morro-terracota.png",
    "seixos.png",
    "vale-dos-dinossauros.png",
    *(f"pegada-{cor}.png" for cor in CORES),
    *(
        f"realizadores/{nome}.png"
        for nome in (
            "fapesq",
            "governo-da-paraiba",
            "if-sertao",
            "uepb",
            "ufcg",
            "ufpb",
        )
    ),
]


def test_artes_e_fonte_no_repositorio():
    """PDF pronto para baixar (design: artes, fonte JetBrains Mono e licença)."""
    for nome in ARTES:
        assert (RAIZ / "catalogo" / "static" / "catalogo" / nome).is_file(), nome
    fontes = [p for p in (RAIZ / "catalogo" / "fontes").glob("*") if p.is_file()]
    letras = [p for p in fontes if p.suffix.lower() in (".ttf", ".otf", ".woff2")]
    assert letras and len(fontes) > len(letras), "faltam a fonte ou a licença"


def test_o_pdf_usa_as_artes(montados):
    """PDF pronto para baixar (design: capa, faixa e a pegada na cor da categoria)."""
    artesao_no_site(categoria_com_cor("Tecido", "verde"))

    atualizar_pdfs()

    abertos = "\n".join(montados["abertos"])
    for nome in ("capa.jpg", "faixa.png", "pegada-verde.png"):
        assert nome in abertos, nome


def test_pango_na_imagem_e_na_verificacao():
    """PDF pronto para baixar (design: Docker e GitHub instalam o Pango)."""
    for nome in ("Dockerfile", ".github/workflows"):
        caminho = RAIZ / nome
        arquivos = caminho.glob("*.yml") if caminho.is_dir() else [caminho]
        texto = "".join(a.read_text(encoding="utf-8") for a in arquivos)
        assert re.search(r"libpango", re.sub(r"#.*", "", texto)), nome
    requisitos = (RAIZ / "requirements.txt").read_text(encoding="utf-8")
    assert re.search(r"^weasyprint==\d", requisitos, re.MULTILINE | re.IGNORECASE)


@pytest.mark.parametrize("pasta", ["portfolios", "catalogo"])
def test_nginx_entrega_so_por_dentro(pasta):
    """PDF pronto para baixar (design: `location` internos)."""
    nginx = re.sub(r"#.*", "", (RAIZ / "docker" / "nginx.conf").read_text())
    blocos = dict(re.findall(r"location\s+([^{]+?)\s*\{([^{}]*)\}", nginx))

    bloco = blocos[f"/_enviados/{pasta}/"]

    assert "internal;" in bloco
    assert f"alias /vol/enviados/{pasta}/;" in bloco
    assert "nosniff" in bloco
    assert "catalogo-creditos" not in nginx
    assert not re.search(r"/vol/enviados/?;", nginx)
