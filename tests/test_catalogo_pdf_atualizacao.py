"""Mudança add-catalogo-artesaos, issue #6: quando o PDF é refeito e o download.

Requisitos "PDF sempre em dia" e "PDF pronto para baixar". O processo em segundo
plano é sempre um dublê (`pedidos_de_pdf`, em conftest.py).
"""

import os
import threading
import time
import uuid

import pytest
from conftest import (
    VARIAS_CONEXOES,
    arquivo_enviado,
    arquivos_no_disco,
    artesao_no_site,
    atualizar_pdfs,
    bytes_de_imagem,
    categoria_com_cor,
    criar_portfolio,
    decidir,
    efetivando,
    enviar_portfolio,
    envio_pendente,
    novo_guia,
    pdfs_guardados,
    perfil_de,
    personagem,
    texto_visivel,
    vinculo_de,
)
from django.core.management import call_command
from django.db import transaction
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

COMPLETO = "/artesanato/catalogo.pdf"


def pdf_da(cat):
    return f"/artesanato/{cat.slug}/catalogo.pdf"


def baixar(endereco, metodo="get"):
    with efetivando():
        return getattr(Client(), metodo)(endereco)


def corpo(resposta):
    if resposta.streaming:
        return b"".join(resposta.streaming_content)
    return resposta.content


@pytest.fixture
def geracoes(monkeypatch):
    """Conta os PDFs montados. `antes` roda no começo de cada um."""
    import weasyprint

    original = weasyprint.HTML.render
    conta = {"total": 0, "antes": None}

    def render(self, *args, **kwargs):
        conta["total"] += 1
        if conta["antes"]:
            conta["antes"](conta["total"])
        return original(self, *args, **kwargs)

    monkeypatch.setattr(weasyprint.HTML, "render", render)
    return conta


def duas_categorias():
    croche, tecido = categoria_com_cor(), categoria_com_cor("Tecido", "azul")
    um = artesao_no_site(croche, nome="Ana de Exemplo")
    dois = artesao_no_site(tecido, nome="Bia de Exemplo")
    return croche, tecido, um, dois


def mudar(portfolio, descricao="Texto novo"):
    """Muda o que é público sem avisar o portal."""
    type(portfolio).objects.filter(pk=portfolio.pk).update(descricao=descricao)


# atualizar()


def test_so_o_que_mudou(geracoes):
    """PDF sempre em dia, "Só o que mudou"."""
    croche, tecido, um, _ = duas_categorias()
    atualizar_pdfs()
    antes = pdfs_guardados()
    assert set(antes) == {croche.pk, tecido.pk, None}
    geracoes["total"] = 0

    um.descricao = "Texto novo"
    um.save()
    atualizar_pdfs()

    depois = pdfs_guardados()
    assert geracoes["total"] == 2
    assert depois[tecido.pk] == antes[tecido.pk]
    for chave in (croche.pk, None):
        assert depois[chave][0] != antes[chave][0]
        assert depois[chave][1] != antes[chave][1]
        assert not antes[chave][1].exists(), "o arquivo antigo sai do disco"
        assert depois[chave][1].read_bytes().startswith(b"%PDF-")


def test_arquivo_guardado(midia):
    """PDF pronto para baixar (design: nome sorteado em `media/catalogo/`)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)

    atualizar_pdfs()

    for _, caminho in pdfs_guardados().values():
        assert caminho.parent == midia / "catalogo"
        assert caminho.suffix == ".pdf"
        assert cat.slug not in caminho.name
    assert arquivos_no_disco(midia) == {c for _, c in pdfs_guardados().values()}


def test_sem_mudanca_nao_refaz(geracoes):
    """PDF pronto para baixar, "Dois downloads seguidos": nada é refeito."""
    duas_categorias()
    atualizar_pdfs()
    antes = pdfs_guardados()
    geracoes["total"] = 0

    atualizar_pdfs()

    assert geracoes["total"] == 0
    assert pdfs_guardados() == antes


def test_apaga_o_pdf_de_quem_ficou_vazio():
    """PDF sempre em dia (design: apaga os que não têm mais ninguém)."""
    croche, tecido, _, dois = duas_categorias()
    atualizar_pdfs()
    antigo = pdfs_guardados()[tecido.pk][1]

    dois.delete()
    atualizar_pdfs()

    assert set(pdfs_guardados()) == {croche.pk, None}
    assert not antigo.exists()


def test_sem_ninguem_nao_sobra_pdf(midia):
    """PDF sempre em dia (design: sem artesão, nem o completo fica)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    atualizar_pdfs()

    portfolio.delete()
    atualizar_pdfs()

    assert pdfs_guardados() == {}
    assert arquivos_no_disco(midia) == set()


def test_versao_muda_a_impressao(monkeypatch):
    """PDF sempre em dia (design: a impressão leva a `VERSAO` do desenho)."""
    from catalogo import pdf

    duas_categorias()
    atualizar_pdfs()
    antes = pdfs_guardados()

    monkeypatch.setattr(pdf, "VERSAO", f"{pdf.VERSAO}-nova")
    assert baixar(COMPLETO).status_code == 503
    atualizar_pdfs()

    depois = pdfs_guardados()
    assert all(depois[k][0] != antes[k][0] for k in antes)


def test_confere_de_novo_ao_terminar(geracoes):
    """PDF sempre em dia (design: pega o que mudou no meio)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    geracoes["antes"] = lambda n: n == 1 and mudar(portfolio)

    atualizar_pdfs()

    geracoes["antes"] = None
    for endereco in (COMPLETO, pdf_da(cat)):
        assert baixar(endereco).status_code == 200, endereco


def test_falha_na_geracao_nao_apaga_o_que_ha(midia, geracoes):
    """PDF sempre em dia (design: o arquivo só é trocado quando o novo está pronto)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    atualizar_pdfs()
    antes = pdfs_guardados()
    mudar(portfolio)

    def falhar(_):
        raise RuntimeError("falha de teste")

    geracoes["antes"] = falhar
    try:
        atualizar_pdfs()
    except RuntimeError:
        pass

    assert pdfs_guardados() == antes
    assert arquivos_no_disco(midia) == {c for _, c in antes.values()}
    geracoes["antes"] = None
    atualizar_pdfs()
    assert all(pdfs_guardados()[k][0] != antes[k][0] for k in antes)


def test_falha_em_uma_categoria_nao_segura_as_outras(monkeypatch):
    """PDF sempre em dia (design: a falha de um PDF não impede os outros)."""
    from catalogo import montagem

    croche, tecido, _, _ = duas_categorias()
    original = montagem.pdf

    def montar(conteudo):
        if not conteudo["completo"] and conteudo["categorias"][0]["id"] == croche.pk:
            raise RuntimeError("falha de teste")
        return original(conteudo)

    monkeypatch.setattr(montagem, "pdf", montar)
    with pytest.raises(Exception):  # noqa: B017, PT011
        atualizar_pdfs()

    assert set(pdfs_guardados()) == {tecido.pk, None}
    assert baixar(pdf_da(tecido)).status_code == 200
    assert baixar(pdf_da(croche)).status_code == 503


@VARIAS_CONEXOES
def test_so_um_gera_por_vez(geracoes):
    """PDF sempre em dia (design: quem não consegue a trava sai sem erro)."""
    from catalogo import pdf

    artesao_no_site(categoria_com_cor())
    comecou, pode_seguir = threading.Event(), threading.Event()

    def segurar(n):
        if n == 1:
            comecou.set()
            pode_seguir.wait(10)

    geracoes["antes"] = segurar
    erros = []

    def primeiro():
        from django.db import connections

        try:
            pdf.atualizar()
        except Exception as erro:
            erros.append(erro)
        finally:
            connections.close_all()

    linha = threading.Thread(target=primeiro)
    linha.start()
    try:
        assert comecou.wait(10), "a geração não começou"
        inicio = time.monotonic()
        pdf.atualizar()
        assert time.monotonic() - inicio < 5, "o segundo ficou esperando"
        assert geracoes["total"] == 1
    finally:
        pode_seguir.set()
        linha.join(timeout=30)

    assert not erros and not linha.is_alive()
    assert len(pdfs_guardados()) == 2


def test_comando_gera_os_catalogos():
    """PDF pronto para baixar (design: `manage.py gerar_catalogos`)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)

    call_command("gerar_catalogos")

    assert set(pdfs_guardados()) == {cat.pk, None}


def test_comando_espera_antes_de_ler():
    """PDF sempre em dia, "Várias aprovações seguidas" (design: `--espera`)."""
    artesao_no_site(categoria_com_cor())
    inicio = time.monotonic()

    call_command("gerar_catalogos", "--espera", "1")

    assert time.monotonic() - inicio >= 1
    assert len(pdfs_guardados()) == 2


@VARIAS_CONEXOES
def test_varias_aprovacoes_seguidas(client, geracoes, pedidos_de_pdf):
    """PDF sempre em dia, "Várias aprovações seguidas": refeito uma vez só."""
    cat = categoria_com_cor()
    portfolios = []
    for nome in ("Ana", "Bia", "Cida"):
        usuario = personagem("artesao")
        client.force_login(usuario)
        vinculo = vinculo_de(usuario, "artesaos")
        perfil_de(vinculo, nome_publico=nome)
        portfolios.append(criar_portfolio(vinculo, cat))
        enviar_portfolio(client, portfolios[-1], "Peças")
    pedidos_de_pdf.clear()

    for portfolio in portfolios:
        decidir(portfolio)

    assert pedidos_de_pdf, "a aprovação pede a geração"
    assert geracoes["total"] == 0, "a geração não roda dentro do pedido"
    atualizar_pdfs()
    assert geracoes["total"] == 2, "um da categoria e um completo"


# O download.


@pytest.mark.parametrize(
    "qual, nome", [("completo", "catalogo-artesanato.pdf"), ("categoria", None)]
)
def test_download(qual, nome):
    """PDF pronto para baixar (design: tipo, nome do arquivo e `no-cache`)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    atualizar_pdfs()
    endereco = COMPLETO if qual == "completo" else pdf_da(cat)

    resposta = baixar(endereco)

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "application/pdf"
    assert (nome or f"catalogo-{cat.slug}.pdf") in resposta["Content-Disposition"]
    assert "no-cache" in resposta["Cache-Control"]
    assert corpo(resposta).startswith(b"%PDF-")
    assert baixar(endereco, "head").status_code == 200


def test_dois_downloads_seguidos(geracoes, pedidos_de_pdf):
    """PDF pronto para baixar, "Dois downloads seguidos": o mesmo arquivo."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    atualizar_pdfs()
    antes = pdfs_guardados()
    geracoes["total"] = 0
    pedidos_de_pdf.clear()

    primeiro, segundo = corpo(baixar(COMPLETO)), corpo(baixar(COMPLETO))

    assert primeiro == segundo == antes[None][1].read_bytes()
    assert geracoes["total"] == 0 and pdfs_guardados() == antes
    assert pedidos_de_pdf == []


def test_nginx_entrega_o_pdf(settings):
    """PDF pronto para baixar (design: `X-Accel-Redirect`)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)
    atualizar_pdfs()
    settings.NGINX_ENTREGA = True

    resposta = baixar(pdf_da(cat))

    nome = pdfs_guardados()[cat.pk][1].name
    assert resposta["X-Accel-Redirect"] == f"/_enviados/catalogo/{nome}"
    assert not resposta.streaming and resposta.content == b""
    assert f"catalogo-{cat.slug}.pdf" in resposta["Content-Disposition"]


@pytest.mark.parametrize("nginx", [False, True], ids=["django", "nginx"])
def test_dado_retirado(client, settings, pedidos_de_pdf, relogio, nginx):
    """PDF sempre em dia, "Dado retirado": avisa e não entrega o antigo."""
    usuario = personagem("artesao")
    cat = categoria_com_cor()
    artesao_no_site(
        cat, usuario=usuario, endereco="Rua de Exemplo, 10", publicar_endereco=True
    )
    atualizar_pdfs()
    client.force_login(usuario)
    vinculo = vinculo_de(usuario, "artesaos")
    dados = {
        "nome_publico": "Ana de Exemplo",
        "apresentacao": "",
        "endereco": "Rua de Exemplo, 10",
    }
    with efetivando():
        assert client.post(f"/painel/perfil/{vinculo.pk}/", dados).status_code == 302
    pedidos_de_pdf.clear()
    settings.NGINX_ENTREGA = nginx

    for endereco in (COMPLETO, pdf_da(cat)):
        resposta = baixar(endereco)
        assert resposta.status_code == 503, endereco
        assert resposta["Retry-After"] == "30"
        assert "X-Accel-Redirect" not in resposta
        assert not corpo(resposta).startswith(b"%PDF")
        assert "atualiz" in texto_visivel(resposta)
    assert len(pedidos_de_pdf) == 1, "no máximo um pedido por minuto"

    relogio(30)
    baixar(COMPLETO)
    assert len(pedidos_de_pdf) == 1
    relogio(31)
    baixar(COMPLETO)
    assert len(pedidos_de_pdf) == 2


def test_nunca_gerado_pede_a_geracao(pedidos_de_pdf, relogio, geracoes):
    """PDF sempre em dia (design: uma falha se conserta sozinha)."""
    cat = categoria_com_cor()
    artesao_no_site(cat)

    resposta = baixar(pdf_da(cat))

    assert resposta.status_code == 503
    assert resposta["Retry-After"] == "30"
    assert len(pedidos_de_pdf) == 1
    assert geracoes["total"] == 0, "o download não gera o PDF"


def test_categoria_que_esvaziou_nao_entrega_o_antigo():
    """PDF sempre em dia (design: sem ninguém, o PDF responde 404)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    atualizar_pdfs()

    mudar(portfolio, "")

    assert baixar(pdf_da(cat)).status_code == 404
    assert baixar(COMPLETO).status_code == 404


def test_limpeza_das_pastas_novas(midia):
    """PDF pronto para baixar (design: `apagar_arquivos_sobrando`)."""
    from catalogo.models import Credito

    artesao_no_site(categoria_com_cor())
    pasta = midia / "catalogo-creditos"
    pasta.mkdir(parents=True)
    em_uso = pasta / f"{uuid.uuid4().hex}.jpg"
    em_uso.write_bytes(bytes_de_imagem())
    Credito.objects.create(
        grupo="equipe", nome="Fica", ordem=1, imagem=f"catalogo-creditos/{em_uso.name}"
    )
    atualizar_pdfs()
    guardados = [c for _, c in pdfs_guardados().values()]
    velhos = [
        midia / "catalogo" / f"{uuid.uuid4().hex}.pdf",
        pasta / f"{uuid.uuid4().hex}.jpg",
    ]
    novo = midia / "catalogo" / f"{uuid.uuid4().hex}.pdf"
    for caminho in [*velhos, novo]:
        caminho.write_bytes(b"x")
    ontem = time.time() - 25 * 3600
    for caminho in [*velhos, em_uso, *guardados]:
        os.utime(caminho, (ontem, ontem))

    call_command("apagar_arquivos_sobrando")

    assert not any(c.exists() for c in velhos)
    assert all(c.exists() for c in [novo, em_uso, *guardados])


# pedir(): quando o portal pede a geração.


@VARIAS_CONEXOES
def test_pede_so_depois_da_transacao(pedidos_de_pdf):
    """PDF sempre em dia (design: depois do commit, uma vez por transação)."""
    cat = categoria_com_cor()
    portfolio = artesao_no_site(cat)
    atualizar_pdfs()
    pedidos_de_pdf.clear()

    with transaction.atomic():
        portfolio.descricao = "Texto novo"
        portfolio.save()
        perfil = perfil_de(portfolio.vinculo)
        perfil.nome_publico = "Outro nome"
        perfil.save()
        cat.cor = "verde"
        cat.save()
        assert pedidos_de_pdf == [], "antes do fim da transação, nada"

    assert len(pedidos_de_pdf) == 1
    # A transação seguinte pede de novo.
    portfolio.descricao = "Mais um texto"
    portfolio.save()
    assert len(pedidos_de_pdf) == 2


@VARIAS_CONEXOES
def test_transacao_desfeita_nao_pede(pedidos_de_pdf):
    """PDF sempre em dia (design: só depois que a transação termina)."""
    portfolio = artesao_no_site(categoria_com_cor())
    atualizar_pdfs()
    pedidos_de_pdf.clear()

    with pytest.raises(RuntimeError), transaction.atomic():
        portfolio.descricao = "Texto novo"
        portfolio.save()
        raise RuntimeError("desfaz")

    assert pedidos_de_pdf == []


def entrar_como(usuario):
    client = Client()
    client.force_login(usuario)
    return client


def adm():
    return entrar_como(personagem("portal"))


def aprovar_portfolio(portfolio):
    enviar_portfolio(
        entrar_como(portfolio.vinculo.usuario),
        portfolio,
        "Texto novo",
        nova_1=arquivo_enviado(),
    )
    envio = envio_pendente(portfolio)
    return lambda: adm().post(f"/painel/aprovacoes/{envio.pk}/aprovar/")


def trocar_a_cor(portfolio):
    cat = portfolio.categoria
    client = adm()
    return lambda: client.post(
        f"/painel/categorias/{cat.pk}/", {"nome": cat.nome, "cor": "roxo"}
    )


def incluir_na_equipe(portfolio):
    client = adm()
    dados = {"grupo": "equipe", "nome": "Pessoa", "ordem": "1"}
    return lambda: client.post("/painel/catalogo/novo/", dados)


def excluir_da_equipe(portfolio):
    from catalogo.models import Credito

    credito = Credito.objects.create(grupo="equipe", nome="Pessoa", ordem=1)
    atualizar_pdfs()
    client = adm()
    return lambda: client.post(f"/painel/catalogo/{credito.pk}/excluir/")


def retirar_o_papel(portfolio):
    client = adm()
    return lambda: client.post(f"/painel/vinculos/{portfolio.vinculo_id}/remover/")


def desativar_a_conta(portfolio):
    from contas.servicos import salvar_permissoes

    quem = personagem("portal")
    return lambda: salvar_permissoes(
        quem,
        portfolio.vinculo.usuario,
        pode_modelos_3d=False,
        pode_infografico=False,
        is_active=False,
    )


MUDANCAS = {
    "portfólio aprovado": aprovar_portfolio,
    "cor da categoria": trocar_a_cor,
    "entra na equipe": incluir_na_equipe,
    "sai da equipe": excluir_da_equipe,
    "papel retirado": retirar_o_papel,
    "conta desativada": desativar_a_conta,
}


@VARIAS_CONEXOES
@pytest.mark.parametrize("mudanca", MUDANCAS)
def test_mudanca_publica_pede_a_geracao(mudanca, pedidos_de_pdf):
    """PDF sempre em dia: refaz sozinho quando o que é público muda."""
    portfolio = artesao_no_site(categoria_com_cor())
    atualizar_pdfs()
    agir = MUDANCAS[mudanca](portfolio)
    pedidos_de_pdf.clear()

    agir()

    assert len(pedidos_de_pdf) == 1


def envio_sem_aprovar(portfolio):
    client = entrar_como(portfolio.vinculo.usuario)
    return lambda: enviar_portfolio(client, portfolio, "Texto pendente")


def portfolio_vazio(portfolio):
    categoria_com_cor("Vime", "ocre")
    client = entrar_como(portfolio.vinculo.usuario)
    return lambda: client.post(
        f"/painel/portfolio/{portfolio.vinculo_id}/novo/", {"categoria": "vime"}
    )


def categoria_nova(portfolio):
    client = adm()
    return lambda: client.post(
        "/painel/categorias/nova/", {"nome": "Vime", "cor": "ocre"}
    )


def entrada_do_artesao(portfolio):
    return lambda: entrar_como(portfolio.vinculo.usuario)


def perfil_de_guia(portfolio):
    _, vinculo = novo_guia("Guia de Exemplo")
    perfil = perfil_de(vinculo)

    def agir():
        perfil.telefone = "(83) 3333-0000"
        perfil.save()

    return agir


def endereco_sem_a_opcao(portfolio):
    perfil = perfil_de(portfolio.vinculo)

    def agir():
        perfil.endereco = "Rua Reservada, 7"
        perfil.save()

    return agir


SEM_MUDANCA = {
    "envio pendente": envio_sem_aprovar,
    "portfólio vazio": portfolio_vazio,
    "categoria sem ninguém": categoria_nova,
    "entrada no painel": entrada_do_artesao,
    "perfil de guia": perfil_de_guia,
    "endereço sem a opção": endereco_sem_a_opcao,
}


@VARIAS_CONEXOES
@pytest.mark.parametrize("acao", SEM_MUDANCA)
def test_nada_publico_mudou(acao, pedidos_de_pdf):
    """PDF sempre em dia (design: se nada público mudou, não inicia nada)."""
    portfolio = artesao_no_site(categoria_com_cor())
    atualizar_pdfs()
    agir = SEM_MUDANCA[acao](portfolio)
    pedidos_de_pdf.clear()

    agir()

    assert pedidos_de_pdf == []
