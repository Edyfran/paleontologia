"""Mudança add-catalogo-artesaos, issue #42: "Páginas no padrão do catálogo".

Os testes olham a estrutura do HTML. A aparência se confere no navegador.
"""

import re

import pytest
from conftest import (
    CORES,
    RAIZ,
    artesao_no_site,
    categoria_com_cor,
    foto_no_ar,
    imagem_no_ar,
)
from django.contrib.staticfiles import finders
from test_visual_site import abrir, declaracoes, miolo, navegacao, um

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

LISTA = "/artesanato/"
INDICE = "Categorias do catálogo"


def pagina_da(cat, consulta=""):
    return miolo(abrir(f"/artesanato/{cat.slug}/{consulta}"))


def titulo(pagina):
    return um(pagina.todos("h1"), "<h1>").texto()


def imagens(no):
    return [img.attrs["src"] for img in no.todos("img")]


def pegadas(no):
    """A cor de cada pegada, que precisa existir entre os arquivos do portal."""
    cores = []
    for src in imagens(no):
        if achada := re.search(r"/(catalogo/pegada-(\w+)\.png)$", src):
            assert finders.find(achada[1]), src
            cores.append(achada[2])
    return cores


def itens_do_indice():
    indice = navegacao(miolo(abrir(LISTA)), INDICE)
    assert indice.attrs["id"] == "indice"
    return list(indice.todos("li"))


def test_capa_e_indice():
    """Páginas no padrão do catálogo, "Capa e índice"."""
    cats = [
        categoria_com_cor(nome, cor)
        for nome, cor in (("Barro", "ocre"), ("Palha", "roxo"), ("Tecido", "azul"))
    ]
    for cat in cats:
        artesao_no_site(cat)
    categoria_com_cor("Vazia", "verde")

    assert titulo(miolo(abrir(LISTA))) == "Catálogo digital Artesanato de Sousa"
    itens = itens_do_indice()

    assert [pegadas(li) for li in itens] == [["ocre"], ["roxo"], ["azul"]]
    for cat, li in zip(cats, itens, strict=True):
        ((texto, endereco),) = li.links()
        assert cat.nome in texto and "1 artesão" in texto
        assert endereco == f"/artesanato/{cat.slug}/"


def test_indice_vazio():
    """Páginas no padrão do catálogo, "Capa e índice": sem ninguém no site."""
    pagina = miolo(abrir(LISTA))

    assert "Nenhum artesão publicado ainda." in pagina.texto()
    assert not [e for e in pagina.enderecos() if e.startswith("/artesanato/")]


def test_abertura_da_categoria():
    """Páginas no padrão do catálogo, "Abertura da categoria"."""
    cat = categoria_com_cor("Tecido", "verde")
    cat.tecnicas = "Crochê, Macramê"
    cat.save()
    for n in range(13):
        artesao_no_site(cat, nome=f"Pessoa {n:02}")

    for consulta, fichas in (("", 12), ("?pagina=2", 1)):
        pagina = pagina_da(cat, consulta)
        texto = pagina.texto()
        assert titulo(pagina) == "Tecido"
        assert pegadas(pagina)[0] == "verde"
        assert "Crochê, Macramê" in texto
        assert "13 artesãos neste capítulo" in texto
        assert f"{LISTA}#indice" in pagina.enderecos()
        assert len(list(pagina.todos("article"))) == fichas


def test_abertura_com_um_artesao():
    """Páginas no padrão do catálogo, "Abertura da categoria": no singular."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    assert "1 artesão neste capítulo" in pagina_da(cat).texto()


def test_ficha_do_artesao(midia):
    """Páginas no padrão do catálogo, "Ficha do artesão"."""
    cat = categoria_com_cor("Tecido", "azul")
    portfolio = artesao_no_site(
        cat,
        telefone="(83) 3333-0000",
        whatsapp="(83) 98888-0000",
        email_publico="atelie@example.org",
        redes=["https://www.instagram.com/atelie.exemplo/", "https://example.net/loja"],
        endereco="Rua de Exemplo, 10",
        publicar_endereco=True,
        cidade="Sousa - PB",
    )
    foto = foto_no_ar(midia, portfolio)
    produtos = [imagem_no_ar(midia, portfolio) for _ in range(3)]

    ficha = um(pagina_da(cat).todos("article"), "<article>")

    assert um(ficha.todos("h2"), "<h2>").texto() == "Ana de Exemplo"
    fotos = [src for src in imagens(ficha) if src.startswith("/artesanato/imagens/")]
    assert fotos == [
        f"/artesanato/imagens/{foto.pk}.jpg",
        *(f"/artesanato/imagens/{p.pk}/miniatura.jpg" for p in produtos),
    ]
    assert pegadas(ficha) == ["azul"]
    texto = ficha.texto()
    assert "Tecido" in texto and "Peças de exemplo." in texto
    for rotulo, valor in (
        ("WhatsApp", "(83) 98888-0000"),
        ("Telefone", "(83) 3333-0000"),
        ("E-mail", "atelie@example.org"),
        ("Redes e site", "@atelie.exemplo"),
        ("Redes e site", "example.net/loja"),
        ("Cidade", "Sousa - PB"),
        ("Endereço", "Rua de Exemplo, 10"),
    ):
        assert f"{rotulo}: {valor}" in texto
        # O ícone acompanha o valor e não é anunciado duas vezes.
        item = [p for p in ficha.todos("p") if p.texto() == f"{rotulo}: {valor}"][0]
        icone = um(item.todos("img"), "ícone")
        assert icone.attrs["alt"] == ""
        assert finders.find(icone.attrs["src"].removeprefix("/static/"))
    enderecos = ficha.enderecos()
    assert "tel:+558333330000" in enderecos
    assert "https://www.instagram.com/atelie.exemplo/" in enderecos


def test_sem_a_foto_do_artesao(midia):
    """Páginas no padrão do catálogo, "Sem a foto do artesão"."""
    cat = categoria_com_cor("Tecido", "roxo")
    imagem_no_ar(midia, artesao_no_site(cat))

    ficha = um(pagina_da(cat).todos("article"), "<article>")

    # A do quadro e a da categoria.
    assert pegadas(ficha) == ["roxo", "roxo"]
    assert len([s for s in imagens(ficha) if "/artesanato/imagens/" in s]) == 1


def test_foto_deitada(midia):
    """Páginas no padrão do catálogo, "Foto deitada": a altura é a da foto."""
    cat = categoria_com_cor()
    foto = foto_no_ar(midia, artesao_no_site(cat), tamanho=(400, 150))
    (retrato,) = [
        img for img in pagina_da(cat).todos("img") if str(foto.pk) in img.attrs["src"]
    ]
    classes = {f".{c}" for c in retrato.attrs["class"].split()}

    css = (RAIZ / "frontend" / "src" / "catalogo.css").read_text(encoding="utf-8")
    alturas = [
        valor
        for propriedade, valor, blocos in declaracoes(css)
        if propriedade == "height"
        and blocos
        and any(s.split()[-1] in classes for s in blocos[-1].split(",") if s.strip())
    ]

    assert alturas and set(alturas) == {"auto"}


@pytest.mark.parametrize("cor", CORES)
def test_categoria_nova(cor):
    """Páginas no padrão do catálogo, "Categoria nova"."""
    for n, outra in enumerate(CORES):
        artesao_no_site(categoria_com_cor(f"Categoria {n}", outra))
    nova = categoria_com_cor("Sexta", cor)
    artesao_no_site(nova)

    itens = itens_do_indice()
    pagina = pagina_da(nova)

    assert len(itens) == 6
    assert pegadas(itens[-1]) == [cor]
    assert titulo(pagina) == "Sexta"
    assert set(pegadas(pagina)) == {cor}
    assert len(list(pagina.todos("article"))) == 1
