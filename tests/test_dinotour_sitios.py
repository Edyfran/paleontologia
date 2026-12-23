"""Mudança add-dinotour, issue #10: sítios e mídias no painel.

Requisitos "Sítios cadastráveis", "Várias mídias por sítio", "Versões menores do
vídeo" (o aviso no painel) e "Opção de ocultar as coordenadas". O envio do vídeo
está em test_dinotour_envio.py e as fotos, em test_dinotour_fotos.py.
"""

import html
import re
import uuid
from decimal import Decimal

import pytest
from conftest import (
    COORDENADAS,
    DINOTOUR,
    LATITUDE,
    LONGITUDE,
    NOVO_SITIO,
    PAINEL_DINOTOUR,
    VAZAMENTO,
    arquivos_no_disco,
    comecar_envio,
    criar_pessoa,
    criar_sitio,
    criar_video,
    efetivando,
    enviar_foto_360,
    formulario_com,
    foto_do_sitio,
    itens_do_log,
    mandar_parte,
    no_dinotour,
    pagina_do_sitio,
    pede_login,
    personagem,
    quebrar_o_log,
    tem_erro,
    texto_visivel,
    versao_pronta,
)
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("senhas_rapidas", "midia", "disco"),
]

PODEM = ("adm_dinotour", "portal")
NAO_PODEM = (
    "guia",
    "artesao",
    "sem_papel",
    "com_modelos_3d",
    "adm_turismo",
    "adm_artesaos",
)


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


def dados(**campos):
    valores = {
        "nome": "Serrote do Letreiro",
        "descricao": "Pegadas e gravuras.",
        "coordenadas": COORDENADAS,
    } | campos
    return {chave: valor for chave, valor in valores.items() if valor is not None}


def cadastrar(client, **campos):
    with efetivando():
        return client.post(NOVO_SITIO, dados(**campos))


def editar(client, sitio, **campos):
    with efetivando():
        return client.post(f"{PAINEL_DINOTOUR}{sitio.pk}/", dados(**campos))


def cenario(pasta):
    """Um sítio com um vídeo (com versão) e uma foto."""
    sitio = criar_sitio()
    video = criar_video(sitio)
    versao = versao_pronta(pasta, video)
    foto = foto_do_sitio(pasta, sitio)
    return sitio, video, versao, foto


# Cadastro.


def test_sitio_novo(client, adm):
    """Sítios cadastráveis, "Sítio novo": aparece no Dinotour."""
    assert cadastrar(adm).status_code == 302
    sitio = sitios().get()
    assert (sitio.nome, sitio.descricao) == (
        "Serrote do Letreiro",
        "Pegadas e gravuras.",
    )
    assert (sitio.latitude, sitio.longitude) == (Decimal(LATITUDE), Decimal(LONGITUDE))
    assert sitio.slug and sitio.ocultar_coordenadas is False

    visitante = Client()
    lista = visitante.get(DINOTOUR)
    assert "Serrote do Letreiro" in texto_visivel(lista)
    assert pagina_do_sitio(sitio) in lista.content.decode()
    pagina = visitante.get(pagina_do_sitio(sitio))
    visivel = texto_visivel(pagina)
    assert "Pegadas e gravuras." in visivel and VAZAMENTO.search(visivel)


def test_cadastro_novo_nasce_com_as_coordenadas_a_mostra(adm):
    """Opção de ocultar, "Cadastro novo": desligada, com coordenadas e rota."""
    formulario = formulario_com(adm.get(NOVO_SITIO), "coordenadas")
    assert "ocultar_coordenadas" not in formulario["campos"], "veio marcada"
    cadastrar(adm)
    corpo = Client().get(pagina_do_sitio(sitios().get())).content.decode()
    (rota,) = re.findall(r'href="(https://www\.google\.com/maps/dir/[^"]*)"', corpo)
    rota = html.unescape(rota)
    assert LATITUDE in rota and LONGITUDE in rota


def test_descricao_opcional_e_limites(adm):
    """Sítios cadastráveis (design: nome até 120 e descrição até 5.000)."""
    assert cadastrar(adm, nome="a" * 120, descricao="b" * 5000).status_code == 302
    assert cadastrar(adm, descricao="").status_code == 302
    assert sitios().count() == 2


@pytest.mark.parametrize(
    "campos",
    [
        {"nome": ""},
        {"nome": "a" * 121},
        {"descricao": "a" * 5001},
        {"coordenadas": ""},
        {"coordenadas": "-6,759123, -38,231456"},
        {"coordenadas": "91, 0"},
        {"coordenadas": "0, 181"},
        {"coordenadas": "nan, 0"},
    ],
)
def test_campos_recusados(adm, campos):
    """Sítios cadastráveis (design: limites e coordenadas iguais às do local)."""
    resposta = cadastrar(adm, **campos)
    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not sitios().exists()


def test_slug_unico_e_nao_muda_ao_renomear(adm):
    """Sítios cadastráveis (design: slug gerado na criação)."""
    cadastrar(adm)
    cadastrar(adm)
    primeiro, segundo = sitios()
    assert primeiro.slug != segundo.slug
    antes = primeiro.slug
    assert editar(adm, primeiro, nome="Outro nome").status_code == 302
    primeiro.refresh_from_db()
    assert (primeiro.nome, primeiro.slug) == ("Outro nome", antes)


def test_edicao_abre_com_o_que_esta_gravado(adm):
    """Sítios cadastráveis: o formulário vem preenchido."""
    sitio = criar_sitio(ocultar_coordenadas=True, descricao="Trilha curta.")
    pagina = adm.get(f"{PAINEL_DINOTOUR}{sitio.pk}/")
    campos = formulario_com(pagina, "coordenadas")["campos"]
    assert campos["nome"] == sitio.nome
    assert campos["descricao"].strip() == "Trilha curta."
    assert LATITUDE in campos["coordenadas"] and LONGITUDE in campos["coordenadas"]
    assert "ocultar_coordenadas" in campos and campos["versao"]


def test_aba_antiga_nao_mostra_de_novo_as_coordenadas(adm):
    """Opção de ocultar (design: formulário com `versao` antiga não grava)."""
    sitio = criar_sitio()
    pagina = adm.get(f"{PAINEL_DINOTOUR}{sitio.pk}/")
    versao = formulario_com(pagina, "coordenadas")["campos"]["versao"]
    outra = Client()
    outra.force_login(personagem("portal"))
    assert (
        editar(outra, sitio, versao=versao, ocultar_coordenadas="on").status_code == 302
    )
    antes = len(itens_do_log())

    resposta = editar(adm, sitio, versao=versao, descricao="Texto corrigido")

    assert resposta.status_code == 200 and "Texto corrigido" in resposta.text
    sitio.refresh_from_db()
    assert sitio.ocultar_coordenadas and sitio.descricao != "Texto corrigido"
    assert len(itens_do_log()) == antes


def test_menu_publico_e_do_painel(client):
    """Sítios cadastráveis (design: "Dinotour" nos menus)."""
    for endereco in ("/", "/modelos-3d/"):
        assert f'href="{DINOTOUR}"' in Client().get(endereco).content.decode()
    for quem in PODEM + NAO_PODEM:
        client.force_login(personagem(quem))
        pagina = client.get("/painel/").content.decode()
        assert (f'href="{PAINEL_DINOTOUR}"' in pagina) is (quem in PODEM), quem


# Quem pode.


def test_funcao_que_decide_quem_administra():
    """Sítios cadastráveis (design: `pode_administrar_dinotour`)."""
    from django.contrib.auth.models import AnonymousUser

    from contas.permissoes import pode_administrar_dinotour

    for quem in PODEM:
        assert pode_administrar_dinotour(personagem(quem)) is True, quem
    for quem in NAO_PODEM:
        assert pode_administrar_dinotour(personagem(quem)) is False, quem
    assert pode_administrar_dinotour(AnonymousUser()) is False
    inativo = criar_pessoa("inativo", ("administrador", "dinotour"), is_active=False)
    assert pode_administrar_dinotour(inativo) is False


def telas(sitio, video, versao):
    """Todos os endereços do painel, menos os de envio (test_dinotour_envio.py)."""
    base = PAINEL_DINOTOUR
    return [
        ("get", base),
        ("get", NOVO_SITIO),
        ("post", NOVO_SITIO),
        ("get", f"{base}{sitio.pk}/"),
        ("post", f"{base}{sitio.pk}/"),
        ("post", f"{base}{sitio.pk}/excluir/"),
        ("post", f"{base}{sitio.pk}/fotos/"),
        ("post", f"{base}{sitio.pk}/videos/"),
        ("get", f"{base}midias/{video.pk}/"),
        ("post", f"{base}midias/{video.pk}/"),
        ("post", f"{base}midias/{video.pk}/excluir/"),
        ("post", f"{base}versoes/{versao.pk}/excluir/"),
    ]


def retrato(pasta):
    from dinotour.models import Midia, Sitio, Versao

    linhas = [list(m.objects.order_by("pk").values()) for m in (Sitio, Midia, Versao)]
    return linhas, arquivos_no_disco(pasta), itens_do_log()


INVASAO = dados(nome="Invadido", titulo="Invadido", tipo="foto")


@pytest.mark.parametrize("quem", NAO_PODEM)
def test_quem_nao_administra(client, midia, quem):
    """Sítios cadastráveis: quem não administra o Dinotour leva 403 em tudo."""
    sitio, video, versao, _ = cenario(midia)
    antes = retrato(midia)
    client.force_login(personagem(quem))
    for metodo, endereco in telas(sitio, video, versao):
        envio = INVASAO if metodo == "post" else {}
        resposta = getattr(client, metodo)(endereco, envio)
        assert resposta.status_code == 403, (metodo, endereco)
    assert retrato(midia) == antes


def test_visitante_vai_para_a_entrada(client, midia):
    """Sítios cadastráveis: sem login, nada é mostrado nem gravado."""
    sitio, video, versao, _ = cenario(midia)
    antes = retrato(midia)
    for metodo, endereco in telas(sitio, video, versao):
        envio = INVASAO if metodo == "post" else {}
        pede_login(getattr(client, metodo)(endereco, envio), endereco)
    assert retrato(midia) == antes


def test_excluir_e_criar_so_por_post(adm, midia):
    """Sítios cadastráveis (design: excluir, fotos e vídeos só por POST)."""
    sitio, video, versao, _ = cenario(midia)
    antes = retrato(midia)
    base = PAINEL_DINOTOUR
    for endereco in (
        f"{base}{sitio.pk}/excluir/",
        f"{base}{sitio.pk}/fotos/",
        f"{base}{sitio.pk}/videos/",
        f"{base}midias/{video.pk}/excluir/",
        f"{base}versoes/{versao.pk}/excluir/",
    ):
        assert adm.get(endereco).status_code == 405, endereco
    assert retrato(midia) == antes


def test_post_sem_csrf(midia):
    """Sítios cadastráveis: POST sem o código do formulário é recusado."""
    sitio, video, versao, _ = cenario(midia)
    client = Client(enforce_csrf_checks=True)
    client.force_login(personagem("adm_dinotour"))
    antes = retrato(midia)
    for metodo, endereco in telas(sitio, video, versao):
        if metodo == "post":
            assert client.post(endereco, INVASAO).status_code == 403, endereco
    assert retrato(midia) == antes


@pytest.mark.parametrize("quem", PODEM)
def test_quem_administra_cria_edita_e_exclui(client, quem):
    """Sítios cadastráveis: administrador do Dinotour e do portal podem tudo."""
    client.force_login(personagem(quem))
    assert cadastrar(client).status_code == 302
    sitio = sitios().get()
    assert f"{PAINEL_DINOTOUR}{sitio.pk}/" in client.get(PAINEL_DINOTOUR).text
    assert editar(client, sitio, nome="Renomeado").status_code == 302
    assert no_dinotour(client, f"{sitio.pk}/excluir/").status_code == 302
    assert not sitios().exists()


# Vídeos e mídias.


def test_criar_video_sem_arquivo(adm):
    """Várias mídias (design: o vídeo é criado só com o título)."""
    sitio = criar_sitio()
    for n in (1, 2):
        resposta = no_dinotour(adm, f"{sitio.pk}/videos/", {"titulo": f"Volta {n}"})
        assert resposta.status_code == 302
    assert [(m.tipo, m.titulo, m.sitio_id) for m in midias()] == [
        ("video360", "Volta 1", sitio.pk),
        ("video360", "Volta 2", sitio.pk),
    ]
    assert itens_do_log()[0] == (
        "alterou",
        f"Sítio {sitio.nome}",
        "vídeo criado: Volta 1",
        "dinotour",
    )


@pytest.mark.parametrize("titulo", ["", "a" * 121])
def test_video_sem_titulo(adm, titulo):
    """Várias mídias (design: título obrigatório, até 120)."""
    sitio = criar_sitio()
    resposta = no_dinotour(adm, f"{sitio.pk}/videos/", {"titulo": titulo})
    assert resposta.status_code in (200, 302, 400)
    assert not midias().exists()
    assert not itens_do_log()


def test_mudar_o_titulo(adm, midia):
    """Várias mídias (design: a tela da mídia muda o título)."""
    sitio, video, _, foto = cenario(midia)
    for uma in (video, foto):
        resposta = no_dinotour(adm, f"midias/{uma.pk}/", {"titulo": f"Novo {uma.tipo}"})
        assert resposta.status_code == 302
        uma.refresh_from_db()
        assert uma.titulo == f"Novo {uma.tipo}"
    assert itens_do_log()[0][2] == "título alterado: Novo video360"
    no_dinotour(adm, f"midias/{video.pk}/", {"titulo": ""})
    video.refresh_from_db()
    assert video.titulo == "Novo video360"
    assert len(itens_do_log()) == 2


def test_lembrete_sobre_rosto_de_crianca(adm, midia):
    """Fotos (design: os formulários lembram de não publicar rosto de criança)."""
    sitio = criar_sitio()
    pagina = texto_visivel(adm.get(f"{PAINEL_DINOTOUR}{sitio.pk}/"))
    assert len(re.findall("crianças?", pagina, re.IGNORECASE)) >= 2


def test_tela_do_video_envia_com_javascript(adm):
    """Envio que continua (design: `envio.js`, e a tela avisa do JavaScript)."""
    video = criar_video(criar_sitio())
    endereco = f"{PAINEL_DINOTOUR}midias/{video.pk}/"
    antes = adm.get(endereco)
    assert antes.status_code == 200
    assert "JavaScript" in antes.text
    assert any(
        s.endswith("js/envio.js") for s in re.findall(r'src="([^"]+)"', antes.text)
    )


def test_aviso_de_so_8k(adm, midia):
    """Versões menores, "Só 8K" (design: parte dos aparelhos não toca)."""
    video = criar_video(criar_sitio())
    versao_pronta(midia, video, "8k")

    pagina = texto_visivel(adm.get(f"{PAINEL_DINOTOUR}midias/{video.pk}/"))

    assert "4K" in pagina and "leve" in pagina.lower()
    assert "aparelho" in pagina.lower()


def test_painel_diz_por_que_a_versao_nao_aparece(adm, midia):
    """Coordenadas ocultas (design: o painel explica a versão com localização)."""
    video = criar_video(criar_sitio(ocultar_coordenadas=True))
    versao_pronta(midia, video, tem_local=True)
    pagina = texto_visivel(adm.get(f"{PAINEL_DINOTOUR}midias/{video.pk}/"))
    assert "localização" in pagina.lower()


# Exclusões.


def com_envio_aberto(client, video):
    envio = comecar_envio(client, video, 5000).json()["envio"]
    assert mandar_parte(client, envio, 0, b"a" * 100).status_code == 200
    return envio


def arquivo_de(pasta, objeto):
    return pasta / objeto.arquivo.name


def test_excluir_o_sitio_apaga_tudo(adm, midia):
    """Sítios cadastráveis (design: exclui o sítio com tudo dele)."""
    sitio, video, _, _ = cenario(midia)
    com_envio_aberto(adm, video)
    outro, _, versao_do_outro, foto_do_outro = cenario(midia)

    assert no_dinotour(adm, f"{sitio.pk}/excluir/").status_code == 302

    from dinotour.models import Envio, Versao

    assert [s.pk for s in sitios()] == [outro.pk]
    assert {m.sitio_id for m in midias()} == {outro.pk}
    assert [v.pk for v in Versao.objects.all()] == [versao_do_outro.pk]
    assert not Envio.objects.exists()
    assert arquivos_no_disco(midia) == {
        arquivo_de(midia, versao_do_outro),
        arquivo_de(midia, foto_do_outro),
    }
    assert Client().get(pagina_do_sitio(sitio)).status_code == 404


def test_excluir_um_video(adm, midia):
    """Várias mídias (design: excluir a mídia apaga as versões e o envio)."""
    sitio, video, _, foto = cenario(midia)
    versao_pronta(midia, video, "4k")
    com_envio_aberto(adm, video)

    assert no_dinotour(adm, f"midias/{video.pk}/excluir/").status_code == 302

    from dinotour.models import Envio

    assert [m.pk for m in midias()] == [foto.pk]
    assert not Envio.objects.exists()
    assert arquivos_no_disco(midia) == {arquivo_de(midia, foto)}
    assert itens_do_log()[-1][2] == f"mídia excluída: {video.titulo}"


def test_excluir_uma_foto(adm, midia):
    """Várias mídias (design: excluir a foto apaga o arquivo)."""
    sitio, _, versao, foto = cenario(midia)
    assert no_dinotour(adm, f"midias/{foto.pk}/excluir/").status_code == 302
    assert arquivos_no_disco(midia) == {arquivo_de(midia, versao)}


def test_excluir_uma_versao(adm, midia):
    """Versões menores (design: excluir a versão deixa o vídeo e as outras)."""
    sitio, video, versao, foto = cenario(midia)
    outra = versao_pronta(midia, video, "4k")

    assert no_dinotour(adm, f"versoes/{versao.pk}/excluir/").status_code == 302

    from dinotour.models import Versao

    assert [v.pk for v in Versao.objects.all()] == [outra.pk]
    assert midias().filter(pk=video.pk).exists()
    assert arquivos_no_disco(midia) == {
        arquivo_de(midia, outra),
        arquivo_de(midia, foto),
    }
    assert itens_do_log()[-1][2] == f"versão excluída: {video.titulo} (8K)"


def test_excluir_o_que_nao_existe(adm):
    """Sítios cadastráveis: endereço de coisa que não existe responde 404."""
    assert adm.get(PAINEL_DINOTOUR).status_code == 200
    for caminho in (
        "999999/excluir/",
        f"midias/{uuid.uuid4()}/excluir/",
        f"versoes/{uuid.uuid4()}/excluir/",
    ):
        assert no_dinotour(adm, caminho).status_code == 404, caminho


# Log.


def test_log_de_criar_editar_e_excluir(adm):
    """Sítios cadastráveis (design: log na seção `dinotour`, sem coordenadas)."""
    cadastrar(adm)
    sitio = sitios().get()
    nome = f"Sítio {sitio.nome}"
    ((acao, item, _, onde),) = itens_do_log()
    assert (acao, item, onde) == ("criou", nome, "dinotour")

    editar(adm, sitio, descricao="Texto secreto novo")
    acao, item, detalhe, onde = itens_do_log(1)[0]
    assert (acao, item, onde) == ("alterou", nome, "dinotour")
    assert "descri" in detalhe and "secreto" not in detalhe and "nome" not in detalhe

    editar(adm, sitio, descricao="Texto secreto novo", ocultar_coordenadas="on")
    assert "ocultar coordenadas: sim" in itens_do_log()[-1][2]
    editar(
        adm,
        sitio,
        descricao="Texto secreto novo",
        ocultar_coordenadas="on",
        coordenadas="-6.759199, -38.231499",
    )
    assert itens_do_log()[-1][2]

    assert no_dinotour(adm, f"{sitio.pk}/excluir/").status_code == 302
    assert itens_do_log()[-1][:2] == ("excluiu", nome)
    assert len(itens_do_log()) == 5
    assert not VAZAMENTO.search(str(itens_do_log()))


def test_sem_log_nada_muda(midia):
    """Sítios cadastráveis: a ação e o registro são gravados juntos."""
    sitio, video, versao, _ = cenario(midia)
    client = Client(raise_request_exception=False)
    client.force_login(personagem("adm_dinotour"))
    antes = retrato(midia)
    quebrar_o_log()
    assert cadastrar(client).status_code == 500
    for caminho in (
        f"{sitio.pk}/excluir/",
        f"midias/{video.pk}/excluir/",
        f"versoes/{versao.pk}/excluir/",
    ):
        assert no_dinotour(client, caminho).status_code == 500, caminho
    linhas, arquivos, _ = retrato(midia)
    assert (linhas, arquivos) == antes[:2]


# Consultas e escape no painel.


def test_consultas_do_painel_nao_crescem(adm, midia):
    """Sítios cadastráveis: consultas não dependem da quantidade."""
    sitio = cenario(midia)[0]

    def contar(endereco):
        with CaptureQueriesContext(connection) as capturadas:
            assert adm.get(endereco).status_code == 200
        return len(capturadas)

    enderecos = [PAINEL_DINOTOUR, f"{PAINEL_DINOTOUR}{sitio.pk}/"]
    antes = [contar(e) for e in enderecos]
    for n in range(5):
        cenario(midia)
        video = criar_video(sitio, f"Outro {n}")
        versao_pronta(midia, video, "4k")
        foto_do_sitio(midia, sitio)
    assert [contar(e) for e in enderecos] == antes


def test_titulo_nao_vira_html_no_painel(adm, midia):
    """Sítios cadastráveis: nada do que foi digitado é interpretado como HTML."""
    mau = "<script>alert(1)</script>"
    sitio = criar_sitio(f"Sítio {mau}", descricao=mau)
    video = criar_video(sitio, mau)
    foto_do_sitio(midia, sitio, titulo=mau)
    for endereco in (
        PAINEL_DINOTOUR,
        f"{PAINEL_DINOTOUR}{sitio.pk}/",
        f"{PAINEL_DINOTOUR}midias/{video.pk}/",
    ):
        assert "<script>alert" not in adm.get(endereco).text, endereco


def test_foto_nao_entra_em_sitio_que_nao_existe(adm, midia):
    """Várias mídias: sítio inexistente responde 404 e nada é gravado."""
    from types import SimpleNamespace

    assert adm.get(PAINEL_DINOTOUR).status_code == 200
    assert enviar_foto_360(adm, SimpleNamespace(pk=999999)).status_code == 404
    assert arquivos_no_disco(midia) == set()
