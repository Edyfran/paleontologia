"""Mudança add-turismo, issue #11: roteiros no painel, aprovação, marcação e log.

Requisitos "Roteiros", "Quilometragem digitada" e "Roteiro livre para qualquer
guia". As telas públicas estão em test_turismo_publico.py.
"""

import re

import pytest
from conftest import (
    NOVO_ROTEIRO,
    ROTEIROS,
    VARIAS_CONEXOES,
    com_a_linha_presa,
    criar_local,
    criar_roteiro,
    decidir,
    enviar_roteiro,
    envio_pendente,
    formulario_com,
    itens_do_log,
    linhas_do_formulario,
    novo_guia,
    pede_login,
    personagem,
    pontos_de,
    quebrar_o_log,
    secao,
    tem_erro,
    texto_visivel,
    vinculo_de,
)
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

FILA = "/painel/aprovacoes/"


def roteiros():
    from turismo.models import Roteiro

    return Roteiro.objects.order_by("pk")


def envios():
    from aprovacao.models import Envio

    return Envio.objects.order_by("pk")


def marcados(roteiro):
    from turismo.models import GuiaDoRoteiro

    return set(
        GuiaDoRoteiro.objects.filter(roteiro_id=roteiro.pk).values_list(
            "vinculo_id", flat=True
        )
    )


def no_ar(roteiro):
    roteiro.refresh_from_db()
    return roteiro.nome, roteiro.descricao, roteiro.pontos


@pytest.fixture
def locais():
    return [criar_local(nome) for nome in ("Vale", "Museu", "Mirante")]


@pytest.fixture
def guia(client):
    """O vínculo do guia que já entrou no `client`."""
    usuario, vinculo = novo_guia("Maria Guia")
    client.force_login(usuario)
    return vinculo


def tres_linhas(locais):
    a, b, c = locais
    return [(a, "", "Ver o vale"), (b, "12,5", "Visitar"), (c, "7.5", "Fotografar")]


def cliente(usuario):
    client = Client()
    client.force_login(usuario)
    return client


# Criar, aprovar e recusar.


def test_criar_grava_vazio_com_envio_e_marcacao(client, guia, locais):
    """Roteiros (design: roteiro vazio, marcação de quem criou e envio)."""
    resposta = enviar_roteiro(client, tres_linhas(locais), descricao="Um dia")
    assert resposta.status_code == 302
    roteiro = roteiros().get()
    assert (roteiro.criador_id, roteiro.nome, roteiro.pontos) == (guia.pk, "", [])
    assert roteiro.slug == "roteiro-das-pegadas"
    assert marcados(roteiro) == {guia.pk}
    envio = envio_pendente(roteiro)
    assert (envio.autor, envio.secao.slug) == (guia.usuario, "turismo")
    a, b, c = locais
    assert envio.dados == {
        "nome": "Roteiro das pegadas",
        "descricao": "Um dia",
        "pontos": [
            {"local": a.pk, "km": "0.0", "fazer": "Ver o vale"},
            {"local": b.pk, "km": "12.5", "fazer": "Visitar"},
            {"local": c.pk, "km": "7.5", "fazer": "Fotografar"},
        ],
    }
    assert Client().get(f"/turismo/roteiros/{roteiro.slug}/").status_code == 404


def test_aprovado_mostra_os_pontos_na_ordem_com_o_total(client, guia, locais):
    """Roteiros, "Ordem dos pontos", e Quilometragem, "Total do roteiro"."""
    enviar_roteiro(client, tres_linhas(locais))
    roteiro = roteiros().get()
    envio = envio_pendente(roteiro)
    adm = cliente(personagem("adm_turismo"))
    assert adm.post(f"{FILA}{envio.pk}/aprovar/").status_code == 302
    assert no_ar(roteiro)[0] == "Roteiro das pegadas"

    texto = texto_visivel(Client().get(f"/turismo/roteiros/{roteiro.slug}/"))
    ordem = ["Vale", "Ver o vale", "Museu", "Visitar", "Mirante", "Fotografar"]
    posicoes = [texto.index(trecho) for trecho in ordem]
    assert posicoes == sorted(posicoes), texto
    assert re.search(r"(?<![\d.,])12[.,]5\s*km", texto)
    assert re.search(r"(?<![\d.,])7[.,]5\s*km", texto)
    assert re.search(r"(?<![\d.,])20([.,]0)?\s*km", texto)


def test_fila_mostra_os_pontos(client, guia, locais):
    """Roteiros (design: na fila, nome do local, quilometragem e o que fazer)."""
    enviar_roteiro(client, tres_linhas(locais))
    texto = texto_visivel(cliente(personagem("adm_turismo")).get(FILA))
    ordem = ["Vale", "Ver o vale", "Museu", "Visitar", "Mirante", "Fotografar"]
    posicoes = [texto.index(trecho) for trecho in ordem]
    assert posicoes == sorted(posicoes), texto
    assert re.search(r"12[.,]5", texto) and re.search(r"7[.,]5", texto)


def test_reenvio_substitui_o_pendente(client, guia, locais):
    """Roteiros (design: aprovação; o envio novo substitui o pendente)."""
    enviar_roteiro(client, tres_linhas(locais))
    roteiro = roteiros().get()
    primeiro = envio_pendente(roteiro).pk
    resposta = enviar_roteiro(client, tres_linhas(locais), roteiro, nome="Novo nome")
    assert resposta.status_code == 302
    envio = envio_pendente(roteiro)
    assert envio.pk != primeiro and envio.dados["nome"] == "Novo nome"
    assert envios().count() == 1 and roteiros().count() == 1
    decidir(roteiro)
    assert roteiro.nome == "Novo nome"
    assert roteiro.slug == "roteiro-das-pegadas", "o slug vem do primeiro nome"


def test_slug_nao_se_repete(client, guia, locais):
    """Roteiros (design: slug único)."""
    enviar_roteiro(client, tres_linhas(locais))
    enviar_roteiro(client, tres_linhas(locais))
    primeiro, segundo = roteiros()
    assert primeiro.slug != segundo.slug


def test_recusa_mantem_o_que_esta_no_ar(client, guia, locais):
    """Roteiros (design: recusado, o site continua como estava)."""
    roteiro = criar_roteiro(guia, locais)
    antes = no_ar(roteiro)
    enviar_roteiro(client, tres_linhas(locais), roteiro, nome="Proposta")
    assert no_ar(roteiro) == antes, "editar não pode mexer no que está no ar"
    decidir(roteiro, "recusar")
    assert no_ar(roteiro) == antes


def test_recusado_sem_publicacao_continua_na_lista_do_guia(client, guia, locais):
    """Roteiros (design: o guia pode corrigir e enviar de novo)."""
    enviar_roteiro(client, tres_linhas(locais))
    roteiro = roteiros().get()
    decidir(roteiro, "recusar")
    assert Client().get(f"/turismo/roteiros/{roteiro.slug}/").status_code == 404
    assert f"{ROTEIROS}{roteiro.pk}/" in client.get(ROTEIROS).content.decode()
    assert enviar_roteiro(client, tres_linhas(locais), roteiro).status_code == 302
    assert envio_pendente(roteiro)


def test_formulario_comeca_pelo_pendente_ou_pelo_aprovado(client, guia, locais):
    """Roteiros (design: o formulário começa pelo pendente, senão pelo aprovado)."""
    roteiro = criar_roteiro(guia, locais[:2])
    endereco = f"{ROTEIROS}{roteiro.pk}/"
    campos = formulario_com(client.get(endereco), "nome")["campos"]
    assert campos["nome"] == "Roteiro das pegadas"
    assert campos["ponto-1-local"] == str(locais[0].pk)
    assert campos["ponto-2-fazer"].strip() == "Fazer 2"
    assert campos["ponto-2-km"].replace(",", ".") == "1.5"
    enviar_roteiro(client, tres_linhas(locais), roteiro, nome="Proposta")
    campos = formulario_com(client.get(endereco), "nome")["campos"]
    assert campos["nome"] == "Proposta"
    assert campos["ponto-3-local"] == str(locais[2].pk)


def test_roteiro_novo_abre_com_duas_linhas(client, guia, locais):
    """Roteiros (design: um roteiro novo abre com duas linhas)."""
    campos = formulario_com(client.get(NOVO_ROTEIRO), "nome")["campos"]
    assert {"ponto-1-local", "ponto-2-local", "ponto-2-km"} <= set(campos)
    assert {"ponto-1-fazer", "ponto-2-fazer"} <= set(campos)
    assert "ponto-3-local" not in campos


# Validação.


@pytest.mark.parametrize(
    "digitado, gravado",
    [("0", "0.0"), ("12", "12.0"), ("12,5", "12.5"), ("999,9", "999.9")],
)
def test_quilometragem_aceita(client, guia, locais, digitado, gravado):
    """Quilometragem digitada (design: de 0 a 999,9, com vírgula ou ponto)."""
    linhas = [(locais[0], "", "Ver"), (locais[1], digitado, "Andar")]
    assert enviar_roteiro(client, linhas).status_code == 302
    assert envio_pendente(roteiros().get()).dados["pontos"][1]["km"] == gravado


@pytest.mark.parametrize(
    "digitado", ["", "-1", "1000", "999,95", "1,25", "dez", "nan", "inf", "1.000,0"]
)
def test_quilometragem_recusada(client, guia, locais, digitado):
    """Quilometragem digitada: fora do formato ou dos limites, nada é gravado."""
    linhas = [(locais[0], "", "Ver"), (locais[1], digitado, "Andar")]
    resposta = enviar_roteiro(client, linhas)
    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not envios().exists() and not roteiros().exists()


def test_primeiro_ponto_fica_sempre_em_zero(client, guia, locais):
    """Quilometragem digitada (design: no primeiro ponto não é pedida)."""
    linhas = [(locais[0], "7", "Ver"), (locais[1], "1", "Andar")]
    assert enviar_roteiro(client, linhas).status_code == 302
    assert envio_pendente(roteiros().get()).dados["pontos"][0]["km"] == "0.0"


def test_linhas_vazias_sao_ignoradas_e_local_pode_repetir(client, guia, locais):
    """Roteiros (design: linha toda vazia é ignorada; o local pode repetir)."""
    a, b, _ = locais
    vazia = ("", "", "")
    linhas = [vazia, (a, "", "Ida"), vazia, (b, "2", "Meio"), (a, "2", "Volta"), vazia]
    assert enviar_roteiro(client, linhas).status_code == 302
    pontos = envio_pendente(roteiros().get()).dados["pontos"]
    assert [(p["local"], p["km"], p["fazer"]) for p in pontos] == [
        (a.pk, "0.0", "Ida"),
        (b.pk, "2.0", "Meio"),
        (a.pk, "2.0", "Volta"),
    ]


@pytest.mark.parametrize(
    "metade",
    [("", "", "Só o texto"), ("", "3", ""), ("local", "3", ""), ("local", "", "Texto")],
)
def test_linha_pela_metade_volta_com_erro(client, guia, locais, metade):
    """Roteiros (design: linha pela metade volta com o erro no campo)."""
    local, km, fazer = metade
    linhas = [(locais[0], "", "Ver"), (locais[1], "2", "Andar")]
    linhas.append((locais[2] if local else "", km, fazer))
    resposta = enviar_roteiro(client, linhas)
    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not envios().exists()


@pytest.mark.parametrize("quantos, aceito", [(1, False), (20, True), (21, False)])
def test_numero_de_pontos(client, guia, locais, quantos, aceito):
    """Roteiros (design: de 2 a 20 pontos)."""
    linhas = [(locais[n % 3], "1", f"Parada {n}") for n in range(quantos)]
    resposta = enviar_roteiro(client, linhas)
    assert resposta.status_code == (302 if aceito else 200)
    assert envios().count() == int(aceito)


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("nome", ""),
        ("nome", "a" * 121),
        ("descricao", "a" * 2001),
        ("ponto-2-fazer", "a" * 501),
        ("ponto-2-local", "999999"),
        ("ponto-2-local", "abc"),
    ],
)
def test_campos_recusados(client, guia, locais, campo, valor):
    """Roteiros (design: limites dos textos e local que não existe)."""
    resposta = enviar_roteiro(client, tres_linhas(locais), **{campo: valor})
    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert not envios().exists() and not roteiros().exists()


def test_textos_no_limite(client, guia, locais):
    """Roteiros (design: nome até 120, descrição até 2.000, fazer até 500)."""
    resposta = enviar_roteiro(
        client,
        tres_linhas(locais),
        nome="a" * 120,
        descricao="b" * 2000,
        **{"ponto-2-fazer": "c" * 500},
    )
    assert resposta.status_code == 302


def conjunto(a, b, **troca):
    return {"nome": "Roteiro", "descricao": "", "pontos": pontos_de(a, b)} | troca


def com_ponto(dados, n=1, **troca):
    dados["pontos"][n] |= troca
    return dados


RUINS = {
    "sem pontos": lambda d: d | {"pontos": []},
    "um ponto": lambda d: d | {"pontos": d["pontos"][:1]},
    "21 pontos": lambda d: d | {"pontos": d["pontos"][:1] + [d["pontos"][1]] * 20},
    "pontos não é lista": lambda d: d | {"pontos": {"a": 1, "b": 2}},
    "ponto não é objeto": lambda d: d | {"pontos": ["a", "b"]},
    "ponto sem chaves": lambda d: d | {"pontos": [{}, {}]},
    "local inexistente": lambda d: com_ponto(d, local=999999),
    "local em texto": lambda d: com_ponto(d, local="abc"),
    "local em lista": lambda d: com_ponto(d, local=[1]),
    "km número": lambda d: com_ponto(d, km=1.5),
    "km com vírgula": lambda d: com_ponto(d, km="1,5"),
    "km com duas casas": lambda d: com_ponto(d, km="1.25"),
    "km negativa": lambda d: com_ponto(d, km="-1.0"),
    "km grande": lambda d: com_ponto(d, km="1000.0"),
    "km nan": lambda d: com_ponto(d, km="NaN"),
    "km infinita": lambda d: com_ponto(d, km="Infinity"),
    "primeiro km": lambda d: com_ponto(d, 0, km="5.0"),
    "fazer vazio": lambda d: com_ponto(d, fazer=""),
    "fazer longo": lambda d: com_ponto(d, fazer="a" * 501),
    "fazer não é texto": lambda d: com_ponto(d, fazer=7),
    "nome vazio": lambda d: d | {"nome": ""},
    "nome longo": lambda d: d | {"nome": "a" * 121},
    "nome não é texto": lambda d: d | {"nome": 7},
    "descrição longa": lambda d: d | {"descricao": "a" * 2001},
}


@pytest.mark.parametrize("caso", RUINS)
def test_conferir_envio_recusa_dados_malformados(locais, caso):
    """Roteiros (design: `conferir_envio` confere o conjunto)."""
    roteiro = criar_roteiro(novo_guia()[1], locais)
    bons = conjunto(*locais[:2])
    roteiro.conferir_envio(bons)
    with pytest.raises(ValidationError):
        roteiro.conferir_envio(RUINS[caso](conjunto(*locais[:2])))


def test_envio_para_local_apagado_nao_e_aprovado(client, guia, locais):
    """Roteiros (design: local que não existe mais volta com erro)."""
    enviar_roteiro(client, tres_linhas(locais))
    roteiro = roteiros().get()
    locais[2].delete()
    envio = envio_pendente(roteiro)
    adm = cliente(personagem("adm_turismo"))
    assert adm.get(FILA).status_code == 200
    assert adm.post(f"{FILA}{envio.pk}/aprovar/").status_code == 302
    assert no_ar(roteiro)[0] == ""


# Mudar as linhas sem JavaScript.


def mudar(client, linhas, acao, roteiro=None, **extra):
    resposta = enviar_roteiro(
        client, linhas, roteiro, descricao="Texto digitado", acao=acao, **extra
    )
    assert "aria-invalid" not in resposta.content.decode()
    assert "errorlist" not in resposta.content.decode()
    campos = formulario_com(resposta, "nome")["campos"]
    assert campos["nome"] == "Roteiro das pegadas"
    assert campos["descricao"].strip() == "Texto digitado"
    assert not envios().exists()
    vistas, n = [], 1
    while f"ponto-{n}-local" in campos:
        fazer = campos.get(f"ponto-{n}-fazer", "").strip()
        km = campos.get(f"ponto-{n}-km", "") if n > 1 else ""
        vistas.append((campos[f"ponto-{n}-local"], km, fazer))
        n += 1
    return vistas


def como_texto(linhas):
    return [(str(getattr(a, "pk", a)), km, fazer) for a, km, fazer in linhas]


@pytest.fixture
def digitadas(locais):
    """Linhas com coisas que o envio recusaria: nada pode se perder."""
    a, b, c = locais
    return [(a, "", "Um"), (b, "2,5", ""), (c, "abc", "Três")]


def test_adicionar_linha(client, guia, digitadas):
    """Roteiros (design: `acao=adicionar` devolve o formulário com mais uma)."""
    vistas = mudar(client, digitadas, "adicionar")
    assert vistas == como_texto(digitadas) + [("", "", "")]
    assert not roteiros().exists()


@pytest.mark.parametrize(
    "acao, ordem",
    [
        ("descer-2", [0, 2, 1]),
        ("subir-3", [0, 2, 1]),
        ("remover-2", [0, 2]),
        ("remover-3", [0, 1]),
        ("subir-1", [0, 1, 2]),
        ("descer-3", [0, 1, 2]),
        ("subir-99", [0, 1, 2]),
    ],
)
def test_mudar_a_ordem_ou_remover(client, guia, digitadas, acao, ordem):
    """Roteiros (design: subir, descer e remover; a km fica com o ponto)."""
    vistas = mudar(client, digitadas, acao)
    assert vistas == [como_texto(digitadas)[n] for n in ordem]
    assert not roteiros().exists()


def test_subir_para_o_primeiro_lugar(client, guia, locais):
    """Roteiros (design: ao subir, o ponto leva o local e o que fazer)."""
    vistas = mudar(client, tres_linhas(locais), "subir-2")
    assert [(v[0], v[2]) for v in vistas] == [
        (str(locais[1].pk), "Visitar"),
        (str(locais[0].pk), "Ver o vale"),
        (str(locais[2].pk), "Fotografar"),
    ]


@pytest.mark.parametrize("acao", ["adicionar", "remover-1", "remover-2"])
def test_acoes_nos_limites_nao_gravam(client, guia, locais, acao):
    """Roteiros (design: botões não gravam, com 2 ou com 20 linhas)."""
    quantas = 20 if acao == "adicionar" else 2
    linhas = [(locais[0], "1", f"Parada {n}") for n in range(quantas)]
    mudar(client, linhas, acao)
    assert not roteiros().exists()


def test_botoes_nao_mudam_o_roteiro_que_existe(client, guia, locais):
    """Roteiros (design: botões devolvem o formulário sem gravar)."""
    roteiro = criar_roteiro(guia, locais)
    antes, registros = no_ar(roteiro), itens_do_log()
    mudar(client, tres_linhas(locais), "remover-1", roteiro)
    assert no_ar(roteiro) == antes
    assert itens_do_log() == registros


def test_outro_valor_de_acao_envia(client, guia, locais):
    """Roteiros (design: outro valor de `acao` envia para aprovação)."""
    resposta = enviar_roteiro(client, tres_linhas(locais), acao="salvar")
    assert resposta.status_code == 302
    assert envios().count() == 1


def test_enter_envia_e_os_botoes_existem(client, guia, locais):
    """Roteiros (design: Enter envia, e nunca muda as linhas)."""
    botoes = formulario_com(client.get(NOVO_ROTEIRO), "nome")["botoes"]
    nome, valor = botoes[0]
    mudancas = r"adicionar|(subir|descer|remover)-\d+"
    assert not (nome == "acao" and re.fullmatch(mudancas, valor or "")), botoes
    acoes = {valor for nome, valor in botoes if nome == "acao"}
    assert {"adicionar", "descer-1", "subir-2", "remover-1"} <= acoes


# Quem pode.


@pytest.mark.parametrize(
    "quem, lista, novo",
    [
        ("guia", 200, 200),
        ("adm_turismo", 200, 403),
        ("portal", 200, 403),
        ("artesao", 403, 403),
        ("sem_papel", 403, 403),
        ("adm_artesaos", 403, 403),
    ],
)
def test_quem_abre_a_lista_e_cria(client, locais, quem, lista, novo):
    """Roteiros (design: cria quem é guia)."""
    client.force_login(personagem(quem))
    assert client.get(ROTEIROS).status_code == lista
    assert client.get(NOVO_ROTEIRO).status_code == novo
    resposta = enviar_roteiro(client, tres_linhas(locais))
    assert resposta.status_code == (302 if novo == 200 else 403)
    assert roteiros().count() == int(novo == 200)


@pytest.mark.parametrize(
    "quem", ["guia", "adm_turismo", "portal", "artesao", "adm_artesaos"]
)
def test_so_o_criador_edita(client, locais, quem):
    """Roteiros (design: na edição, só o criador)."""
    roteiro = criar_roteiro(novo_guia()[1], locais)
    antes = no_ar(roteiro)
    client.force_login(personagem(quem))
    endereco = f"{ROTEIROS}{roteiro.pk}/"
    assert client.get(endereco).status_code == 403
    for acao in ("", "adicionar"):
        resposta = enviar_roteiro(client, tres_linhas(locais), roteiro, acao=acao)
        assert resposta.status_code == 403
    assert no_ar(roteiro) == antes and not envios().exists()


def test_visitante_nao_mexe_em_roteiro(client, locais):
    """Roteiros: sem login, tudo vai para a entrada."""
    roteiro = criar_roteiro(novo_guia()[1], locais)
    antes = no_ar(roteiro), marcados(roteiro)
    base = f"{ROTEIROS}{roteiro.pk}/"
    for endereco in (ROTEIROS, NOVO_ROTEIRO, base):
        pede_login(client.get(endereco), endereco)
    for endereco in (NOVO_ROTEIRO, base, f"{base}guia/", f"{base}excluir/"):
        pede_login(client.post(endereco, {"faz": "0"}), endereco)
    assert (no_ar(roteiro), marcados(roteiro)) == antes


def test_lista_do_painel_de_cada_um(locais):
    """Roteiros (design: o guia vê os seus e os publicados; o admin, excluir)."""
    meu_usuario, meu = novo_guia()
    outro_usuario, outro = novo_guia()
    alheio = criar_roteiro(outro, locais, nome="Roteiro alheio")
    rascunho = criar_roteiro(outro, locais, nome="", pontos=[], slug="rascunho")
    proprio = criar_roteiro(meu, locais, nome="", pontos=[], slug="meu-rascunho")
    pagina = cliente(meu_usuario).get(ROTEIROS).content.decode()
    assert f"{ROTEIROS}{proprio.pk}/" in pagina
    assert f"{ROTEIROS}{alheio.pk}/guia/" in pagina
    assert f"{ROTEIROS}{alheio.pk}/excluir/" not in pagina
    assert f"{ROTEIROS}{rascunho.pk}/" not in pagina

    pagina = cliente(personagem("adm_turismo")).get(ROTEIROS).content.decode()
    assert f"{ROTEIROS}{alheio.pk}/excluir/" in pagina
    assert f"{ROTEIROS}{rascunho.pk}/excluir/" in pagina
    assert f'"{ROTEIROS}{rascunho.pk}/"' not in pagina


def test_recusado_reabre_com_o_que_foi_digitado(client, guia, locais):
    """Roteiros (design: o nunca publicado reabre com o último recusado)."""
    for nome in ("Primeira versão", "Segunda versão"):
        roteiro = roteiros().first()
        enviar_roteiro(client, tres_linhas(locais), roteiro, nome=nome)
        decidir(roteiros().get(), "recusar")
    roteiro = roteiros().get()
    pagina = client.get(f"{ROTEIROS}{roteiro.pk}/").content.decode()
    assert "Segunda versão" in pagina and "Primeira versão" not in pagina
    assert all(linha[2] in pagina for linha in tres_linhas(locais))


def test_nome_recusado_nao_vira_endereco(client, guia, locais):
    """Roteiros (design: o endereço acompanha o nome até a publicação)."""
    enviar_roteiro(client, tres_linhas(locais), nome="Nome ruim")
    roteiro = roteiros().get()
    decidir(roteiro, "recusar")
    enviar_roteiro(client, tres_linhas(locais), roteiro, nome="Trilha bonita")
    decidir(roteiro)
    roteiro.refresh_from_db()
    assert roteiro.slug == "trilha-bonita"
    enviar_roteiro(client, tres_linhas(locais), roteiro, nome="Outro nome")
    decidir(roteiro)
    roteiro.refresh_from_db()
    assert (roteiro.nome, roteiro.slug) == ("Outro nome", "trilha-bonita")


# Marcar que faz.


def marcar(client, roteiro, faz="1"):
    return client.post(f"{ROTEIROS}{roteiro.pk}/guia/", {"faz": faz})


def test_outro_guia_adere(client, guia, locais):
    """Roteiro livre, "Outro guia adere": a página lista os dois guias."""
    criador = novo_guia("Pedro Guia")[1]
    roteiro = criar_roteiro(criador, locais)
    assert marcar(client, roteiro).status_code == 302
    assert marcados(roteiro) == {criador.pk, guia.pk}
    assert not envios().exists(), "marcar não passa por aprovação"
    texto = texto_visivel(Client().get(f"/turismo/roteiros/{roteiro.slug}/"))
    assert "Pedro Guia" in texto and "Maria Guia" in texto


def test_marcar_desmarcar_e_log(client, guia, locais):
    """Roteiro livre (design: desmarcar; o log só registra o que mudou)."""
    roteiro = criar_roteiro(novo_guia()[1], locais)
    for faz in ("1", "1", "0", "0"):
        assert marcar(client, roteiro, faz).status_code == 302
    assert guia.pk not in marcados(roteiro)
    item = "Roteiro Roteiro das pegadas"
    assert itens_do_log() == [
        ("alterou", item, "passou a fazer", "turismo"),
        ("alterou", item, "deixou de fazer", "turismo"),
    ]


def test_criador_pode_desmarcar(client, guia, locais):
    """Roteiro livre (design: quem cria começa marcado e pode desmarcar)."""
    roteiro = criar_roteiro(guia, locais)
    assert marcar(client, roteiro, "0").status_code == 302
    assert marcados(roteiro) == set()
    assert client.get(f"{ROTEIROS}{roteiro.pk}/").status_code == 200


@pytest.mark.parametrize(
    "quem", ["adm_turismo", "portal", "artesao", "adm_artesaos", "sem_papel"]
)
def test_so_guia_marca(client, locais, quem):
    """Roteiro livre (design: marcar é de guia)."""
    criador = novo_guia()[1]
    roteiro = criar_roteiro(criador, locais)
    client.force_login(personagem(quem))
    for faz in ("1", "0"):
        assert marcar(client, roteiro, faz).status_code == 403
    assert marcados(roteiro) == {criador.pk}


def test_marcar_so_por_post(client, guia, locais):
    """Roteiro livre (design: marcar só por POST)."""
    criador = novo_guia()[1]
    roteiro = criar_roteiro(criador, locais)
    resposta = client.get(f"{ROTEIROS}{roteiro.pk}/guia/?faz=1")
    assert resposta.status_code == 405
    assert marcados(roteiro) == {criador.pk}


def test_nao_marca_roteiro_sem_publicacao(client, guia, locais):
    """Roteiro livre (design: só roteiro publicado)."""
    roteiro = criar_roteiro(novo_guia()[1], locais, nome="", pontos=[], slug="x")
    antes = marcados(roteiro)
    assert marcar(client, roteiro).status_code in (403, 404)
    assert marcados(roteiro) == antes and not itens_do_log()


def test_uma_marcacao_por_guia(locais):
    """Roteiro livre (design: `GuiaDoRoteiro` único por par)."""
    from turismo.models import GuiaDoRoteiro

    criador = novo_guia()[1]
    roteiro = criar_roteiro(criador, locais)
    with pytest.raises(IntegrityError), transaction.atomic():
        GuiaDoRoteiro.objects.create(roteiro=roteiro, vinculo=criador)


# Excluir roteiro.


def excluir(client, roteiro):
    return client.post(f"{ROTEIROS}{roteiro.pk}/excluir/")


@pytest.mark.parametrize("quem", ["adm_turismo", "portal"])
def test_excluir_recusa_o_pendente_e_apaga(client, locais, quem):
    """Roteiros (design: excluir recusa o envio pendente, com registro)."""
    usuario, criador = novo_guia()
    roteiro = criar_roteiro(criador, locais)
    enviar_roteiro(cliente(usuario), tres_linhas(locais), roteiro, nome="Proposta")
    envio = envio_pendente(roteiro)
    antes = len(itens_do_log())
    client.force_login(personagem(quem))
    assert excluir(client, roteiro).status_code == 302
    assert not roteiros().exists() and marcados(roteiro) == set()
    envio.refresh_from_db()
    assert envio.situacao == "recusado"
    registros = itens_do_log(antes)
    assert sorted(r[0] for r in registros) == ["excluiu", "recusou"]
    excluiu = next(r for r in registros if r[0] == "excluiu")
    assert excluiu[1::2] == ("Roteiro Roteiro das pegadas", "turismo")
    assert client.get(FILA).status_code == 200
    assert Client().get(f"/turismo/roteiros/{roteiro.slug}/").status_code == 404


@pytest.mark.parametrize("quem", ["criador", "guia", "artesao", "adm_artesaos"])
def test_quem_nao_exclui_roteiro(client, locais, quem):
    """Roteiros (design: excluir é só de quem administra turismo)."""
    usuario, criador = novo_guia()
    roteiro = criar_roteiro(criador, locais)
    client.force_login(usuario if quem == "criador" else personagem(quem))
    assert excluir(client, roteiro).status_code == 403
    assert roteiros().exists() and not itens_do_log()


def test_excluir_roteiro_so_por_post(client, locais):
    """Roteiros (design: excluir só por POST)."""
    roteiro = criar_roteiro(novo_guia()[1], locais)
    client.force_login(personagem("adm_turismo"))
    assert client.get(f"{ROTEIROS}{roteiro.pk}/excluir/").status_code == 405
    assert roteiros().exists()


# Tirar o papel de guia.


def tirar_o_papel(vinculo, quem="adm_turismo"):
    resposta = cliente(personagem(quem)).post(f"/painel/vinculos/{vinculo.pk}/remover/")
    assert resposta.status_code == 302, resposta.status_code


def test_retirada_do_papel_de_guia(locais):
    """Roteiros (design: publicados ficam sem criador; o resto é apagado)."""
    usuario, vinculo = novo_guia("Pedro Guia")
    outro_usuario, outro = novo_guia("Maria Guia")
    publicado = criar_roteiro(vinculo, locais)
    marcar(cliente(outro_usuario), publicado)
    antes = no_ar(publicado)
    guia = cliente(usuario)
    enviar_roteiro(guia, tres_linhas(locais), publicado, nome="Proposta")
    enviar_roteiro(guia, tres_linhas(locais), nome="Nunca publicado")
    enviar_roteiro(guia, tres_linhas(locais), nome="Só recusado")
    decidir(roteiros().last(), "recusar")
    pendentes = [e.pk for e in envios().filter(situacao="pendente")]
    assert len(pendentes) == 2

    tirar_o_papel(vinculo)

    assert list(roteiros()) == [publicado]
    assert no_ar(publicado) == antes
    assert publicado.criador_id is None
    assert marcados(publicado) == {outro.pk}
    assert {envios().get(pk=pk).situacao for pk in pendentes} == {"recusado"}
    texto = texto_visivel(Client().get(f"/turismo/roteiros/{publicado.slug}/"))
    assert "Maria Guia" in texto and "Pedro Guia" not in texto


def test_roteiro_sem_criador_nao_aceita_envio(locais):
    """Roteiros (design: roteiro sem criador não aceita envio)."""
    from aprovacao import servicos

    roteiro = criar_roteiro(None, locais)
    usuario = novo_guia()[0]
    guia = cliente(usuario)
    resposta = enviar_roteiro(guia, tres_linhas(locais), roteiro)
    assert resposta.status_code in (403, 404)
    with pytest.raises((ValidationError, PermissionDenied, servicos.AlvoInexistente)):
        servicos.enviar(usuario, roteiro, secao("turismo"), conjunto(*locais[:2]))
    assert not envios().exists()


def test_retirar_outro_papel_nao_mexe_nos_roteiros(locais):
    """Roteiros (design: só a retirada do papel de guia solta os roteiros)."""
    usuario, vinculo = novo_guia(quem="artesao_guia")
    enviar_roteiro(cliente(usuario), tres_linhas(locais))
    tirar_o_papel(vinculo_de(usuario, "artesaos", papel="artesao"), "adm_artesaos")
    roteiro = roteiros().get()
    assert roteiro.criador_id == vinculo.pk
    assert envio_pendente(roteiro)


# Log.


def test_log_de_enviar_aprovar_e_recusar(client, guia, locais):
    """Roteiros (design: log; o nome é o aprovado ou, antes, o slug)."""
    enviar_roteiro(client, tres_linhas(locais), nome="Primeiro nome")
    roteiro = roteiros().get()
    nome = guia.usuario.get_username()
    ((acao, item, _, onde),) = itens_do_log()
    assert (acao, item, onde) == (
        "enviou",
        f"{nome} (roteiro primeiro-nome)",
        "turismo",
    )
    decidir(roteiro)
    acao, item, detalhe, _ = itens_do_log(1)[0]
    assert (acao, item) == ("aprovou", f"{nome} (roteiro Primeiro nome)")
    assert "nome" in detalhe and "Ver o vale" not in detalhe
    enviar_roteiro(client, tres_linhas(locais), roteiro, nome="Segundo nome")
    decidir(roteiro, "recusar")
    assert [(r[0], r[1]) for r in itens_do_log(2)] == [
        ("enviou", f"{nome} (roteiro Primeiro nome)"),
        ("recusou", f"{nome} (roteiro Primeiro nome)"),
    ]


def test_sem_log_nao_sobra_roteiro(locais):
    """Roteiros (design: roteiro, marcação e envio na mesma transação)."""
    from turismo.models import GuiaDoRoteiro

    client = Client(raise_request_exception=False)
    client.force_login(novo_guia()[0])
    quebrar_o_log()
    assert enviar_roteiro(client, tres_linhas(locais)).status_code == 500
    assert not roteiros().exists() and not envios().exists()
    assert not GuiaDoRoteiro.objects.exists()


def test_criar_sem_login_nao_le_o_formulario(client, locais):
    """Roteiros: POST de visitante não grava nada."""
    dados = {"nome": "x"} | linhas_do_formulario(tres_linhas(locais))
    pede_login(client.post(NOVO_ROTEIRO, dados), NOVO_ROTEIRO)
    assert not roteiros().exists()


# Várias conexões: onde o design manda travar.


@VARIAS_CONEXOES
def test_local_apagado_durante_o_envio(locais):
    """Roteiros (design: `conferir_envio` trava os locais citados)."""
    from aprovacao import servicos
    from turismo.models import Local

    usuario, vinculo = novo_guia()
    roteiro = criar_roteiro(vinculo, locais)
    dados = conjunto(*locais[:2])
    turismo = secao("turismo")

    def apagar(cursor):
        cursor.execute(
            f"DELETE FROM {Local._meta.db_table} WHERE id = %s", [locais[1].pk]
        )

    erro = com_a_linha_presa(
        apagar, lambda: servicos.enviar(usuario, roteiro, turismo, dados)
    )
    assert isinstance(erro, ValidationError), erro
    assert not envios().exists()


@VARIAS_CONEXOES
def test_roteiro_publicado_durante_a_retirada_do_papel(locais):
    """Roteiros (design: a retirada trava os roteiros antes de apagar)."""
    from contas import servicos
    from turismo.models import Roteiro

    vinculo = novo_guia()[1]
    adm = personagem("adm_turismo")
    roteiro = criar_roteiro(vinculo, locais, nome="", pontos=[], slug="novo")

    def publicar(cursor):
        cursor.execute(
            f"UPDATE {Roteiro._meta.db_table} SET nome = %s WHERE id = %s",
            ["Publicado agora", roteiro.pk],
        )

    assert (
        com_a_linha_presa(publicar, lambda: servicos.remover_papel(vinculo, adm))
        is None
    )
    assert [(r.nome, r.criador_id) for r in roteiros()] == [("Publicado agora", None)]
