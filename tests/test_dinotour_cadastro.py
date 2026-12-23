"""Mudança add-dinotour, issue #32: cadastro em uma tela e tabela do painel.

Requisito "Cadastro em uma tela".
"""

import html
import re

import pytest
from conftest import (
    COORDENADAS,
    NOVO_SITIO,
    PAINEL_DINOTOUR,
    VAZAMENTO,
    arquivo_enviado,
    arquivos_no_disco,
    bytes_de_imagem,
    consertar_o_log,
    criar_local,
    criar_sitio,
    criar_video,
    efetivando,
    formulario_com,
    foto_360,
    foto_do_sitio,
    itens_do_log,
    pagina_do_sitio,
    pede_login,
    personagem,
    quebrar_o_log,
    tem_erro,
    texto_visivel,
    url_da_foto,
    versao_pronta,
)
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

MB = 1024 * 1024
NOME = "Serra Inventada"
NAO_PODEM = ("guia", "artesao", "sem_papel", "com_modelos_3d", "adm_turismo")


@pytest.fixture
def adm(client):
    client.force_login(personagem("adm_dinotour"))
    return client


def sitios():
    from dinotour.models import Sitio

    return Sitio.objects.order_by("pk")


def midias():
    from dinotour.models import Midia

    return Midia.objects.order_by("criado_em")


def cadastrar(client, foto=None, foto_360_=None, **campos):
    """POST do formulário de sítio novo. `foto` e `foto_360_` são os bytes."""
    dados = {
        "nome": NOME,
        "descricao": "Pegadas na laje.",
        "coordenadas": COORDENADAS,
    } | campos
    if foto is not None:
        dados["foto"] = arquivo_enviado(foto, "normal.jpg")
    if foto_360_ is not None:
        dados["foto_360"] = arquivo_enviado(foto_360_, "volta.jpg")
    with efetivando():
        return client.post(NOVO_SITIO, dados)


def nada_gravado(pasta):
    assert not sitios().exists()
    assert not midias().exists()
    assert arquivos_no_disco(pasta) == set()
    assert not itens_do_log()


def formularios(fonte):
    """(atributos, conteúdo) de cada formulário da página."""
    return re.findall(r"(?s)<form\b([^>]*)>(.*?)</form>", fonte)


# A tela.


@pytest.mark.parametrize("endereco", [PAINEL_DINOTOUR, NOVO_SITIO])
def test_formulario_e_tabela_na_mesma_tela(adm, endereco):
    """Cadastro em uma tela (design: o painel e o GET de `novo/` são a mesma tela)."""
    sitio = criar_sitio("Sítio que já existe")

    resposta = adm.get(endereco)

    campos = formulario_com(resposta, "coordenadas")["campos"]
    esperados = {"nome", "descricao", "coordenadas", "foto", "foto_360"}
    assert esperados <= set(campos)
    assert "ocultar_coordenadas" not in campos, "veio marcada"
    ((atributos, conteudo),) = [
        f for f in formularios(resposta.text) if 'name="foto_360"' in f[1]
    ]
    assert f'action="{NOVO_SITIO}"' in atributos
    assert 'enctype="multipart/form-data"' in atributos
    assert 'method="post"' in atributos.lower()
    assert "csrfmiddlewaretoken" in conteudo
    for nome in ("foto", "foto_360"):
        (entrada,) = re.findall(rf'<input\b[^>]*name="{nome}"[^>]*>', conteudo)
        assert 'type="file"' in entrada and "required" not in entrada
    assert "<table" in resposta.text and sitio.nome in texto_visivel(resposta)


# Criar.


@pytest.mark.parametrize(
    "com_foto, com_360",
    [(True, True), (True, False), (False, True), (False, False)],
    ids=["as-duas", "so-normal", "so-360", "sem-foto"],
)
def test_sitio_novo_com_fotos(adm, midia, com_foto, com_360):
    """Cadastro em uma tela, "Sítio novo com fotos"; as duas são opcionais."""
    resposta = cadastrar(
        adm,
        foto=bytes_de_imagem(tamanho=(30, 20)) if com_foto else None,
        foto_360_=foto_360() if com_360 else None,
    )

    sitio = sitios().get()
    assert resposta.status_code == 302
    assert resposta["Location"] == f"{PAINEL_DINOTOUR}{sitio.pk}/"
    esperadas = {}
    if com_foto:
        esperadas["foto"] = f"Foto de {NOME}"
    if com_360:
        esperadas["foto360"] = f"Vista em 360 graus de {NOME}"
    gravadas = {m.tipo: m for m in midias()}
    assert {t: m.titulo for t, m in gravadas.items()} == esperadas
    assert midias().count() == len(esperadas)
    assert all(m.sitio_id == sitio.pk for m in gravadas.values())
    assert arquivos_no_disco(midia) == {
        midia / m.arquivo.name for m in gravadas.values()
    }
    pagina = Client().get(pagina_do_sitio(sitio)).content.decode()
    for uma in gravadas.values():
        assert url_da_foto(uma) in pagina
        assert Client().get(url_da_foto(uma)).status_code == 200


def test_titulos_cortados_em_120(adm):
    """Cadastro em uma tela (design: título gerado, cortado em 120 caracteres)."""
    nome = "a" * 120

    resposta = cadastrar(adm, foto=bytes_de_imagem(), foto_360_=foto_360(), nome=nome)

    assert resposta.status_code == 302
    titulos = {m.tipo: m.titulo for m in midias()}
    assert titulos == {
        "foto": f"Foto de {nome}"[:120],
        "foto360": f"Vista em 360 graus de {nome}"[:120],
    }


def test_coordenadas_ocultas_no_cadastro(adm):
    """Cadastro em uma tela: a opção de ocultar vale desde a criação."""
    resposta = cadastrar(adm, foto=bytes_de_imagem(), ocultar_coordenadas="on")

    assert resposta.status_code == 302
    assert sitios().get().ocultar_coordenadas is True


def test_fotos_seguem_as_regras_do_envio(adm, midia):
    """Cadastro em uma tela (design: regras do envio de uma foto, sem metadados)."""
    from PIL import Image

    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    exif[0x8825] = {1: "S", 2: (6.0, 45.0, 0.0), 3: "W", 4: (38.0, 13.0, 0.0)}

    resposta = cadastrar(
        adm,
        foto=bytes_de_imagem(tamanho=(3000, 1200), exif=exif),
        foto_360_=foto_360(exif=exif) + bytes(11 * MB),
    )

    assert resposta.status_code == 302
    gravadas = {m.tipo: m for m in midias()}
    assert (gravadas["foto"].largura, gravadas["foto"].altura) == (2000, 800)
    for uma in gravadas.values():
        dados = (midia / uma.arquivo.name).read_bytes()
        for trecho in (b"Exif", b"secreta", b"GPano", b"xmpmeta"):
            assert trecho not in dados, (uma.tipo, trecho)


def test_log_do_cadastro(adm):
    """Cadastro em uma tela (design: log do sítio e de cada foto)."""
    cadastrar(adm, foto=bytes_de_imagem(), foto_360_=foto_360())

    itens = itens_do_log()

    item = f"Sítio {NOME}"
    assert itens[0][:2] == ("criou", item)
    assert all(i[1] == item and i[3] == "dinotour" for i in itens)
    assert sorted((i[0], i[2]) for i in itens[1:]) == [
        ("alterou", f"foto 360 enviada: Vista em 360 graus de {NOME}"),
        ("alterou", f"foto enviada: Foto de {NOME}"),
    ]


# Ou tudo, ou nada.


RECUSAS = {
    "360-sem-metadata": lambda: (
        bytes_de_imagem(),
        bytes_de_imagem(tamanho=(200, 100)),
    ),
    "360-quadrada": lambda: (bytes_de_imagem(), foto_360(tamanho=(100, 100))),
    "normal-nao-e-imagem": lambda: (b"isto nao e imagem", foto_360()),
    "normal-acima-de-10-mb": lambda: (bytes_de_imagem() + bytes(10 * MB), None),
    "so-360-sem-metadata": lambda: (None, bytes_de_imagem(tamanho=(200, 100))),
}


@pytest.mark.parametrize("caso", RECUSAS)
def test_foto_recusada_nao_deixa_sitio(adm, midia, caso):
    """Cadastro em uma tela (design: ou tudo é gravado, ou nada)."""
    foto, volta = RECUSAS[caso]()

    resposta = cadastrar(adm, foto=foto, foto_360_=volta)

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    nada_gravado(midia)


@pytest.mark.parametrize(
    "campos", [{"nome": ""}, {"coordenadas": "91, 0"}, {"descricao": "a" * 5001}]
)
def test_campo_recusado_nao_grava_as_fotos(adm, midia, campos):
    """Cadastro em uma tela: com erro em um campo, nem as fotos ficam."""
    resposta = cadastrar(adm, foto=bytes_de_imagem(), foto_360_=foto_360(), **campos)

    assert resposta.status_code == 200 and tem_erro(resposta)
    nada_gravado(midia)


def test_erro_devolve_o_que_foi_digitado(adm, midia):
    """Cadastro em uma tela (design: a mesma tela volta com o que foi digitado)."""
    outro = criar_sitio("Sítio que já existe")

    resposta = cadastrar(
        adm,
        foto_360_=bytes_de_imagem(tamanho=(200, 100)),
        ocultar_coordenadas="on",
    )

    campos = formulario_com(resposta, "coordenadas")["campos"]
    assert campos["nome"] == NOME
    assert campos["descricao"].strip() == "Pegadas na laje."
    assert campos["coordenadas"] == COORDENADAS
    assert "ocultar_coordenadas" in campos
    assert {"foto", "foto_360"} <= set(campos)
    assert "<table" in resposta.text and outro.nome in texto_visivel(resposta)


def test_sem_log_nao_fica_sitio_nem_arquivo(midia):
    """Cadastro em uma tela (design: ou tudo é gravado, ou nada)."""
    client = Client(raise_request_exception=False)
    client.force_login(personagem("adm_dinotour"))
    quebrar_o_log()
    try:
        resposta = cadastrar(client, foto=bytes_de_imagem(), foto_360_=foto_360())
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert not sitios().exists() and not midias().exists()
    assert arquivos_no_disco(midia) == set()


# Quem pode.


@pytest.mark.parametrize("quem", NAO_PODEM)
def test_quem_nao_administra_nao_cadastra_com_fotos(client, midia, quem):
    """Cadastro em uma tela: quem não administra o Dinotour leva 403."""
    client.force_login(personagem(quem))

    resposta = cadastrar(client, foto=bytes_de_imagem(), foto_360_=foto_360())

    assert resposta.status_code == 403
    nada_gravado(midia)


def test_visitante_e_csrf_no_cadastro_com_fotos(midia):
    """Cadastro em uma tela: sem login ou sem o código do formulário, nada."""
    pede_login(cadastrar(Client(), foto=bytes_de_imagem()), NOVO_SITIO)
    client = Client(enforce_csrf_checks=True)
    client.force_login(personagem("adm_dinotour"))
    assert cadastrar(client, foto=bytes_de_imagem()).status_code == 403
    nada_gravado(midia)


# A tabela.


def linha_da_tabela(resposta, nome):
    """(HTML, texto de cada célula) da linha do sítio."""
    (tabela,) = re.findall(r"(?s)<table\b.*?</table>", resposta.content.decode())
    linhas = [
        linha
        for linha in re.findall(r"(?s)<tr\b.*?</tr>", tabela)
        if nome in html.unescape(linha)
    ]
    assert len(linhas) == 1, (nome, len(linhas))
    celulas = [
        " ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split())
        for c in re.findall(r"(?s)<t[dh]\b[^>]*>(.*?)</t[dh]>", linhas[0])
    ]
    return linhas[0], celulas


def contagens(celulas):
    """Fotos, fotos 360 e vídeos prontos: as células que começam por um número."""
    return [int(m[1]) for c in celulas if (m := re.match(r"(\d+)(?!\S)", c))]


def test_tabela(adm, midia):
    """Cadastro em uma tela, "Tabela"."""
    cheio = criar_sitio("Serra Cheia")
    capa = foto_do_sitio(midia, cheio)
    for _ in range(2):
        foto_do_sitio(midia, cheio)
    for _ in range(2):
        foto_do_sitio(midia, cheio, tipo="foto360")
    video = criar_video(cheio)
    versao_pronta(midia, video, "8k")
    versao_pronta(midia, video, "4k")
    criar_video(cheio, "Sem arquivo")
    vazio = criar_sitio("Laje Vazia")

    resposta = adm.get(PAINEL_DINOTOUR)

    cabecalho = re.search(r"(?s)<table\b.*?</tr>", resposta.text)[0]
    assert "360" in cabecalho and "<th" in cabecalho
    linha, celulas = linha_da_tabela(resposta, "Serra Cheia")
    assert contagens(celulas) == [3, 2, 1]
    assert url_da_foto(capa) in linha and "Sem foto" not in linha
    assert VAZAMENTO.search(" ".join(celulas))
    assert "ocultas" not in " ".join(celulas)
    for sitio in (cheio, vazio):
        linha, celulas = linha_da_tabela(resposta, sitio.nome)
        assert f'href="{PAINEL_DINOTOUR}{sitio.pk}/"' in linha
        assert f'href="{pagina_do_sitio(sitio)}"' in linha
        texto = " ".join(celulas)
        assert "Editar" in texto and "Ver a página" in texto and "Excluir" in texto
    linha, celulas = linha_da_tabela(resposta, "Laje Vazia")
    assert contagens(celulas) == [0, 0, 0]
    assert "Sem foto" in " ".join(celulas) and "<img" not in linha


@pytest.mark.parametrize("como", ["opcao", "local"])
def test_tabela_diz_ocultas(adm, como):
    """Cadastro em uma tela (design: coordenadas com "ocultas" quando for o caso)."""
    sitio = criar_sitio("Gruta", ocultar_coordenadas=como == "opcao")
    if como == "local":
        criar_local(sitio=sitio, ocultar_coordenadas=True)

    _, celulas = linha_da_tabela(adm.get(PAINEL_DINOTOUR), "Gruta")

    assert "ocultas" in " ".join(celulas)


def test_excluir_pela_tabela_pede_confirmacao_e_usa_post(adm):
    """Cadastro em uma tela, "Tabela": excluir só por POST, com confirmação."""
    sitio = criar_sitio("Laje")
    endereco = f"{PAINEL_DINOTOUR}{sitio.pk}/excluir/"

    linha, _ = linha_da_tabela(adm.get(PAINEL_DINOTOUR), "Laje")

    # Como nas outras telas do painel: o botão fica dentro de um <details>.
    (confirmacao,) = re.findall(r"(?s)<details\b.*?</details>", linha)
    ((atributos, conteudo),) = formularios(confirmacao)
    assert f'action="{endereco}"' in atributos
    assert 'method="post"' in atributos.lower()
    assert "csrfmiddlewaretoken" in conteudo and "<button" in conteudo
    assert f'href="{endereco}"' not in linha
    assert adm.get(endereco).status_code == 405
    assert sitios().filter(pk=sitio.pk).exists()


def test_consultas_da_tabela_nao_crescem(adm, midia):
    """Cadastro em uma tela: as consultas não dependem da quantidade de sítios."""

    def semear():
        sitio = criar_sitio("Mais um")
        foto_do_sitio(midia, sitio)
        foto_do_sitio(midia, sitio, tipo="foto360")
        versao_pronta(midia, criar_video(sitio))
        criar_local(sitio=sitio, ocultar_coordenadas=True)

    def contar():
        with CaptureQueriesContext(connection) as capturadas:
            resposta = adm.get(PAINEL_DINOTOUR)
        assert resposta.status_code == 200 and "<table" in resposta.text
        return len(capturadas)

    semear()
    antes = contar()
    for _ in range(6):
        semear()
    assert contar() == antes
