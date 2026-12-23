"""Mudança add-acoes, issue #8: infográfico do reflorestamento.

Requisito "Infográfico do reflorestamento" e as regras do design sobre os
números, quem os altera e o log.
"""

import pytest
from conftest import (
    INFOGRAFICO,
    criar_acao,
    efetivando,
    formulario_com,
    itens_do_log,
    pede_login,
    personagem,
    tem_erro,
    texto_visivel,
)
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

REFLORESTAMENTO = "/acoes/reflorestamento/"


def no_log(detalhe):
    return ("alterou", "Números do infográfico", detalhe, "reflorestamento")


@pytest.fixture
def adm(client):
    client.force_login(personagem("com_infografico"))
    return client


def linhas(*pares, **em):
    """Os oito pares do formulário. `em` põe um par em uma linha: n3=(v, r)."""
    dados = {}
    todos = dict(enumerate(pares, 1)) | {int(k[1:]): v for k, v in em.items()}
    for n in range(1, 9):
        valor, rotulo = todos.pop(n, ("", ""))
        dados |= {f"numero-{n}-valor": valor, f"numero-{n}-rotulo": rotulo}
    for n, (valor, rotulo) in todos.items():
        dados |= {f"numero-{n}-valor": valor, f"numero-{n}-rotulo": rotulo}
    return dados


def gravar(client, dados):
    with efetivando():
        return client.post(INFOGRAFICO, dados)


def numeros():
    from acoes.models import Numero

    return list(Numero.objects.order_by("ordem").values_list("valor", "rotulo"))


def pagina():
    resposta = Client().get(REFLORESTAMENTO)
    assert resposta.status_code == 200
    return texto_visivel(resposta)


def test_ordem_na_pagina(adm):
    """Infográfico do reflorestamento, "Ordem na página": antes das ações."""
    criar_acao("reflorestamento", "Plantio no rio", publicada=True)
    assert gravar(adm, linhas(("12 mil", "mudas plantadas"))).status_code == 302

    visivel = pagina()

    for texto in ("12 mil", "mudas plantadas"):
        assert visivel.index(texto) < visivel.index("Plantio no rio"), texto
    educacao = Client().get("/acoes/educacao/").content.decode()
    assert "mudas plantadas" not in educacao


def test_linhas_vazias_ignoradas_e_na_ordem(adm):
    """Infográfico (design: oito linhas, a vazia é ignorada)."""
    pares = {"n2": ("30", "escolas"), "n5": ("7", "nascentes"), "n8": ("2", "viveiros")}

    assert gravar(adm, linhas(**pares)).status_code == 302

    assert numeros() == list(pares.values())
    visivel = pagina()
    assert visivel.index("escolas") < visivel.index("nascentes")
    assert visivel.index("nascentes") < visivel.index("viveiros")


def test_formulario_mostra_o_gravado_e_apagar_tira_do_site(adm):
    """Infográfico (design: sem nenhum número, nada dele aparece)."""
    tela = adm.get(INFOGRAFICO)
    campos = formulario_com(tela, "numero-1-valor")["campos"]
    assert "numero-8-rotulo" in campos and "numero-9-valor" not in campos
    gravar(adm, linhas(("12 mil", "mudas plantadas")))
    campos = formulario_com(adm.get(INFOGRAFICO), "numero-1-valor")["campos"]
    assert campos["numero-1-valor"] == "12 mil"
    assert campos["numero-1-rotulo"] == "mudas plantadas"

    assert gravar(adm, linhas()).status_code == 302

    assert numeros() == []
    assert "mudas plantadas" not in pagina()


@pytest.mark.parametrize(
    "par",
    [("5", ""), ("", "mudas"), ("v" * 21, "mudas"), ("5", "r" * 81)],
    ids=["sem rótulo", "sem valor", "valor longo", "rótulo longo"],
)
def test_linha_errada_nao_grava_nada(adm, par):
    """Infográfico (design: pela metade volta com erro; limites 20 e 80)."""
    gravar(adm, linhas(("1", "antes")))

    resposta = gravar(adm, linhas(("2", "depois"), par))

    assert resposta.status_code == 200 and tem_erro(resposta)
    assert numeros() == [("1", "antes")]
    assert itens_do_log() == [no_log("antes")]


def test_oito_no_limite_e_a_nona_nao_entra(adm):
    """Infográfico (design: até 8 números, de 20 e 80 caracteres)."""
    oito = [("v" * 20, f"{n}" + "r" * 79) for n in range(8)]

    gravar(adm, linhas(*oito, n9=("9", "nono")))

    assert numeros() == oito


def test_log_so_se_mudou(adm):
    """Infográfico (design: log em `reflorestamento`, se mudaram)."""
    gravar(adm, linhas(("1", "mudas")))
    gravar(adm, linhas(("1", "mudas")))
    assert itens_do_log() == [no_log("mudas")]

    gravar(adm, linhas(("2", "mudas")))

    assert itens_do_log() == [no_log("mudas"), no_log("mudas")]


@pytest.mark.parametrize(
    ("depois", "detalhe"),
    [
        ([("1", "mudas"), ("9", "escolas")], "escolas"),
        ([("1", "mudas"), ("2", "escolas"), ("3", "viveiros")], "viveiros"),
        ([("1", "mudas")], "escolas"),
        ([("1", "mudas"), ("2", "nascentes")], "nascentes; escolas"),
        ([("2", "escolas"), ("1", "mudas")], "ordem"),
        ([], "mudas; escolas"),
    ],
    ids=["valor", "novo", "tirado", "rótulo", "ordem", "todos tirados"],
)
def test_log_diz_qual_numero_mudou(adm, depois, detalhe):
    """Registro de quem fez o quê, "Alteração fora das aprovações": qual número."""
    gravar(adm, linhas(("1", "mudas"), ("2", "escolas")))

    gravar(adm, linhas(*depois))

    assert itens_do_log()[1:] == [no_log(detalhe)]


def test_log_de_linha_repetida_que_sai(adm):
    """Registro, "Alteração fora das aprovações": tirar uma repetida não é ordem."""
    gravar(adm, linhas(("1", "mudas"), ("1", "mudas")))

    gravar(adm, linhas(("1", "mudas")))

    assert itens_do_log()[1:] == [no_log("mudas")]


def test_log_com_rotulos_longos_cita_todos(adm):
    """Registro, "Alteração fora das aprovações": nenhum número some no corte."""
    antes = [("1", f"antigo {n} " + "a" * 71) for n in range(8)]
    depois = [("1", f"novo {n} " + "b" * 73) for n in range(8)]
    gravar(adm, linhas(*antes))

    gravar(adm, linhas(*depois))

    detalhe = itens_do_log()[1][2]
    assert len(detalhe) <= 255
    for n in range(8):
        assert f"antigo {n}" in detalhe and f"novo {n}" in detalhe


def test_quem_ve_o_log_le_qual_numero_mudou(adm):
    """Registro de quem fez o quê, "Alteração fora das aprovações": na tela."""
    gravar(adm, linhas(("1", "mudas"), ("2", "escolas")))
    gravar(adm, linhas(("1", "mudas"), ("9", "escolas")))
    client = Client()
    client.force_login(personagem("adm_reflorestamento"))

    visivel = texto_visivel(client.get("/painel/registros/"))

    # O mais novo vem primeiro: vai do primeiro item até o seguinte.
    primeiro = visivel.split("Números do infográfico")[1]
    assert "escolas" in primeiro and "mudas" not in primeiro


def test_texto_digitado_nao_vira_html(adm):
    """Infográfico: os números não são interpretados como HTML."""
    gravar(adm, linhas(("<b>1</b>", "<script>alert(1)</script>")))

    conteudo = Client().get(REFLORESTAMENTO).content.decode()

    assert "<script>alert" not in conteudo and "<b>1</b>" not in conteudo


@pytest.mark.parametrize(
    "quem",
    ["adm_reflorestamento", "adm_educacao", "com_modelos_3d", "sem_papel", None],
)
def test_quem_nao_altera_os_numeros(client, quem):
    """Infográfico (design: só `pode_editar_infografico`)."""
    if quem:
        client.force_login(personagem(quem))

    respostas = client.get(INFOGRAFICO), gravar(client, linhas(("1", "mudas")))

    for resposta in respostas:
        if quem:
            assert resposta.status_code == 403
        else:
            pede_login(resposta, INFOGRAFICO)
    assert numeros() == [] and itens_do_log() == []


@pytest.mark.parametrize(
    "quem, ve",
    [("com_infografico", True), ("portal", True), ("adm_reflorestamento", False)],
)
def test_menu_do_painel(client, quem, ve):
    """Infográfico (design: "Infográfico" no menu para quem pode)."""
    client.force_login(personagem(quem))

    conteudo = client.get("/painel/").content.decode()

    assert (f'href="{INFOGRAFICO}"' in conteudo) == ve
