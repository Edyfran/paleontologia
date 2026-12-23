"""Mudança add-catalogo-artesaos, issue #6: o conteúdo do PDF.

Requisitos "PDF pronto para baixar", "Ficha do artesão no PDF" e "Equipe e
realizadores". O texto do PDF é conferido em `catalogo.pdf.dados()`; no arquivo,
só o formato, as folhas e as imagens.
"""

import base64
import json
import re

import pytest
from conftest import (
    RAIZ,
    artesao_no_site,
    atualizar_pdfs,
    bytes_de_imagem,
    categoria_com_cor,
    criar_portfolio,
    folhas,
    imagem_no_ar,
    larguras_das_imagens,
    pdfs_guardados,
    personagem,
    textos_de,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

CORES_DE_FOTO = ("red", "blue", "green", "yellow", "purple", "orange")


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


def seis_imagens(pasta, portfolio):
    """A principal é a terceira da lista; as outras cinco são comuns."""
    return [
        imagem_no_ar(pasta, portfolio, cor=cor, principal=n == 2)
        for n, cor in enumerate(CORES_DE_FOTO)
    ]


def test_dados_em_listas_e_textos_simples(midia):
    """PDF sempre em dia (design: `dados` devolve listas e textos simples)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    imagem_no_ar(midia, portfolio, principal=True)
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
    ):
        assert trecho in texto, trecho
    assert "conta-de-acesso@example.com" not in texto


def test_endereco_nao_publicado():
    """Ficha do artesão no PDF, "Endereço não publicado"."""
    cat = categoria_com_cor()
    artesao_no_site(cat, endereco="Rua Reservada, 7", publicar_endereco=False)

    assert "Rua Reservada" not in textos_de(dados(cat))


def test_muitas_imagens(midia):
    """Ficha do artesão no PDF, "Muitas imagens": principal e três primeiras."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    seis_imagens(midia, portfolio)

    for pdf in gerados().values():
        assert len(larguras_das_imagens(pdf)) == 4


def test_quais_imagens_entram(midia):
    """Ficha do artesão no PDF, "Muitas imagens": quarta e quinta ficam fora."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    seis_imagens(midia, portfolio)
    todas = list(portfolio.imagens)
    completo = dados(cat)

    def com(imagens):
        portfolio.imagens = imagens
        portfolio.save()
        return dados(cat)

    # Comuns, na ordem: 0, 1, 3, 4, 5. A principal é a 2.
    assert com(todas[:4] + todas[5:]) == completo, "a quarta comum não aparece"
    assert com(todas[:5]) == completo, "a quinta comum não aparece"
    for fora in (0, 1, 2, 3):
        resto = todas[:fora] + todas[fora + 1 :]
        if fora == 2:
            resto = [resto[0] | {"principal": True}, *resto[1:]]
        assert com(resto) != completo, f"a imagem {fora} aparece"


def test_imagens_reduzidas_no_pdf(midia):
    """Ficha do artesão no PDF (design: as imagens entram reduzidas)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    imagem_no_ar(midia, portfolio, principal=True, tamanho=(2000, 1500))

    for pdf in gerados().values():
        (largura,) = larguras_das_imagens(pdf)
        assert largura < 2000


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
        bytes_de_imagem(tamanho=(40, 30), cor="green")
    )
    credito("equipe", "Segunda na ordem", ordem=2)
    credito("equipe", "Zélia primeira", ordem=1)
    credito("realizador", "Instituição de Exemplo", imagem="catalogo-creditos/um.jpg")

    texto = textos_de(dados(cat))

    assert "Instituição de Exemplo" in texto
    assert texto.index("Zélia primeira") < texto.index("Segunda na ordem")
    for pdf in gerados().values():
        assert len(larguras_das_imagens(pdf)) == 1


def test_texto_do_artesao_nao_vira_marcacao(midia):
    """Ficha do artesão no PDF (design: todo texto é escapado)."""
    foto = base64.b64encode(bytes_de_imagem()).decode()
    cat = categoria_com_cor()
    artesao_no_site(
        cat,
        nome='<img src="file:///etc/hosts">',
        descricao=f'<img src="data:image/jpeg;base64,{foto}">',
    )

    for pdf in gerados().values():
        assert larguras_das_imagens(pdf) == []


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
    fora = imagem_no_ar(midia, portfolio, principal=True)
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


def test_artes_e_fonte_no_repositorio():
    """PDF pronto para baixar (design: artes, fonte JetBrains Mono e licença)."""
    arte = RAIZ / "templates" / "catalogo" / "pdf" / "arte"
    for nome in ("capa.svg", "pegada.svg", "faixa.svg"):
        assert (arte / nome).is_file(), nome
    fontes = [p for p in (RAIZ / "catalogo" / "fontes").glob("*") if p.is_file()]
    letras = [p for p in fontes if p.suffix.lower() in (".ttf", ".otf", ".woff2")]
    assert letras and len(fontes) > len(letras), "faltam a fonte ou a licença"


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
