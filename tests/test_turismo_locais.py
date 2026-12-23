"""Mudança add-turismo, issue #7: cadastro de locais e coordenadas no painel.

Requisitos "Cadastro de locais", "Quem cadastra locais", "Coordenadas públicas
com rota" e "Opção de ocultar as coordenadas". As telas públicas e o que elas
não podem vazar estão em test_turismo_publico.py.
"""

import html
import re
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import (
    COORDENADAS,
    LATITUDE,
    LOCAIS,
    LONGITUDE,
    NOVO_LOCAL,
    RAIZ,
    VARIAS_CONEXOES,
    VAZAMENTO,
    com_a_linha_presa,
    criar_local,
    criar_pessoa,
    criar_roteiro,
    decidir,
    enviar_roteiro,
    formulario_com,
    itens_do_log,
    novo_guia,
    pede_login,
    personagem,
    pontos_de,
    quebrar_o_log,
    tem_erro,
    texto_visivel,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

PODEM = ("adm_turismo", "portal")
NAO_PODEM = ("guia", "artesao", "sem_papel", "adm_artesaos", "adm_dinotour")


def locais():
    from turismo.models import Local

    return Local.objects.order_by("pk")


@pytest.fixture
def adm(client):
    usuario = personagem("adm_turismo")
    client.force_login(usuario)
    return usuario


def dados(**campos):
    valores = {
        "nome": "Restaurante da Praça",
        "tipo": "restaurante",
        "descricao": "Comida regional.",
        "coordenadas": COORDENADAS,
    } | campos
    return {chave: valor for chave, valor in valores.items() if valor is not None}


def editar(client, local, **campos):
    return client.post(f"{LOCAIS}{local.pk}/", dados(**campos))


def excluir(client, local, **extra):
    return client.post(f"{LOCAIS}{local.pk}/excluir/", **extra)


# Cadastro.


def test_restaurante_aparece_entre_os_locais_publicos(client, adm):
    """Cadastro de locais, "Restaurante": cadastrado, aparece na lista pública."""
    assert client.post(NOVO_LOCAL, dados()).status_code == 302
    local = locais().get()
    assert (local.nome, local.tipo) == ("Restaurante da Praça", "restaurante")
    assert local.descricao == "Comida regional."
    assert (local.latitude, local.longitude) == (Decimal(LATITUDE), Decimal(LONGITUDE))
    assert local.slug
    for endereco in ("/turismo/", "/turismo/?tipo=restaurante"):
        pagina = Client().get(endereco)
        assert "Restaurante da Praça" in texto_visivel(pagina)
        assert f"/turismo/locais/{local.slug}/" in pagina.content.decode()


def test_cadastro_novo_nasce_com_as_coordenadas_a_mostra(client, adm):
    """Opção de ocultar, "Cadastro novo": desligada por padrão."""
    formulario = formulario_com(client.get(NOVO_LOCAL), "coordenadas")
    assert "ocultar_coordenadas" not in formulario["campos"], "veio marcada"
    assert client.post(NOVO_LOCAL, dados()).status_code == 302
    local = locais().get()
    assert local.ocultar_coordenadas is False
    pagina = Client().get(f"/turismo/locais/{local.slug}/")
    corpo = pagina.content.decode()
    assert VAZAMENTO.search(texto_visivel(pagina))
    assert "https://www.google.com/maps/dir/" in corpo


def test_slug_unico_e_nao_muda_ao_renomear(client, adm):
    """Cadastro de locais (design: slug único, gerado na criação)."""
    client.post(NOVO_LOCAL, dados())
    client.post(NOVO_LOCAL, dados())
    primeiro, segundo = locais()
    assert primeiro.slug != segundo.slug
    assert editar(client, primeiro, nome="Outro nome").status_code == 302
    antes = primeiro.slug
    primeiro.refresh_from_db()
    assert (primeiro.nome, primeiro.slug) == ("Outro nome", antes)


def test_edicao_abre_com_o_que_esta_gravado(client, adm):
    """Cadastro de locais: quem administra recebe o formulário preenchido."""
    local = criar_local(ocultar_coordenadas=True, descricao="Trilha curta.")
    campos = formulario_com(client.get(f"{LOCAIS}{local.pk}/"), "coordenadas")["campos"]
    assert campos["nome"] == local.nome
    assert campos["tipo"] == "sitio"
    assert campos["descricao"].strip() == "Trilha curta."
    assert LATITUDE in campos["coordenadas"] and LONGITUDE in campos["coordenadas"]
    assert "ocultar_coordenadas" in campos


@pytest.mark.parametrize(
    "texto, latitude, longitude",
    [
        (COORDENADAS, LATITUDE, LONGITUDE),
        ("-6.7591234567, -38.231456789", "-6.759123", "-38.231457"),
        ("90, 180", "90", "180"),
        ("-90, -180", "-90", "-180"),
        ("0.0, 0.0", "0", "0"),
    ],
)
def test_coordenadas_aceitas(client, adm, texto, latitude, longitude):
    """Coordenadas públicas (design: formato do Maps, limites e 6 casas)."""
    assert client.post(NOVO_LOCAL, dados(coordenadas=texto)).status_code == 302
    local = locais().get()
    assert (local.latitude, local.longitude) == (Decimal(latitude), Decimal(longitude))


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "-6.759123",
        "-6,759123, -38,231456",
        "-6.759123; -38.231456",
        "1.0, 2.0, 3.0",
        "norte, leste",
        "nan, 0",
        "0, NaN",
        "inf, 0",
        "0, -Infinity",
        "90.000001, 0",
        "-90.1, 0",
        "0, 180.000001",
        "0, -181",
        "6°45'32.8\"S 38°13'53.2\"W",
        "https://www.google.com/maps/@-6.759123,-38.231456,15z",
    ],
)
def test_coordenadas_recusadas(client, adm, texto):
    """Coordenadas públicas (design: outro formato volta com erro e exemplo)."""
    resposta = client.post(NOVO_LOCAL, dados(coordenadas=texto))
    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not locais().exists()


def test_erro_das_coordenadas_mostra_um_exemplo(client, adm):
    """Coordenadas públicas (design: o erro mostra um exemplo do formato)."""
    resposta = client.post(NOVO_LOCAL, dados(coordenadas="aqui perto"))
    exemplo = r"-?\d+\.\d+,\s*-?\d+\.\d+"
    assert re.search(exemplo, html.unescape(resposta.content.decode()))


@pytest.mark.parametrize(
    "campos",
    [
        {"nome": ""},
        {"nome": "a" * 121},
        {"tipo": ""},
        {"tipo": "museu"},
        {"descricao": "a" * 3001},
    ],
)
def test_campos_recusados(client, adm, campos):
    """Cadastro de locais (design: limites dos campos e os três tipos)."""
    resposta = client.post(NOVO_LOCAL, dados(**campos))
    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not locais().exists()


@pytest.mark.parametrize("tipo", ["ponto", "restaurante", "sitio"])
def test_limites_aceitos(client, adm, tipo):
    """Cadastro de locais (design: três tipos, limites e descrição opcional)."""
    nome = "a" * 120
    descricao = "" if tipo == "ponto" else "b" * 3000
    enviados = dados(nome=nome, tipo=tipo, descricao=descricao)
    assert client.post(NOVO_LOCAL, enviados).status_code == 302
    local = locais().get()
    assert (local.nome, local.tipo, local.descricao) == (nome, tipo, descricao)


# Quem cadastra.


def telas(local):
    return [
        ("get", LOCAIS),
        ("get", NOVO_LOCAL),
        ("post", NOVO_LOCAL),
        ("get", f"{LOCAIS}{local.pk}/"),
        ("post", f"{LOCAIS}{local.pk}/"),
        ("post", f"{LOCAIS}{local.pk}/excluir/"),
    ]


def retrato_dos_locais():
    return list(locais().values())


@pytest.mark.parametrize("quem", NAO_PODEM)
def test_quem_nao_cadastra_local(client, quem):
    """Quem cadastra locais, "Guia tenta cadastrar": recusado e nada gravado."""
    local = criar_local()
    antes = retrato_dos_locais()
    client.force_login(personagem(quem))
    for metodo, endereco in telas(local):
        envio = dados(nome="Invadido") if metodo == "post" else {}
        resposta = getattr(client, metodo)(endereco, envio)
        assert resposta.status_code == 403, (metodo, endereco)
    assert retrato_dos_locais() == antes
    assert not itens_do_log()


def test_visitante_nao_cadastra_local(client):
    """Quem cadastra locais: sem login, vai para a entrada e nada é gravado."""
    local = criar_local()
    antes = retrato_dos_locais()
    for metodo, endereco in telas(local):
        envio = dados(nome="Invadido") if metodo == "post" else {}
        pede_login(getattr(client, metodo)(endereco, envio), endereco)
    assert retrato_dos_locais() == antes


@pytest.mark.parametrize("quem", PODEM)
def test_quem_cadastra_edita_e_exclui(client, quem):
    """Quem cadastra locais: administrador de turismo e do portal podem tudo."""
    client.force_login(personagem(quem))
    assert client.post(NOVO_LOCAL, dados()).status_code == 302
    local = locais().get()
    pagina = client.get(LOCAIS).content.decode()
    assert f"{LOCAIS}{local.pk}/" in pagina
    assert f"{LOCAIS}{local.pk}/excluir/" in pagina
    assert editar(client, local, nome="Renomeado").status_code == 302
    assert excluir(client, local).status_code == 302
    assert not locais().exists()


def test_funcao_que_decide_quem_cadastra_local():
    """Quem cadastra locais (design: `pode_cadastrar_local`)."""
    from django.contrib.auth.models import AnonymousUser

    from contas.permissoes import pode_cadastrar_local

    for quem in PODEM:
        assert pode_cadastrar_local(personagem(quem)) is True, quem
    for quem in NAO_PODEM:
        assert pode_cadastrar_local(personagem(quem)) is False, quem
    assert pode_cadastrar_local(AnonymousUser()) is False
    inativo = criar_pessoa("inativo", ("administrador", "turismo"), is_active=False)
    assert pode_cadastrar_local(inativo) is False


@pytest.mark.parametrize(
    "quem, ve_locais, ve_roteiros",
    [
        ("portal", True, True),
        ("adm_turismo", True, True),
        ("guia", False, True),
        ("artesao", False, False),
        ("adm_artesaos", False, False),
    ],
)
def test_menu_do_painel(client, quem, ve_locais, ve_roteiros):
    """Quem cadastra locais (design: "Locais" e "Roteiros" no menu de quem pode)."""
    client.force_login(personagem(quem))
    pagina = client.get("/painel/").content.decode()
    assert (f'href="{LOCAIS}"' in pagina) is ve_locais
    assert ('href="/painel/roteiros/"' in pagina) is ve_roteiros


def test_exclusao_so_por_post(client, adm):
    """Quem cadastra locais (design: excluir só por POST)."""
    local = criar_local()
    assert client.get(f"{LOCAIS}{local.pk}/excluir/").status_code == 405
    assert locais().filter(pk=local.pk).exists()


def test_exclusao_sem_csrf():
    """Quem cadastra locais: POST sem o código do formulário é recusado."""
    local = criar_local()
    client = Client(enforce_csrf_checks=True)
    client.force_login(personagem("adm_turismo"))
    assert excluir(client, local).status_code == 403
    assert locais().filter(pk=local.pk).exists()


# Excluir local em uso.


def test_local_em_roteiro_publicado_nao_e_excluido(client, adm):
    """Quem cadastra locais, "Local em uso": recusa e diz em quais roteiros."""
    local, outro = criar_local(), criar_local("Mirante")
    criar_roteiro(novo_guia()[1], [outro, local], nome="Volta dos dinossauros")
    resposta = excluir(client, local, follow=True)
    assert resposta.status_code == 200
    assert "Volta dos dinossauros" in texto_visivel(resposta)
    assert locais().filter(pk=local.pk).exists()
    assert not [i for i in itens_do_log() if i[0] == "excluiu"]


def test_local_em_envio_pendente_nao_e_excluido(client, adm):
    """Quem cadastra locais, "Local em uso": o pendente também usa o local."""
    local, outro = criar_local(), criar_local("Mirante")
    guia = Client()
    guia.force_login(novo_guia()[0])
    linhas = [(local, "", "Ver"), (outro, "2", "Andar")]
    assert enviar_roteiro(guia, linhas).status_code == 302
    resposta = excluir(client, local, follow=True)
    assert resposta.status_code == 200
    assert locais().filter(pk=local.pk).exists()


def test_local_que_saiu_de_uso_pode_ser_excluido(client, adm):
    """Quem cadastra locais: envio recusado e local tirado não prendem o local."""

    local, a, b = criar_local(), criar_local("A"), criar_local("B")
    usuario, vinculo = novo_guia()
    guia = Client()
    guia.force_login(usuario)
    roteiro = criar_roteiro(vinculo, [a, b])
    linhas = [(local, "", "Ver"), (a, "2", "Andar")]
    assert enviar_roteiro(guia, linhas, roteiro).status_code == 302
    decidir(roteiro, "recusar")
    assert excluir(client, local).status_code == 302
    assert not locais().filter(pk=local.pk).exists()


# Log.


def test_log_de_criar_editar_e_excluir(client, adm):
    """Cadastro de locais (design: log de criar, editar e excluir)."""
    client.post(NOVO_LOCAL, dados())
    local = locais().get()
    ((acao, item, _, onde),) = itens_do_log()
    assert (acao, item, onde) == ("criou", "Local Restaurante da Praça", "turismo")

    editar(client, local, descricao="Texto secreto novo")
    acao, item, detalhe, onde = itens_do_log(1)[0]
    assert (acao, item, onde) == ("alterou", "Local Restaurante da Praça", "turismo")
    assert "descri" in detalhe and "secreto" not in detalhe
    assert "nome" not in detalhe

    assert excluir(client, local).status_code == 302
    acao, item, _, onde = itens_do_log(2)[0]
    assert (acao, item, onde) == ("excluiu", "Local Restaurante da Praça", "turismo")
    assert len(itens_do_log()) == 3


def test_edicao_sem_mudanca_nao_vai_para_o_log(client, adm):
    """Cadastro de locais (design: editar só registra se mudou)."""
    client.post(NOVO_LOCAL, dados())
    assert editar(client, locais().get()).status_code == 302
    assert len(itens_do_log()) == 1


def test_log_da_opcao_de_ocultar_e_das_coordenadas(client, adm):
    """Opção de ocultar (design: o log diz sim ou não, nunca as coordenadas)."""
    local = criar_local("Restaurante da Praça", "restaurante", descricao="")
    editar(client, local, descricao="", ocultar_coordenadas="on")
    assert "ocultar coordenadas: sim" in itens_do_log()[-1][2]
    editar(client, local, descricao="")
    assert "ocultar coordenadas: não" in itens_do_log()[-1][2]
    editar(client, local, descricao="", coordenadas="-6.759199, -38.231499")
    assert itens_do_log()[-1][2]
    assert len(itens_do_log()) == 3
    client.post(NOVO_LOCAL, dados(ocultar_coordenadas="on"))
    assert not VAZAMENTO.search(str(itens_do_log()))


def test_sem_log_nao_ha_cadastro():
    """Cadastro de locais: a ação e o registro são gravados juntos."""
    client = Client(raise_request_exception=False)
    client.force_login(personagem("adm_turismo"))
    local = criar_local()
    quebrar_o_log()
    assert client.post(NOVO_LOCAL, dados()).status_code == 500
    assert excluir(client, local).status_code == 500
    assert list(locais()) == [local]


def test_rota_aponta_para_as_coordenadas_gravadas(client, adm):
    """Coordenadas com rota, "Abrir rota": destino nas coordenadas do sítio."""
    client.post(NOVO_LOCAL, dados(tipo="sitio"))
    pagina = Client().get(f"/turismo/locais/{locais().get().slug}/")
    ligacoes = re.findall(r"<a\b[^>]*>", pagina.content.decode())
    (rota,) = [a for a in ligacoes if "google.com/maps" in a]
    endereco = urlsplit(html.unescape(re.search(r'href="([^"]*)"', rota)[1]))
    assert (endereco.scheme, endereco.netloc) == ("https", "www.google.com")
    assert endereco.path == "/maps/dir/"
    assert parse_qs(endereco.query) == {
        "api": ["1"],
        "destination": [f"{LATITUDE},{LONGITUDE}"],
    }
    assert 'target="_blank"' in rota
    assert re.search(r'rel="[^"]*noopener[^"]*"', rota)
    assert re.search(r'rel="[^"]*noreferrer[^"]*"', rota)


# Várias conexões: a exclusão trava o local antes de conferir o uso.


@VARIAS_CONEXOES
def test_local_que_entra_num_roteiro_durante_a_exclusao():
    """Quem cadastra locais, "Local em uso": a exclusão espera a trava."""
    import json

    from turismo.models import Local, Roteiro

    local, a, b = criar_local(), criar_local("A"), criar_local("B")
    roteiro = criar_roteiro(novo_guia()[1], [a, b])
    client = Client()
    client.force_login(personagem("adm_turismo"))

    def usar_o_local(cursor):
        cursor.execute(
            f"SELECT 1 FROM {Local._meta.db_table} WHERE id = %s FOR UPDATE",
            [local.pk],
        )
        cursor.execute(
            f"UPDATE {Roteiro._meta.db_table} SET pontos = %s::jsonb WHERE id = %s",
            [json.dumps(pontos_de(a, local)), roteiro.pk],
        )

    assert com_a_linha_presa(usar_o_local, lambda: excluir(client, local)) is None
    assert locais().filter(pk=local.pk).exists()


# Achados da revisão de segurança.


def test_aba_antiga_nao_mostra_de_novo_as_coordenadas(client, adm):
    """Opção de ocultar as coordenadas (design: a versão lida no formulário)."""
    local = criar_local()
    pagina = client.get(f"{LOCAIS}{local.pk}/").content.decode()
    versao = re.search(r'name="versao" value="(\d+)"', pagina)[1]
    outra = cliente_de("portal")
    assert (
        editar(outra, local, versao=versao, ocultar_coordenadas="on").status_code == 302
    )
    antes = len(itens_do_log())

    resposta = editar(client, local, versao=versao, descricao="Texto corrigido")

    assert resposta.status_code == 200 and "Texto corrigido" in resposta.text
    local.refresh_from_db()
    assert local.ocultar_coordenadas and local.descricao != "Texto corrigido"
    assert len(itens_do_log()) == antes
    pagina = client.get(f"{LOCAIS}{local.pk}/").content.decode()
    nova = re.search(r'name="versao" value="(\d+)"', pagina)[1]
    assert nova != versao
    resposta = editar(
        client, local, versao=nova, descricao="Texto certo", ocultar_coordenadas="on"
    )
    assert resposta.status_code == 302


def cliente_de(quem):
    client = Client()
    client.force_login(personagem(quem))
    return client


def test_todo_app_do_portal_entra_na_imagem():
    """Base: cada app instalado está no Dockerfile e no .dockerignore."""
    from django.conf import settings

    copiados = (RAIZ / "Dockerfile").read_text().splitlines()
    liberados = (RAIZ / ".dockerignore").read_text().splitlines()
    apps = [a for a in settings.INSTALLED_APPS if (RAIZ / a).is_dir()]
    assert "turismo" in apps
    for app in apps:
        assert f"COPY {app} {app}" in copiados, app
        assert f"!{app}" in liberados, app
