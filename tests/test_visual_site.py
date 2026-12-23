"""Mudança add-visual-site: cabeçalho, rodapé, página inicial e páginas internas.

Os testes olham a estrutura do HTML, nunca os nomes das classes CSS.
"""

import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

import pytest
from conftest import (
    RAIZ,
    artesao_no_site,
    categoria_com_cor,
    criar_acao,
    criar_local,
    criar_roteiro,
    criar_sitio,
    imagem_no_ar,
    modelo_pronto,
    novo_guia,
    personagem,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

MARCA = "Bacia do Rio do Peixe"
SECOES_DO_MENU = [
    ("Artesanato", "/artesanato/"),
    ("Turismo", "/turismo/"),
    ("Dinotour", "/dinotour/"),
    ("Modelos 3D", "/modelos-3d/"),
    ("Ações", "/acoes/"),
]
INSTITUICOES = ("SECTIES-PB", "UFPB", "IF Sertão PB", "UFCG")
AREAS = {"Reflorestamento": "/acoes/reflorestamento/", "Educação": "/acoes/educacao/"}
MENU = "Menu do portal"
MENU_NO_CELULAR = "Menu do portal no celular"
CAMINHO = "Você está em"
TITULO_DO_INICIO = "Pegadas na pedra, história no sertão"

# Leitura do HTML.

VAZIOS = frozenset(
    "area base br col embed hr img input link meta source track wbr".split()
)


class No:
    def __init__(self, tag, attrs=(), pai=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.pai = pai
        self.filhos = []

    def todos(self, tag=None):
        """Os elementos de dentro, na ordem da página."""
        for filho in self.filhos:
            if isinstance(filho, No):
                if tag is None or filho.tag == tag:
                    yield filho
                yield from filho.todos(tag)

    def texto(self):
        return " ".join("".join(self._pedacos()).split())

    def _pedacos(self):
        for filho in self.filhos:
            if isinstance(filho, str):
                yield filho
            elif filho.tag not in ("script", "style"):
                yield " "
                yield from filho._pedacos()
                yield " "

    def esta_dentro_de(self, tag):
        no = self.pai
        while no:
            if no.tag == tag:
                return True
            no = no.pai
        return False

    def links(self):
        """(texto, endereço) de cada link."""
        return [
            (a.texto(), a.attrs["href"]) for a in self.todos("a") if "href" in a.attrs
        ]

    def enderecos(self):
        return {endereco for _, endereco in self.links()}


class _Arvore(HTMLParser):
    def __init__(self):
        super().__init__()
        self.raiz = self.atual = No("#documento")

    def handle_starttag(self, tag, attrs):
        no = No(tag, attrs, self.atual)
        self.atual.filhos.append(no)
        if tag not in VAZIOS:
            self.atual = no

    def handle_startendtag(self, tag, attrs):
        self.atual.filhos.append(No(tag, attrs, self.atual))

    def handle_endtag(self, tag):
        no = self.atual
        while no.pai and no.tag != tag:
            no = no.pai
        if no.pai:
            self.atual = no.pai

    def handle_data(self, data):
        self.atual.filhos.append(data)


def arvore(resposta):
    leitor = _Arvore()
    leitor.feed(resposta.content.decode())
    leitor.close()
    return leitor.raiz


def abrir(endereco, client=None, codigo=200):
    resposta = (client or Client()).get(endereco)
    assert resposta.status_code == codigo, (endereco, resposta.status_code)
    return arvore(resposta)


def um(elementos, o_que):
    achados = list(elementos)
    assert len(achados) == 1, f"esperava um {o_que}, achei {len(achados)}"
    return achados[0]


def fora_do_miolo(pagina, tag):
    """O <header> ou o <footer> da página, e não o de um trecho do miolo."""
    return um(
        (n for n in pagina.todos(tag) if not n.esta_dentro_de("main")),
        f"<{tag}> da página",
    )


def navegacao(dentro_de, nome):
    return um(
        (n for n in dentro_de.todos("nav") if n.attrs.get("aria-label") == nome),
        f'<nav aria-label="{nome}">',
    )


def miolo(pagina):
    return um(
        (n for n in pagina.todos("main") if n.attrs.get("id") == "conteudo"),
        '<main id="conteudo">',
    )


def conferir_menu(menu):
    secoes = [(texto, href) for texto, href in menu.links() if href != "/"]
    assert secoes == SECOES_DO_MENU


def conferir_cabecalho(pagina):
    cabecalho = fora_do_miolo(pagina, "header")
    assert (MARCA, "/") in cabecalho.links(), "falta a marca com link para o início"
    conferir_menu(navegacao(cabecalho, MENU))
    conferir_menu(navegacao(cabecalho, MENU_NO_CELULAR))


def conferir_rodape(pagina):
    rodape = fora_do_miolo(pagina, "footer")
    texto = rodape.texto()
    assert MARCA in texto
    for par in SECOES_DO_MENU:
        assert par in rodape.links(), f"falta o link {par} no rodapé"
    faltam = [
        nome for nome in INSTITUICOES if not re.search(rf"\b{re.escape(nome)}\b", texto)
    ]
    assert not faltam, f"faltam no rodapé: {faltam}"


# Dados. Nenhuma foto nem pessoa real.


@pytest.fixture
def publicado(midia):
    """Um item publicado em cada seção. Devolve o endereço de cada página pública."""
    _, vinculo = novo_guia("Guia de Exemplo")
    local = criar_local("Vale de Exemplo")
    outro = criar_local("Praça de Exemplo", "ponto")
    roteiro = criar_roteiro(vinculo, [local, outro])
    modelo = modelo_pronto(midia, "Pegada de exemplo")
    plantio = criar_acao("reflorestamento", "Plantio no rio", publicada=True)
    oficina = criar_acao(
        "educacao", "Oficina de fósseis", publicada=True, relato="Oficina na escola."
    )
    categoria = categoria_com_cor()
    imagem = imagem_no_ar(midia, artesao_no_site(categoria))
    sitio = criar_sitio()
    return {
        "inicio": "/",
        "artesanato": "/artesanato/",
        "artesanato_categoria": f"/artesanato/{categoria.slug}/",
        "artesanato_imagem": f"/artesanato/imagens/{imagem.pk}/",
        "turismo": "/turismo/",
        "turismo_local": f"/turismo/locais/{local.slug}/",
        "turismo_roteiros": "/turismo/roteiros/",
        "turismo_roteiro": f"/turismo/roteiros/{roteiro.slug}/",
        "turismo_guias": "/turismo/guias/",
        "dinotour": "/dinotour/",
        "dinotour_sitio": f"/dinotour/{sitio.slug}/",
        "modelos": "/modelos-3d/",
        "modelo": f"/modelos-3d/{modelo.slug}/",
        "acoes": "/acoes/",
        "acoes_reflorestamento": AREAS["Reflorestamento"],
        "acoes_educacao": AREAS["Educação"],
        "acao_reflorestamento": f"{AREAS['Reflorestamento']}{plantio.slug}/",
        "acao_educacao": f"{AREAS['Educação']}{oficina.slug}/",
    }


# Página -> endereço da seção dela no menu.
DA_SECAO = {
    "artesanato": "/artesanato/",
    "artesanato_categoria": "/artesanato/",
    "artesanato_imagem": "/artesanato/",
    "turismo": "/turismo/",
    "turismo_local": "/turismo/",
    "turismo_roteiros": "/turismo/",
    "turismo_roteiro": "/turismo/",
    "turismo_guias": "/turismo/",
    "dinotour": "/dinotour/",
    "dinotour_sitio": "/dinotour/",
    "modelos": "/modelos-3d/",
    "modelo": "/modelos-3d/",
    "acoes": "/acoes/",
    "acoes_reflorestamento": "/acoes/",
    "acoes_educacao": "/acoes/",
    "acao_reflorestamento": "/acoes/",
    "acao_educacao": "/acoes/",
}
PUBLICAS = ["inicio", *DA_SECAO]
# Turismo, modelos 3D e ações: as que abrem com título e caminho.
INTERNAS = [
    nome
    for nome, secao in DA_SECAO.items()
    if secao in ("/turismo/", "/modelos-3d/", "/acoes/")
]


# Cabeçalho das páginas públicas.


@pytest.mark.parametrize("nome", PUBLICAS)
def test_cabecalho_menu_em_toda_pagina(publicado, nome):
    """Cabeçalho das páginas públicas, "Menu em toda página"."""
    conferir_cabecalho(abrir(publicado[nome]))


@pytest.mark.parametrize("nome", DA_SECAO)
def test_cabecalho_secao_aberta(publicado, nome):
    """Cabeçalho das páginas públicas, "Seção aberta" (design: `aria-current`)."""
    endereco, secao = publicado[nome], DA_SECAO[nome]
    cabecalho = fora_do_miolo(abrir(endereco), "header")
    esperado = "page" if endereco == secao else "true"

    for menu in (MENU, MENU_NO_CELULAR):
        marcados = [
            (n.attrs.get("href"), n.attrs["aria-current"])
            for n in navegacao(cabecalho, menu).todos()
            if "aria-current" in n.attrs
        ]
        assert marcados == [(secao, esperado)], menu


def test_cabecalho_secao_aberta_nenhuma_no_inicio():
    """Cabeçalho das páginas públicas, "Seção aberta": no início não há atual."""
    cabecalho = fora_do_miolo(abrir("/"), "header")
    for menu in (MENU, MENU_NO_CELULAR):
        nav = navegacao(cabecalho, menu)
        assert [n for n in nav.todos() if "aria-current" in n.attrs] == []


@pytest.mark.parametrize("nome", PUBLICAS)
def test_cabecalho_celular_sem_javascript(publicado, nome):
    """Cabeçalho das páginas públicas, "Celular sem JavaScript"."""
    cabecalho = fora_do_miolo(abrir(publicado[nome]), "header")
    detalhes = um(
        (
            d
            for d in cabecalho.todos("details")
            if any(n.attrs.get("aria-label") == MENU_NO_CELULAR for n in d.todos("nav"))
        ),
        "<details> com o menu do celular",
    )
    botao = um(
        (n for n in detalhes.filhos if isinstance(n, No) and n.tag == "summary"),
        "<summary>",
    )
    assert "Menu" in f"{botao.texto()} {botao.attrs.get('aria-label', '')}"
    conferir_menu(navegacao(detalhes, MENU_NO_CELULAR))


# Rodapé das páginas públicas.


@pytest.mark.parametrize("nome", PUBLICAS)
def test_rodape_em_toda_pagina(publicado, nome):
    """Rodapé das páginas públicas, "Rodapé em toda página"."""
    conferir_rodape(abrir(publicado[nome]))


# Só links que funcionam.


def seguir_links_do_inicio():
    client = Client()
    inicio = abrir("/", client)
    paginas = {"/": inicio}
    quebrados = []
    for _, href in inicio.links():
        partes = urlsplit(href)
        if partes.scheme in ("mailto", "tel") or partes.netloc:
            continue
        destino = urlsplit(urljoin("/", href))
        caminho = destino.path + (f"?{destino.query}" if destino.query else "")
        if caminho not in paginas:
            resposta = client.get(caminho)
            if resposta.status_code != 200:
                quebrados.append((href, resposta.status_code))
                continue
            html = resposta.get("Content-Type", "").startswith("text/html")
            paginas[caminho] = arvore(resposta) if html else No("#arquivo")
        if not href or href == "#":
            quebrados.append((href, "link sem destino"))
        elif destino.fragment:
            ids = {n.attrs.get("id") for n in paginas[caminho].todos()}
            if unquote(destino.fragment) not in ids:
                quebrados.append((href, "não há o id"))
    assert quebrados == []
    # Os links do cabeçalho e do rodapé estão entre os seguidos.
    for tag in ("header", "footer"):
        enderecos = fora_do_miolo(inicio, tag).enderecos()
        assert {href for _, href in SECOES_DO_MENU} <= enderecos, tag


def test_so_links_que_funcionam_sem_dados():
    """Só links que funcionam, "Links internos": portal sem nada publicado."""
    seguir_links_do_inicio()


def test_so_links_que_funcionam_com_dados(publicado):
    """Só links que funcionam, "Links internos": com itens publicados."""
    seguir_links_do_inicio()


# Página inicial ilustrada.


def test_pagina_inicial_secoes():
    """Página inicial ilustrada, "Seções da página"."""
    pagina = abrir("/")

    assert um(pagina.todos("h1"), "<h1>").texto() == TITULO_DO_INICIO
    enderecos = miolo(pagina).enderecos()
    esperados = {
        "/turismo/",
        "/dinotour/",
        "/artesanato/",
        "/modelos-3d/",
        *AREAS.values(),
    }
    assert esperados <= enderecos, f"faltam: {sorted(esperados - enderecos)}"


def test_pagina_inicial_acoes_nao_se_misturam(publicado):
    """Página inicial ilustrada, "Ações não se misturam"."""
    pagina = abrir("/")
    conteudo = miolo(pagina)

    for area, endereco in AREAS.items():
        assert area in conteudo.texto()
        assert endereco in conteudo.enderecos()
    texto = pagina.texto()
    for da_acao in (
        "Plantio no rio",
        "Oficina de fósseis",
        "Plantamos mudas",
        "Oficina na escola",
    ):
        assert da_acao not in texto
    assert publicado["acao_reflorestamento"] not in pagina.enderecos()
    assert publicado["acao_educacao"] not in pagina.enderecos()


# Título das páginas internas.


@pytest.mark.parametrize("area", AREAS)
def test_titulo_das_paginas_internas_caminho_da_acao(area):
    """Título das páginas internas, "Caminho da página"."""
    slug = "reflorestamento" if area == "Reflorestamento" else "educacao"
    acao = criar_acao(slug, "Mutirão de exemplo", publicada=True)

    pagina = abrir(f"{AREAS[area]}{acao.slug}/")
    caminho = navegacao(pagina, CAMINHO)

    assert caminho.links() == [
        ("Início", "/"),
        ("Ações", "/acoes/"),
        (area, AREAS[area]),
    ]
    assert caminho.texto().endswith("Mutirão de exemplo")
    assert um(pagina.todos("h1"), "<h1>").texto() == "Mutirão de exemplo"


@pytest.mark.parametrize("nome", INTERNAS)
def test_titulo_das_paginas_internas_em_toda_a_secao(publicado, nome):
    """Título das páginas internas, "Caminho da página": turismo, 3D e ações."""
    pagina = abrir(publicado[nome])

    titulo = um(pagina.todos("h1"), "<h1>").texto()
    assert titulo
    links = navegacao(pagina, CAMINHO).links()
    assert links and links[0] == ("Início", "/")
    assert publicado[nome] not in [href for _, href in links], "o último é link"


@pytest.mark.parametrize(
    "endereco",
    [
        "/nao-existe/",
        "/turismo/locais/nao-existe/",
        "/modelos-3d/nao-existe/",
        "/acoes/educacao/nao-existe/",
    ],
)
def test_titulo_das_paginas_internas_pagina_nao_encontrada(endereco):
    """Título das páginas internas, "Página não encontrada"."""
    pagina = abrir(endereco, codigo=404)

    conferir_cabecalho(pagina)
    conferir_rodape(pagina)


# Desenhos decorativos.


def escondido(no):
    while no:
        if no.attrs.get("aria-hidden") == "true":
            return True
        no = no.pai
    return False


def test_desenhos_decorativos_leitor_de_tela(publicado):
    """Desenhos decorativos, "Leitor de tela": a página inicial."""
    pagina = abrir("/")

    desenhos = list(pagina.todos("svg"))
    assert desenhos, "a abertura ilustrada não está na página"
    assert [d.attrs for d in desenhos if not escondido(d)] == []
    # As logos de "Realização e apoio" são conteúdo: anunciadas pelo nome.
    logos = logos_do_rodape(pagina)
    anunciadas = [
        img.attrs.get("src")
        for img in pagina.todos("img")
        # `alt` sem valor é o mesmo que vazio; sem `alt`, o leitor diz o arquivo.
        if img not in logos and ("alt" not in img.attrs or img.attrs["alt"])
    ]
    assert anunciadas == []
    conferir_nomes_das_logos(logos)
    assert [img.attrs for img in logos if escondido(img)] == []


@pytest.mark.parametrize("nome", DA_SECAO)
def test_desenhos_decorativos_leitor_de_tela_nas_outras_paginas(publicado, nome):
    """Desenhos decorativos, "Leitor de tela" (design: todo SVG é decorativo)."""
    pagina = abrir(publicado[nome])
    assert [d.attrs for d in pagina.todos("svg") if not escondido(d)] == []


def declaracoes(css):
    """(propriedade, valor, blocos em volta) de cada declaração do CSS."""
    texto = re.sub(r"/\*.*?\*/", " ", css, flags=re.DOTALL)
    blocos, trecho, aspas, parenteses = [], "", "", 0
    for letra in texto + ";":
        if aspas:
            aspas = "" if letra == aspas else aspas
        elif letra in "\"'":
            aspas = letra
        elif letra in "()":
            parenteses += 1 if letra == "(" else -1
        elif letra == "{" and not parenteses:
            blocos.append(" ".join(trecho.split()).lower())
            trecho = ""
            continue
        elif letra in ";}" and not parenteses:
            propriedade, dois_pontos, valor = trecho.partition(":")
            if dois_pontos and not propriedade.strip().startswith("@"):
                yield propriedade.strip().lower(), valor.strip(), tuple(blocos)
            trecho = ""
            if letra == "}" and blocos:
                blocos.pop()
            continue
        trecho += letra


def so_com_movimento(blocos):
    return any(
        bloco.startswith("@media")
        and re.search(r"prefers-reduced-motion\s*:\s*no-preference", bloco)
        and not re.search(r"\bnot\b|,|\bor\b", bloco)
        for bloco in blocos
    )


def folhas_de_estilo():
    return {
        arquivo.name: arquivo.read_text(encoding="utf-8")
        for arquivo in (RAIZ / "frontend" / "src").glob("*.css")
    }


def animacoes(css):
    return [
        (propriedade, valor, blocos)
        for propriedade, valor, blocos in declaracoes(css)
        if re.fullmatch(r"(-webkit-)?animation(-[a-z-]+)?", propriedade)
    ]


def test_desenhos_decorativos_menos_movimento_nenhuma_animacao():
    """Desenhos decorativos, "Menos movimento": nenhuma animação roda."""
    folhas = folhas_de_estilo()
    embutidas = [s.texto() for s in abrir("/").todos("style")]
    folhas |= {f"<style> {n}": css for n, css in enumerate(embutidas)}
    achadas = {nome: animacoes(css) for nome, css in folhas.items()}

    assert any(achadas.values()), "o CSS não tem a animação das pegadas"
    soltas = [
        (nome, propriedade, valor)
        for nome, lista in achadas.items()
        for propriedade, valor, blocos in lista
        if not so_com_movimento(blocos)
    ]
    assert soltas == []


def test_desenhos_decorativos_menos_movimento_pegadas_todas():
    """Desenhos decorativos, "Menos movimento": sem animação, nada fica apagado."""
    pagina = abrir("/")
    desenhos = list(pagina.todos("svg"))
    assert desenhos, "a abertura ilustrada não está na página"

    apagado = re.compile(r"(opacity\s*:\s*0(?![.\d])|visibility\s*:\s*hidden)")
    for desenho in desenhos:
        for no in (desenho, *desenho.todos()):
            assert no.attrs.get("opacity") != "0", no.attrs
            assert no.attrs.get("visibility") != "hidden", no.attrs
            assert not apagado.search(no.attrs.get("style") or ""), no.attrs
            # Animação dentro do SVG não obedece ao pedido de menos movimento.
            assert not no.tag.startswith("animate"), no.tag

    escondidas = [
        (nome, propriedade, valor, blocos)
        for nome, css in folhas_de_estilo().items()
        for propriedade, valor, blocos in declaracoes(css)
        if apagado.fullmatch(f"{propriedade}:{valor}")
        and not so_com_movimento(blocos)
        and not any(b.startswith("@keyframes") for b in blocos)
    ]
    assert escondidas == []


# Painel sem mudança.


@pytest.mark.parametrize(
    "endereco", ["/painel/", "/painel/locais/", "/painel/modelos/"]
)
def test_painel_sem_mudanca_painel_aberto(client, endereco):
    """Painel sem mudança, "Painel aberto"."""
    client.force_login(personagem("portal"))
    pagina = abrir(endereco, client)

    navegacao(fora_do_miolo(pagina, "header"), "Menu do painel")
    nomes = [n.attrs.get("aria-label") for n in pagina.todos("nav")]
    assert MENU not in nomes and MENU_NO_CELULAR not in nomes
    assert list(pagina.todos("footer")) == []
    assert MARCA not in fora_do_miolo(pagina, "header").texto()


# Escolha de idioma. Ela pode aparecer duas vezes: na barra e dentro do botão "Menu".

IDIOMAS = [
    ("PT", "Português", "/"),
    ("EN", "English", "/en/"),
    ("ES", "Español", "/es/"),
]


def grupos_de_idioma(cabecalho):
    return [
        n
        for n in cabecalho.todos()
        if n.attrs.get("role") == "group"
        and "Idioma" in (n.attrs.get("aria-label") or "")
    ]


def conferir_idiomas(pagina, atual):
    cabecalho = fora_do_miolo(pagina, "header")
    grupos = grupos_de_idioma(cabecalho)
    assert 1 <= len(grupos) <= 2, f"escolhas de idioma no cabeçalho: {len(grupos)}"
    for grupo in grupos:
        assert not grupo.esta_dentro_de("nav"), "a escolha de idioma está em um <nav>"
        assert [href for _, href in grupo.links()] == [e for _, _, e in IDIOMAS]
        for (texto, _), (sigla, nome, _) in zip(grupo.links(), IDIOMAS, strict=True):
            assert re.search(rf"\b{sigla}\b", texto), (sigla, texto)
            assert nome in texto, (nome, texto)
        marcados = [
            (n.attrs.get("href"), n.attrs["aria-current"])
            for n in grupo.todos()
            if "aria-current" in n.attrs
        ]
        assert marcados == [(atual, "true")]


@pytest.mark.parametrize("nome", PUBLICAS)
def test_escolha_de_idioma_pagina_em_portugues(publicado, nome):
    """Escolha de idioma, "Página em português"."""
    conferir_idiomas(abrir(publicado[nome]), "/")


NAO_ESTA_PRONTA = {
    "en": r"(\bnot\b|n['’]t\b)( yet)? (ready|available|finished|complete|translated)",
    "es": r"\bno (está|esta) ((todavía|aún) )?(list[ao]|disponible|terminad[ao]"
    r"|preparad[ao]|traducid[ao])",
}


@pytest.mark.parametrize("idioma", NAO_ESTA_PRONTA)
def test_escolha_de_idioma_sem_traducao(idioma):
    """Escolha de idioma, "Idioma sem tradução"."""
    pagina = abrir(f"/{idioma}/")
    conteudo = miolo(pagina)

    trechos = [
        n for n in (conteudo, *conteudo.todos()) if n.attrs.get("lang") == idioma
    ]
    assert trechos, f'não há trecho com lang="{idioma}" no miolo'
    texto = " ".join(t.texto() for t in trechos).lower()
    assert re.search(NAO_ESTA_PRONTA[idioma], texto), texto
    um(pagina.todos("h1"), "<h1>")
    assert "/" in conteudo.enderecos(), "falta o link para a versão em português"
    assert not re.search(r"\b20\d\d\b", conteudo.texto()), "promete um ano"


@pytest.mark.parametrize("idioma", NAO_ESTA_PRONTA)
def test_escolha_de_idioma_sem_traducao_marca_o_escolhido(idioma):
    """Escolha de idioma, "Idioma sem tradução": o escolhido é o atual."""
    pagina = abrir(f"/{idioma}/")

    conferir_cabecalho(pagina)
    conferir_rodape(pagina)
    conferir_idiomas(pagina, f"/{idioma}/")


# Largura da janela. O CSS não roda nos testes: confere-se o que está escrito nele.

LARGURA_DO_MENU = re.compile(r"min-width\s*:\s*85rem|\bwidth\s*>=\s*85rem")


def menus_da_barra(pagina):
    """O <nav> aberto na barra e o <details> do botão "Menu"."""
    cabecalho = fora_do_miolo(pagina, "header")
    aberto = navegacao(cabecalho, MENU)
    assert not aberto.esta_dentro_de("details")
    botao = navegacao(cabecalho, MENU_NO_CELULAR).pai
    while botao and botao.tag != "details":
        botao = botao.pai
    assert botao, 'o menu do botão "Menu" não está em um <details>'
    return aberto, botao


def regras_do_elemento(no):
    """(propriedade, valor, medidas) das regras de site.css para o elemento.

    `medidas` são os `@media` de largura em volta da regra. As classes vêm do HTML.
    """
    classes = (no.attrs.get("class") or "").lower().split()
    regras = []
    for propriedade, valor, blocos in declaracoes(folhas_de_estilo()["site.css"]):
        seletores = blocos[-1].split(",") if blocos else []
        alvos = [s.split()[-1] for s in seletores if s.split()]
        if any(
            re.search(rf"\.{re.escape(c)}(?![\w-])", alvo)
            for c in classes
            for alvo in alvos
        ):
            medidas = [b for b in blocos if b.startswith("@media") and "width" in b]
            regras.append((propriedade, valor, medidas))
    return regras


def displays(regras, na_janela_larga):
    return [
        valor
        for propriedade, valor, medidas in regras
        if propriedade == "display" and bool(medidas) == na_janela_larga
    ]


def conferir_medida(regras):
    outras = [
        medida
        for _, _, medidas in regras
        for medida in medidas
        if not LARGURA_DO_MENU.search(medida) or re.search(r"\bnot\b|max-", medida)
    ]
    assert outras == [], "regra de menu com outra medida"


def test_cabecalho_botao_menu_no_computador():
    """Cabeçalho das páginas públicas, "Botão "Menu" no computador"."""
    pagina = abrir("/")
    cabecalho = fora_do_miolo(pagina, "header")
    aberto, botao = menus_da_barra(pagina)

    marca = um(
        (a for a in cabecalho.todos("a") if a.texto() == MARCA), "link com a marca"
    )
    assert not marca.esta_dentro_de("details")
    assert any(not g.esta_dentro_de("details") for g in grupos_de_idioma(cabecalho)), (
        "a escolha de idioma não aparece na barra"
    )
    conferir_menu(navegacao(botao, MENU_NO_CELULAR))

    # Abaixo de 85rem, só o botão: o menu aberto está escondido.
    regras_do_aberto = regras_do_elemento(aberto)
    conferir_medida(regras_do_aberto)
    assert displays(regras_do_aberto, na_janela_larga=False)[-1:] == ["none"]
    assert "none" not in displays(regras_do_elemento(botao), na_janela_larga=False)


def test_cabecalho_janela_larga():
    """Cabeçalho das páginas públicas, "Janela larga"."""
    aberto, botao = menus_da_barra(abrir("/"))
    regras_do_aberto = regras_do_elemento(aberto)
    regras_do_botao = regras_do_elemento(botao)

    conferir_medida(regras_do_aberto + regras_do_botao)
    mostra = displays(regras_do_aberto, na_janela_larga=True)
    assert mostra and mostra[-1] != "none", "o menu não abre na barra"
    assert displays(regras_do_botao, na_janela_larga=True)[-1:] == ["none"]


# Cenários acrescentados: logos, cores, componentes, telas, desenhos e movimento.

# (arquivo em realizadores/, o que o texto alternativo precisa dizer)
LOGOS = [
    (
        "governo-da-paraiba",
        [
            r"Governo da Paraíba",
            r"Secretaria (de Estado )?d[ae] Ciência, (e )?Tecnologia, Inovação "
            r"e (do )?Ensino Superior",
        ],
    ),
    ("fapesq", [r"(?i:\bFapesQ)[- ]PB\b"]),
    (
        "if-sertao",
        [
            r"Instituto Federal (de Educação[^()]* )?do Sertão Paraibano",
            r"Campus Sousa",
        ],
    ),
    ("ufpb", [r"\bUFPB\b|Universidade Federal da Paraíba"]),
    ("uepb", [r"\bUEPB\b|Universidade Estadual da Paraíba"]),
    ("ufcg", [r"\bUFCG\b|Universidade Federal de Campina Grande"]),
]
PASTA_DAS_LOGOS = "catalogo/static/catalogo/realizadores"


def logos_do_rodape(pagina):
    """As <img> da parte "Realização e apoio" do rodapé, na ordem."""
    rodape = fora_do_miolo(pagina, "footer")
    titulo = um(
        (
            n
            for n in rodape.todos()
            if re.fullmatch(r"h[1-6]", n.tag) and n.texto() == "Realização e apoio"
        ),
        'título "Realização e apoio" no rodapé',
    )
    parte = titulo.pai
    while parte is not rodape and not list(parte.todos("img")):
        parte = parte.pai
    assert parte is not rodape, '"Realização e apoio" não tem logos'
    return list(parte.todos("img"))


def conferir_nomes_das_logos(logos):
    assert len(logos) == len(LOGOS), [img.attrs.get("src") for img in logos]
    for img, (arquivo, nomes) in zip(logos, LOGOS, strict=True):
        alt = img.attrs.get("alt") or ""
        for nome in nomes:
            assert re.search(nome, alt), (arquivo, nome, alt)


@pytest.mark.parametrize("nome", [*PUBLICAS, "en", "es", "nao_encontrada"])
def test_rodape_logos_de_realizacao_e_apoio(publicado, nome):
    """Rodapé das páginas públicas, "Logos de realização e apoio".

    Cores originais e fundo claro são conferência visual.
    """
    endereco = publicado.get(nome, f"/{nome}/")
    codigo = 404 if nome == "nao_encontrada" else 200

    logos = logos_do_rodape(abrir(endereco, codigo=codigo))

    conferir_nomes_das_logos(logos)
    for img, (arquivo, _) in zip(logos, LOGOS, strict=True):
        caminho = urlsplit(img.attrs.get("src", "")).path
        assert re.search(
            rf"/catalogo/realizadores/{arquivo}(\.[0-9a-f]{{12}})?\.png$", caminho
        ), (arquivo, caminho)
        assert (RAIZ / PASTA_DAS_LOGOS / f"{arquivo}.png").is_file()


CORES = {
    "folhelho": "#2a1e17",
    "osso": "#f1ebdf",
    "osso-claro": "#faf6ee",
    "arenito": "#e3c9a0",
    "arenito-escuro": "#c9a777",
    "ocre": "#d49a2a",
    "ocre-claro": "#f0b84a",
    "oxido": "#9a3b1f",
    "caatinga": "#56613a",
    "caatinga-claro": "#a7b47c",
    "texto-suave": "#5b4a3e",
    "borda": "#d8ccb6",
}
FONTES = {
    "--font-display": ("Big Shoulders Display", "big-shoulders-display"),
    "--font-sans": ("Atkinson Hyperlegible Next", "atkinson-hyperlegible-next"),
}


def valores_de(css, propriedade, seletor=None):
    """Os valores dados à propriedade, em qualquer lugar ou só no seletor."""
    return [
        valor.lower()
        for nome, valor, blocos in declaracoes(css)
        if nome == propriedade
        and (seletor is None or (blocos and blocos[-1] == seletor))
    ]


def tema():
    return (RAIZ / "src" / "styles" / "tema.css").read_text(encoding="utf-8")


def test_cores_fontes_e_medidas_valores_em_uso():
    """Cores, fontes e medidas, "Valores em uso"."""
    folhas = folhas_de_estilo()
    entrada = folhas["portal.css"]
    assert re.search(r'@import\s+"[./]*src/styles/tema\.css"', entrada)
    assert re.search(r'@import\s+"\./site\.css"', entrada)

    for cor, valor in CORES.items():
        assert valores_de(tema(), f"--color-{cor}") == [valor], cor
    # O texto-suave muda com o fundo.
    site = folhas["site.css"]
    for seletor, valor in (
        (".faixa-arenito", "#4a382c"),
        (".cab", "#4a382c"),
        (".faixa-folhelho", "#d9cdb9"),
    ):
        assert valores_de(site, "--color-texto-suave", seletor) == [valor], seletor

    # Fontes do próprio portal: pacotes copiados na construção, nada de fora.
    copia = (RAIZ / "frontend" / "copiar.mjs").read_text(encoding="utf-8")
    for propriedade, (familia, pacote) in FONTES.items():
        [pilha] = valores_de(tema(), propriedade)
        assert pilha.startswith(f'"{familia.lower()} variable"'), pilha
        assert f'@import "@fontsource-variable/{pacote}"' in entrada
        assert pacote in copia
    for nome, css in (folhas | {"tema.css": tema()}).items():
        assert not re.search(r"(url\(|@import)\s*[\"']?\s*(https?:)?//", css), nome
    for no in abrir("/").todos("link"):
        assert not urlsplit(no.attrs.get("href", "")).netloc, no.attrs


def luminancia(cor):
    canais = [int(cor[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais
    ]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(uma, outra):
    clara, escura = sorted((luminancia(uma), luminancia(outra)), reverse=True)
    return (clara + 0.05) / (escura + 0.05)


def test_cores_fontes_e_medidas_contraste():
    """Cores, fontes e medidas, "Contraste" (razão do WCAG)."""

    def cor(nome):
        [valor] = valores_de(tema(), f"--color-{nome}")
        return valor

    [suave_no_arenito] = valores_de(
        folhas_de_estilo()["site.css"], "--color-texto-suave", ".faixa-arenito"
    )
    pares = [
        (cor(texto), cor(fundo))
        for texto, fundos in (
            ("folhelho", ("osso", "osso-claro", "arenito", "ocre")),
            ("oxido", ("osso", "osso-claro")),
            ("osso", ("folhelho",)),
            ("ocre-claro", ("folhelho",)),
        )
        for fundo in fundos
    ]
    pares += [
        (cor("texto-suave"), cor("osso")),
        (cor("texto-suave"), cor("osso-claro")),
        (suave_no_arenito, cor("arenito")),
    ]

    fracos = [par for par in pares if contraste(*par) < 4.5]
    assert fracos == []


AVISO = "Portal em construção: textos e imagens ainda podem mudar."


@pytest.mark.parametrize("nome", [*PUBLICAS, "en", "es", "nao_encontrada"])
def test_componentes_aviso_em_toda_pagina(publicado, nome):
    """Componentes, "Aviso em toda página"."""
    endereco = publicado.get(nome, f"/{nome}/")
    pagina = abrir(endereco, codigo=404 if nome == "nao_encontrada" else 200)

    ordem = list(pagina.todos())
    avisos = [n for n in ordem if n.tag == "p" and n.texto() == AVISO]
    aviso = um(avisos, "parágrafo com o aviso")
    assert ordem.index(aviso) < ordem.index(fora_do_miolo(pagina, "header"))
    assert not aviso.esta_dentro_de("header")


def cartoes(pagina):
    """Os itens de lista do miolo que têm título: os cartões de item."""
    return [
        li
        for li in miolo(pagina).todos("li")
        if any(n.tag in ("h2", "h3") for n in li.todos())
    ]


@pytest.mark.parametrize(
    "nome",
    [
        "turismo",
        "turismo_roteiros",
        "modelos",
        "acoes",
        "acoes_reflorestamento",
        "acoes_educacao",
    ],
)
def test_componentes_cartao_inteiro_clicavel(publicado, nome):
    """Componentes, "Cartão inteiro clicável"."""
    achados = cartoes(abrir(publicado[nome]))

    assert achados, "a lista não tem cartões"
    for cartao in achados:
        link = um(cartao.todos("a"), f"link no cartão {cartao.texto()!r}")
        assert link.pai.tag in ("h2", "h3"), "o link não está no título"
        regras = {(p, v) for p, v, _ in regras_do_elemento(link)}
        assert {("position", "absolute"), ("inset", "0")} <= regras, (
            "o link não cobre o cartão"
        )


def test_conteudo_da_pagina_inicial_ordem_das_partes(publicado):
    """Conteúdo da página inicial, "Ordem das partes"."""
    conteudo = miolo(abrir("/"))

    assert [n.texto() for n in conteudo.todos() if n.tag in ("h1", "h2")] == [
        TITULO_DO_INICIO,
        "Ações do projeto",
        "Explore o Vale de outros jeitos",
        "Visite o Vale dos Dinossauros",
        "Quem faz o projeto",
    ]


TITULOS_E_INTRODUCOES = {
    "turismo": (
        "Locais para visitar",
        "Sítios, pontos turísticos e restaurantes de Sousa e da região.",
    ),
    "turismo_roteiros": (
        "Roteiros",
        "Caminhos prontos, com os pontos na ordem da visita e as distâncias "
        "por estrada.",
    ),
    "turismo_guias": ("Guias", "Quem acompanha você pelos roteiros da região."),
    "modelos": (
        "Modelos 3D",
        "Modelos de paleontologia para ver no navegador, baixar e imprimir.",
    ),
    "acoes": ("Ações do projeto", "Escolha uma área para ver o que ela já fez."),
}


@pytest.mark.parametrize("nome", TITULOS_E_INTRODUCOES)
def test_telas_internas_titulo_e_introducao(publicado, nome):
    """Telas internas, "Título e introdução"."""
    titulo, introducao = TITULOS_E_INTRODUCOES[nome]
    pagina = abrir(publicado[nome])

    assert um(pagina.todos("h1"), "<h1>").texto() == titulo
    um(
        (p for p in miolo(pagina).todos("p") if p.texto() == introducao),
        "parágrafo com a introdução",
    )


def desenho_do_cartao(cartao):
    img = um(cartao.todos("img"), f"desenho no cartão {cartao.texto()!r}")
    assert img.attrs.get("alt") == ""
    achado = re.search(
        r"/paginas/ilustra-([a-z]+)(\.[0-9a-f]{12})?\.svg$",
        urlsplit(img.attrs.get("src", "")).path,
    )
    assert achado, img.attrs.get("src")
    return achado[1]


def desenhos_por_titulo(endereco):
    return {
        um(
            (n for n in cartao.todos() if n.tag in ("h2", "h3")), "título"
        ).texto(): desenho_do_cartao(cartao)
        for cartao in cartoes(abrir(endereco))
        # Na página inicial, os cartões com ícone não têm imagem.
        if endereco != "/" or list(cartao.todos("img"))
    }


def test_telas_internas_cartao_sem_foto_locais_e_areas():
    """Telas internas, "Cartão sem foto": locais e áreas."""
    criar_local("Sítio de Exemplo", "sitio")
    criar_local("Praça de Exemplo", "ponto")
    criar_local("Cantina de Exemplo", "restaurante")
    criar_acao("reflorestamento", "Plantio de exemplo", publicada=True)
    criar_acao("educacao", "Aula de exemplo", publicada=True)

    assert desenhos_por_titulo("/turismo/") == {
        "Sítio de Exemplo": "pegadas",
        "Praça de Exemplo": "caatinga",
        "Cantina de Exemplo": "estratos",
    }
    for endereco in ("/", "/acoes/"):
        achados = desenhos_por_titulo(endereco)
        assert achados.get("Reflorestamento") == "caatinga", endereco
        assert achados.get("Educação") == "escola", endereco
    assert desenhos_por_titulo(AREAS["Reflorestamento"]) == {
        "Plantio de exemplo": "caatinga"
    }
    assert desenhos_por_titulo(AREAS["Educação"]) == {"Aula de exemplo": "escola"}


def test_telas_internas_cartao_sem_foto_modelos_se_alternam(midia):
    """Telas internas, "Cartão sem foto": nos modelos 3D os dois se alternam."""
    for n in range(1, 5):
        modelo_pronto(midia, f"Modelo de exemplo {n}")

    achados = [desenho_do_cartao(c) for c in cartoes(abrir("/modelos-3d/"))]

    assert len(achados) == 4
    assert set(achados) == {"pegadas", "estratos"}
    assert all(a != b for a, b in zip(achados, achados[1:], strict=False)), achados


# arquivo -> (largura, altura, pegadas)
DESENHOS_NA_PAGINA = {
    "abertura": (1440, 560, 9),
    "trilha_vale": (600, 420, 8),
    "trilha_titulo": (400, 250, 6),
    "trilha_idioma": (400, 240, 5),
}
ILUSTRACOES = {
    "pegadas": 7,  # a trilha de seis e a maior apagada
    "estratos": 1,
    "caatinga": 0,
    "escola": 5,
}


def test_desenhos_do_cenario_desenho_repetivel():
    """Desenhos do cenário, "Desenho repetível".

    Sem Node, confere-se o que está gravado (tamanho e pegadas) e que o gerador
    não usa acaso nem relógio. Gerar de novo e comparar é conferência à mão:
    `node gerar-desenhos.mjs` em frontend/ não pode deixar diferença.
    """
    gravados = {
        RAIZ / "templates" / "desenhos" / f"{nome}.html": medidas
        for nome, medidas in DESENHOS_NA_PAGINA.items()
    } | {
        RAIZ / "paginas" / "static" / "paginas" / f"ilustra-{nome}.svg": (
            400,
            300,
            pegadas,
        )
        for nome, pegadas in ILUSTRACOES.items()
    }
    for arquivo, (largura, altura, pegadas) in gravados.items():
        svg = arquivo.read_text(encoding="utf-8")
        caixas = set(re.findall(r'viewBox="([^"]*)"', svg))
        assert caixas == {f"0 0 {largura} {altura}"}, arquivo.name
        assert len(re.findall(r"<use\b", svg)) == pegadas, arquivo.name
    assert (RAIZ / "paginas" / "static" / "paginas" / "pegada.webp").is_file()

    for gerador in ("frontend/gerar-desenhos.mjs", "src/lib/desenhos.ts"):
        codigo = (RAIZ / gerador).read_text(encoding="utf-8")
        assert not re.search(r"Math\.random|Date\.now|new Date|crypto\.", codigo)


def test_movimento_sem_javascript(publicado):
    """Movimento, "Sem JavaScript"."""
    pagina = abrir("/")

    # Nem o HTMX: `base-portal`, requisito "HTMX só onde é usado".
    assert list(pagina.todos("script")) == []
    conteudo = miolo(pagina)
    for no in (conteudo, *conteudo.todos()):
        assert no.tag not in ("script", "noscript"), no.tag
        assert "hidden" not in no.attrs, no.attrs
    for no in pagina.todos():
        presos = [a for a in no.attrs if a.startswith(("hx-", "data-hx-", "on"))]
        assert presos == [], (no.tag, presos)

    # Os movimentos estão no CSS.
    css = folhas_de_estilo()["site.css"]
    for movimento in ("titulo-sobe", "pisar", "parallax", "menu-desce"):
        assert re.search(rf"@keyframes\s+{movimento}\b", css), movimento
        assert any(movimento in valor for _, valor, _ in animacoes(css)), movimento
