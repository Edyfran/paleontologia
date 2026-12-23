"""Mudança add-acoes, issue #8: ações no painel, permissões e log.

Requisitos "Ações separadas por área" e "Conteúdo da ação", e as regras do
design sobre os endereços do painel, publicar, retirar, excluir e o log.
"""

import re
from datetime import timedelta

import pytest
from conftest import (
    NOVA_ACAO,
    PAINEL_ACOES,
    RAIZ,
    VARIAS_CONEXOES,
    arquivos_no_disco,
    consertar_o_log,
    criar_acao,
    efetivando,
    foto_no_banco,
    itens_do_log,
    no_painel_das_acoes,
    pede_login,
    personagem,
    quebrar_o_log,
    retrato_das_acoes,
    secao_da_acao,
    tela_de_borrar,
    tem_erro,
    texto_visivel,
)
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

# Não publicam em educação.
DE_FORA = (
    "adm_reflorestamento",
    "adm_artesaos",
    "com_infografico",
    "com_modelos_3d",
    "artesao",
    "guia",
    "sem_papel",
)


def entrar(quem, **opcoes):
    client = Client(**opcoes)
    usuario = personagem(quem)
    client.force_login(usuario)
    return client


def dados(**campos):
    return {
        "secao": "educacao",
        "titulo": "Oficina de fósseis",
        "data": "2026-03-10",
        "local": "Escola da Várzea",
        "relato": "Os alunos fizeram réplicas.",
    } | campos


def acoes():
    from acoes.models import Acao

    return Acao.objects.order_by("pk")


def editar(client, acao, **campos):
    with efetivando():
        return client.post(f"{PAINEL_ACOES}{acao.pk}/", dados(**campos))


def test_areas_em_uma_lista_so():
    """Ações separadas por área (design: `acoes.areas.AREAS`)."""
    from acoes.areas import AREAS

    assert AREAS == ("reflorestamento", "educacao")


@pytest.mark.parametrize("quem", ["adm_educacao", "portal"])
def test_criar_grava_fora_do_site_e_no_log(quem):
    """Conteúdo da ação, "Ação publicada" (design: nasce fora do site)."""
    client = entrar(quem)
    assert client.get(NOVA_ACAO).status_code == 200

    resposta = client.post(NOVA_ACAO, dados())

    assert resposta.status_code == 302
    (acao,) = acoes()
    assert secao_da_acao(acao) == "educacao"
    assert (acao.titulo, acao.local, acao.relato, str(acao.data)) == (
        "Oficina de fósseis",
        "Escola da Várzea",
        "Os alunos fizeram réplicas.",
        "2026-03-10",
    )
    assert acao.publicada is False and acao.slug
    assert itens_do_log() == [("criou", "Ação Oficina de fósseis", "", "educacao")]


def test_slug_unico_e_fixo():
    """Conteúdo da ação (design: slug gerado na criação, único, não muda)."""
    client = entrar("adm_educacao")
    client.post(NOVA_ACAO, dados())
    client.post(NOVA_ACAO, dados())
    primeira, segunda = acoes()
    assert primeira.slug != segunda.slug

    assert editar(client, primeira, titulo="Outro nome").status_code == 302

    antes = primeira.slug
    primeira.refresh_from_db()
    assert (primeira.titulo, primeira.slug) == ("Outro nome", antes)


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("titulo", ""),
        ("titulo", "t" * 151),
        ("local", ""),
        ("local", "l" * 201),
        ("relato", ""),
        ("relato", "r" * 10_001),
        ("data", ""),
        ("data", "amanhã"),
    ],
    ids=lambda v: str(v)[:12],
)
def test_campo_errado_nao_cria(campo, valor):
    """Conteúdo da ação (design: textos obrigatórios e limites)."""
    resposta = entrar("adm_educacao").post(NOVA_ACAO, dados(**{campo: valor}))

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not acoes().exists()


def test_data_de_hoje_vale_e_futura_nao():
    """Conteúdo da ação (design: a data não pode ser futura)."""
    client = entrar("adm_educacao")
    hoje = timezone.localdate()

    futura = client.post(NOVA_ACAO, dados(data=str(hoje + timedelta(days=1))))
    assert futura.status_code == 200 and tem_erro(futura)
    assert not acoes().exists()
    assert client.post(NOVA_ACAO, dados(data=str(hoje))).status_code == 302


def test_textos_no_limite():
    """Conteúdo da ação (design: 150, 200 e 10.000 caracteres)."""
    client = entrar("adm_educacao")
    valores = {"titulo": "t" * 150, "local": "l" * 200, "relato": "r" * 10_000}

    assert client.post(NOVA_ACAO, dados(**valores)).status_code == 302


@pytest.mark.parametrize(
    "quem, secao",
    [
        ("adm_reflorestamento", "educacao"),
        ("portal", "artesaos"),
        ("portal", "nenhuma"),
        ("adm_artesaos", "artesaos"),
    ],
)
def test_nao_cria_fora_da_propria_area(quem, secao):
    """Ações separadas por área (design: `pode_publicar` na seção escolhida)."""
    resposta = entrar(quem).post(NOVA_ACAO, dados(secao=secao))

    assert resposta.status_code in (200, 403)
    assert not acoes().exists()
    assert itens_do_log() == []


def test_editar_registra_os_campos_so_se_mudou():
    """Conteúdo da ação (design: log da edição)."""
    client = entrar("adm_educacao")
    client.post(NOVA_ACAO, dados())
    (acao,) = acoes()

    assert editar(client, acao).status_code == 302
    assert len(itens_do_log()) == 1
    assert editar(client, acao, local="Praça").status_code == 302

    ((qual, item, detalhe, secao),) = itens_do_log(antes=1)
    assert (qual, item, secao) == ("alterou", "Ação Oficina de fósseis", "educacao")
    assert "local" in detalhe.lower() and "relato" not in detalhe.lower()


def test_editar_nao_muda_a_secao():
    """Ações separadas por área (design: a seção não muda depois de criada)."""
    acao = criar_acao("reflorestamento")

    editar(entrar("portal"), acao, secao="educacao")

    acao.refresh_from_db()
    assert secao_da_acao(acao) == "reflorestamento"


def test_trocar_a_secao_no_envio_nao_da_acesso():
    """Ações separadas por área: a permissão é a da seção da ação gravada."""
    acao = criar_acao("educacao")

    resposta = editar(entrar("adm_reflorestamento"), acao, secao="reflorestamento")

    assert resposta.status_code == 403
    acao.refresh_from_db()
    assert (acao.titulo, secao_da_acao(acao)) == ("Plantio de mudas", "educacao")


def enderecos(acao, foto):
    """(método, endereço) de tudo o que o painel faz com uma ação."""
    da_acao = f"{PAINEL_ACOES}{acao.pk}/"
    da_foto = tela_de_borrar(foto)
    gets = [da_acao, da_foto, da_foto + "imagem.jpg"]
    posts = [da_acao, da_foto, da_foto + "excluir/"]
    posts += [f"{da_acao}{n}/" for n in ("fotos", "publicar", "retirar", "excluir")]
    return [("get", e) for e in gets] + [("post", e) for e in posts]


@pytest.mark.parametrize("quem", [*DE_FORA, None])
def test_quem_nao_publica_na_area_nao_chega(midia, quem):
    """Ações separadas por área: administrador de outra área não mexe nesta."""
    acao = criar_acao("educacao", publicada=True)
    foto = foto_no_banco(midia, acao)
    client = entrar(quem) if quem else Client()
    antes = retrato_das_acoes(midia)
    corpo = dados(descricao="x", sem_crianca="on", tracos="[]")

    for metodo, endereco in enderecos(acao, foto):
        with efetivando():
            resposta = getattr(client, metodo)(
                endereco, corpo if metodo == "post" else {}
            )
        if quem:
            assert resposta.status_code == 403, (metodo, endereco)
        else:
            pede_login(resposta, endereco)

    assert retrato_das_acoes(midia) == antes


@pytest.mark.parametrize("quem", ["adm_educacao", "portal"])
def test_quem_publica_na_area_abre_as_telas(midia, quem):
    """Conteúdo da ação (design: telas do painel)."""
    acao = criar_acao("educacao")
    foto = foto_no_banco(midia, acao)
    client = entrar(quem)

    for metodo, endereco in enderecos(acao, foto):
        if metodo == "get":
            assert client.get(endereco).status_code == 200, endereco


@pytest.mark.parametrize(
    "caminho",
    [
        "{acao}/fotos/",
        "{acao}/publicar/",
        "{acao}/retirar/",
        "{acao}/excluir/",
        "fotos/{foto}/excluir/",
    ],
)
def test_so_por_post(midia, caminho):
    """Segurança (design: enviar, publicar, retirar e excluir só por POST)."""
    acao = criar_acao("educacao")
    foto = foto_no_banco(midia, acao, pronta=True)
    client = entrar("adm_educacao")
    antes = retrato_das_acoes(midia)

    endereco = PAINEL_ACOES + caminho.format(acao=acao.pk, foto=foto.pk)
    with efetivando():
        assert client.get(endereco).status_code == 405

    assert retrato_das_acoes(midia) == antes


def test_acao_e_foto_que_nao_existem():
    """Segurança (design: endereço sem dono responde 404)."""
    client = entrar("portal")
    nenhuma = "00000000-0000-4000-8000-000000000000"

    for endereco in ("999999/", f"fotos/{nenhuma}/", f"fotos/{nenhuma}/imagem.jpg"):
        assert client.get(PAINEL_ACOES + endereco).status_code == 404, endereco


@pytest.mark.parametrize(
    "quem, ve",
    [
        ("adm_educacao", {"educacao"}),
        ("adm_reflorestamento", {"reflorestamento"}),
        ("portal", {"educacao", "reflorestamento"}),
    ],
)
def test_lista_do_painel_so_com_as_proprias_areas(quem, ve):
    """Ações separadas por área (design: `/painel/acoes/`)."""
    criar_acao("educacao", "Oficina de fósseis")
    criar_acao("reflorestamento", "Plantio no rio")

    resposta = entrar(quem).get(PAINEL_ACOES)

    assert resposta.status_code == 200
    visivel = texto_visivel(resposta)
    assert ("Oficina de fósseis" in visivel) == ("educacao" in ve)
    assert ("Plantio no rio" in visivel) == ("reflorestamento" in ve)


@pytest.mark.parametrize(
    "quem", ["adm_artesaos", "com_infografico", "artesao", "sem_papel", None]
)
@pytest.mark.parametrize("endereco", [PAINEL_ACOES, NOVA_ACAO])
def test_lista_e_cadastro_so_para_quem_publica(quem, endereco):
    """Ações separadas por área (design: `pode_publicar` em alguma área)."""
    client = entrar(quem) if quem else Client()

    resposta = client.get(endereco)

    if quem:
        assert resposta.status_code == 403
    else:
        pede_login(resposta, endereco)


@pytest.mark.parametrize(
    "quem, ve",
    [("adm_educacao", True), ("portal", True), ("adm_artesaos", False)],
)
def test_menu_do_painel(quem, ve):
    """Ações (design: "Ações" no menu do painel para quem pode)."""
    pagina = entrar(quem).get("/painel/").content.decode()

    assert (f'href="{PAINEL_ACOES}"' in pagina) == ve


# Publicar, retirar e excluir.


def test_publicar_e_retirar(midia):
    """Conteúdo da ação (design: direto, e retirar não apaga)."""
    acao = criar_acao("educacao", "Oficina")
    foto = foto_no_banco(midia, acao, pronta=True)
    client = entrar("adm_educacao")
    publica = f"/acoes/educacao/{acao.slug}/"
    assert Client().get(publica).status_code == 404

    for _ in range(2):
        resposta = no_painel_das_acoes(client, f"{acao.pk}/publicar/")
        assert resposta.status_code == 302
    assert Client().get(publica).status_code == 200
    ((qual, item, _, secao),) = itens_do_log()
    assert (qual, item, secao) == ("publicou", "Ação Oficina", "educacao")

    for _ in range(2):
        assert no_painel_das_acoes(client, f"{acao.pk}/retirar/").status_code == 302
    assert Client().get(publica).status_code == 404
    assert itens_do_log(antes=1) == [
        ("alterou", "Ação Oficina", "retirada do site", "educacao")
    ]
    acao.refresh_from_db()
    assert acao.publicada is False
    assert arquivos_no_disco(midia) == {midia / foto.arquivo.name}


def test_publicar_com_foto_por_conferir(midia):
    """Confirmação em cada foto (design: volta com o aviso e não publica)."""
    acao = criar_acao("educacao")
    foto_no_banco(midia, acao, pronta=True)
    foto_no_banco(midia, acao)
    client = entrar("adm_educacao")

    with efetivando():
        resposta = client.post(f"{PAINEL_ACOES}{acao.pk}/publicar/", follow=True)

    assert resposta.status_code == 200
    assert "alert-" in resposta.content.decode(), "falta o aviso"
    acao.refresh_from_db()
    assert acao.publicada is False
    assert itens_do_log() == []


def test_publicar_sem_foto():
    """Conteúdo da ação (design: fotos são opcionais)."""
    acao = criar_acao("educacao")

    no_painel_das_acoes(entrar("adm_educacao"), f"{acao.pk}/publicar/")

    acao.refresh_from_db()
    assert acao.publicada is True


def test_excluir_apaga_linhas_e_arquivos(midia):
    """Conteúdo da ação (design: excluir apaga a ação, as fotos e os arquivos)."""
    acao, outra = criar_acao("educacao", "Oficina"), criar_acao("educacao")
    foto_no_banco(midia, acao, pronta=True)
    foto_no_banco(midia, acao)
    fica = foto_no_banco(midia, outra, pronta=True)

    resposta = no_painel_das_acoes(entrar("adm_educacao"), f"{acao.pk}/excluir/")

    assert resposta.status_code == 302
    assert [a.pk for a in acoes()] == [outra.pk]
    assert arquivos_no_disco(midia) == {midia / fica.arquivo.name}
    assert itens_do_log() == [("excluiu", "Ação Oficina", "", "educacao")]


@pytest.mark.parametrize("pronta", [True, False])
def test_excluir_foto(midia, pronta):
    """Original apagada (design: excluir a foto apaga o arquivo e registra)."""
    acao = criar_acao("educacao", "Oficina", publicada=True)
    foto = foto_no_banco(midia, acao, pronta=pronta)
    fica = foto_no_banco(midia, acao, pronta=True)

    resposta = no_painel_das_acoes(entrar("adm_educacao"), f"fotos/{foto.pk}/excluir/")

    assert resposta.status_code == 302
    assert arquivos_no_disco(midia) == {midia / fica.arquivo.name}
    assert not type(foto).objects.filter(pk=foto.pk).exists()
    assert Client().get(f"/acoes/fotos/{foto.pk}.jpg").status_code == 404
    assert itens_do_log() == [("alterou", "Ação Oficina", "foto excluída", "educacao")]


@VARIAS_CONEXOES
@pytest.mark.parametrize("no_commit", [False, True], ids=["gravacao", "commit"])
def test_exclusao_desfeita_nao_apaga_arquivos(midia, no_commit):
    """Segurança: sem o log gravado, nada é excluído nem sai do disco."""
    acao = criar_acao("educacao")
    foto_no_banco(midia, acao, pronta=True)
    foto_no_banco(midia, acao)
    client = entrar("adm_educacao", raise_request_exception=False)
    antes = retrato_das_acoes(midia)
    quebrar_o_log(no_commit)
    try:
        resposta = no_painel_das_acoes(client, f"{acao.pk}/excluir/")
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert retrato_das_acoes(midia) == antes


def test_consultas_do_painel_nao_crescem(midia):
    """Conteúdo da ação: a lista e a ação no painel não consultam por item."""
    acao = criar_acao("educacao")
    foto_no_banco(midia, acao, pronta=True)
    client = entrar("adm_educacao")

    def consultas(endereco):
        with CaptureQueriesContext(connection) as capturadas:
            assert client.get(endereco).status_code == 200
        return len(capturadas)

    telas = (PAINEL_ACOES, f"{PAINEL_ACOES}{acao.pk}/")
    antes = [consultas(e) for e in telas]
    for n in range(5):
        criar_acao("educacao", f"Outra {n}")
        foto_no_banco(midia, acao, pronta=True)

    assert [consultas(e) for e in telas] == antes


# Implantação.


def ler(nome):
    return (RAIZ / nome).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "arquivo, linha",
    [("Dockerfile", "COPY acoes acoes"), (".dockerignore", "!acoes")],
)
def test_app_entra_na_imagem(arquivo, linha):
    """Ações separadas por área (design: app `acoes`)."""
    assert linha in ler(arquivo).splitlines()


def test_nginx_para_o_envio_e_a_entrega():
    """Detecção de rostos e Original apagada (design: Nginx)."""
    texto = re.sub(r"#.*", "", ler("docker/nginx.conf"))
    blocos = dict(re.findall(r"location\s+([^{]+?)\s*\{([^{}]*)\}", texto))

    envio, portfolio = blocos["/painel/acoes/"], blocos["/painel/portfolio/"]
    assert re.search(r"client_max_body_size\s+32[mM]\s*;", envio)
    assert "proxy_pass" in envio
    for regra in ("limit_req", "limit_req_status", "limit_conn", "limit_conn_status"):
        padrao = rf"\b{regra}\s+[^;]+;"
        assert re.findall(padrao, envio) == re.findall(padrao, portfolio), regra

    entrega = blocos["/_enviados/acoes/"]
    assert "internal;" in entrega
    assert "alias /vol/enviados/acoes/;" in entrega
    assert "nosniff" in entrega
    assert "acoes-rascunho" not in texto
