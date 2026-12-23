"""Mudança add-login-permissoes: perfil, envio, fila e decisão.

Requisitos "Artesão edita só o que é dele", "Aprovação antes de publicar" e
"Quem aprova". O perfil é o primeiro uso real: os cenários de portfólio e de
roteiro são testados pela tela nas issues de catálogo e de turismo.
"""

import contextlib

import pytest
from conftest import (
    ANTES,
    DEPOIS,
    enviar_perfil,
    perfil_de,
    perfil_publicado,
    personagem,
    retrato,
    vincular,
    vinculo_de,
)
from django.core.exceptions import PermissionDenied
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

APROVADO_ANTES = (ANTES["nome_publico"], ANTES["apresentacao"])
PROPOSTO = (DEPOIS["nome_publico"], DEPOIS["apresentacao"])
FILA = "/painel/aprovacoes/"
DECISOES = [("aprovar", "aprovado"), ("recusar", "recusado")]


def modelo_envio():
    from aprovacao.models import Envio

    return Envio


def servicos():
    from aprovacao import servicos as modulo

    return modulo


def edicao(vinculo):
    return f"/painel/perfil/{vinculo.pk}/"


def decisao(envio, acao):
    return f"/painel/aprovacoes/{envio.pk}/{acao}/"


def entrar_como(client, nome):
    usuario = personagem(nome)
    client.force_login(usuario)
    return usuario


def pendente(envio):
    envio.refresh_from_db()
    return (
        envio.situacao == "pendente"
        and envio.decidido_por is None
        and envio.decidido_em is None
    )


# Perfil.


@pytest.mark.parametrize("nome, slug", [("artesao", "artesaos"), ("guia", "turismo")])
def test_artesao_edita_o_proprio_envio_a_espera(client, nome, slug):
    """ "Edita o próprio" e "Envio à espera": entra na fila e não publica."""
    usuario = entrar_como(client, nome)
    vinculo = vinculo_de(usuario, slug)
    perfil_de(vinculo, **ANTES)

    assert client.get(edicao(vinculo)).status_code == 200
    resposta = client.post(edicao(vinculo), DEPOIS)

    assert resposta.status_code < 400
    envio = modelo_envio().objects.get()
    assert envio.situacao == "pendente"
    assert envio.autor == usuario
    assert envio.secao == vinculo.secao
    assert envio.alvo == perfil_de(vinculo)
    # O contato em branco vai junto. O endereço é só do artesão.
    contato = {"telefone": "", "redes": []}
    if slug == "artesaos":
        contato |= {"endereco": "", "publicar_endereco": False}
        contato |= {"email_publico": "", "whatsapp": "", "cidade": ""}
    assert envio.dados == DEPOIS | contato
    assert envio.criado_em is not None
    assert envio.decidido_por is None
    assert perfil_publicado(vinculo) == APROVADO_ANTES


def test_envio_a_espera_perfil_ainda_sem_nada_aprovado(client):
    """Aprovação antes de publicar, "Envio à espera": o primeiro envio."""
    vinculo = vinculo_de(entrar_como(client, "artesao"), "artesaos")

    client.post(edicao(vinculo), DEPOIS)

    assert modelo_envio().objects.get().situacao == "pendente"
    assert perfil_publicado(vinculo) == ("", "")


def test_envio_novo_substitui_o_pendente(client):
    """Aprovação antes de publicar (design: um pendente por autor e alvo)."""
    vinculo = vinculo_de(entrar_como(client, "artesao"), "artesaos")

    client.post(edicao(vinculo), DEPOIS)
    client.post(edicao(vinculo), {**DEPOIS, "apresentacao": "Terceira versão"})

    envio = modelo_envio().objects.get()
    assert envio.situacao == "pendente"
    assert envio.dados["apresentacao"] == "Terceira versão"


def test_envio_dos_dois_papeis_nao_se_substituem(client):
    """Artesão e guia, "Dois papéis": um envio pendente para cada perfil."""
    usuario = entrar_como(client, "artesao_guia")

    for slug in ("artesaos", "turismo"):
        client.post(edicao(vinculo_de(usuario, slug)), DEPOIS)

    secoes = modelo_envio().objects.values_list("secao__slug", flat=True)
    assert sorted(secoes) == ["artesaos", "turismo"]


@pytest.mark.parametrize(
    "nome",
    [
        "outro_artesao",
        "guia",
        "sem_papel",
        "adm_artesaos",
        "adm_turismo",
        "portal",
    ],
)
def test_artesao_tenta_editar_o_de_outro(client, nome):
    """ "Tenta editar o de outro": trocar o id no endereço não dá acesso."""
    dono = personagem("artesao")
    vinculo = vinculo_de(dono, "artesaos")
    perfil_de(vinculo, **ANTES)
    entrar_como(client, nome)
    antes = retrato()

    assert client.get(edicao(vinculo)).status_code == 403
    resposta = client.post(edicao(vinculo), DEPOIS)

    assert resposta.status_code == 403
    assert retrato() == antes


@pytest.mark.parametrize("caso", ["inexistente", "vinculo_de_administrador"])
def test_perfil_que_nao_existe(client, caso):
    """Artesão edita só o que é dele: só há perfil de artesão e de guia."""
    usuario = entrar_como(client, "adm_turismo")
    assert client.get(FILA).status_code == 200
    pk = 999999
    if caso == "vinculo_de_administrador":
        pk = vinculo_de(usuario, "turismo").pk
    antes = retrato()

    resposta = client.post(f"/painel/perfil/{pk}/", DEPOIS)

    assert resposta.status_code in (403, 404)
    assert retrato() == antes


def test_perfil_por_get_nao_cria_envio(client):
    """Aprovação antes de publicar: GET não envia nada."""
    vinculo = vinculo_de(entrar_como(client, "artesao"), "artesaos")
    perfil_de(vinculo, **ANTES)

    assert client.get(edicao(vinculo), DEPOIS).status_code == 200

    assert not modelo_envio().objects.exists()
    assert perfil_publicado(vinculo) == APROVADO_ANTES


def test_perfil_campo_a_mais_nao_passa(client):
    """Artesão edita só o que é dele: campo fora de CAMPOS_ENVIO é deixado fora."""
    outro = vinculo_de(personagem("outro_artesao"), "artesaos")
    vinculo = vinculo_de(entrar_como(client, "artesao"), "artesaos")
    perfil = perfil_de(vinculo, **ANTES)

    client.post(
        edicao(vinculo),
        {**DEPOIS, "vinculo": outro.pk, "situacao": "aprovado", "id": 999},
    )

    for envio in modelo_envio().objects.all():
        assert envio.situacao == "pendente"
        contato = {"telefone", "endereco", "publicar_endereco", "redes"}
        contato |= {"email_publico", "whatsapp", "cidade"}
        assert set(envio.dados) == set(DEPOIS) | contato
        assert envio.alvo == perfil
    perfil.refresh_from_db()
    assert perfil.vinculo == vinculo
    assert perfil_publicado(vinculo) == APROVADO_ANTES


def test_campos_de_envio_do_perfil():
    """Artesão edita só o que é dele (design: `CAMPOS_ENVIO` do perfil)."""
    from contas.models import Perfil

    contato = {"telefone", "endereco", "publicar_endereco", "redes"}
    contato |= {"email_publico", "whatsapp", "cidade"}
    proprios = {"nome_publico", "apresentacao", "foto"}
    assert set(Perfil.CAMPOS_ENVIO) == proprios | contato


@pytest.mark.parametrize("campo", ["vinculo", "vinculo_id", "id", "inexistente"])
def test_servico_recusa_campo_fora_de_campos_envio(campo):
    """Aprovação antes de publicar (design: outro campo é recusado)."""
    usuario = personagem("artesao")
    vinculo = vinculo_de(usuario, "artesaos")
    perfil = perfil_de(vinculo, **ANTES)
    enviar = servicos().enviar
    recusado = False

    try:
        enviar(usuario, perfil, vinculo.secao, {**DEPOIS, campo: 999})
    except Exception:  # o design não fixa a exceção
        recusado = True

    assert recusado
    assert not modelo_envio().objects.exists()
    assert perfil_publicado(vinculo) == APROVADO_ANTES


def test_aprovar_nao_aplica_campo_fora_de_campos_envio():
    """Aprovação antes de publicar: nem um envio adulterado muda outro campo."""
    outro = vinculo_de(personagem("outro_artesao"), "artesaos")
    usuario = personagem("artesao")
    envio = enviar_perfil(usuario)
    modelo_envio().objects.filter(pk=envio.pk).update(
        dados={**DEPOIS, "vinculo_id": outro.pk}
    )
    envio.refresh_from_db()
    aprovar, quem = servicos().aprovar, personagem("portal")

    with contextlib.suppress(Exception):
        aprovar(envio, quem)

    from contas.models import Perfil

    assert not Perfil.objects.filter(vinculo=outro).exclude(nome_publico="").exists()
    assert Perfil.objects.filter(vinculo=vinculo_de(usuario, "artesaos")).exists()


# Decisão.


@pytest.mark.parametrize("acao, situacao", DECISOES)
@pytest.mark.parametrize(
    "autor, slug, quem",
    [
        ("artesao", "artesaos", "portal"),
        ("artesao", "artesaos", "adm_artesaos"),
        ("guia", "turismo", "portal"),
        ("guia", "turismo", "adm_turismo"),
    ],
)
def test_decisao_por_quem_aprova(client, autor, slug, quem, acao, situacao):
    """ "Aprovado", "Recusado" e os dois administradores de "Quem aprova"."""
    usuario = personagem(autor)
    envio = enviar_perfil(usuario, slug)
    decisor = entrar_como(client, quem)

    resposta = client.post(decisao(envio, acao))

    assert resposta.status_code < 400
    envio.refresh_from_db()
    assert envio.situacao == situacao
    assert envio.decidido_por == decisor
    assert envio.decidido_em is not None
    esperado = PROPOSTO if acao == "aprovar" else APROVADO_ANTES
    assert perfil_publicado(vinculo_de(usuario, slug)) == esperado


NAO_DECIDEM = [
    ("artesao", "artesaos", "o_autor"),
    ("guia", "turismo", "o_autor"),
    ("artesao", "artesaos", "outro_artesao"),
    ("artesao", "artesaos", "guia"),
    ("artesao", "artesaos", "sem_papel"),
    ("artesao", "artesaos", "adm_turismo"),
    ("guia", "turismo", "adm_reflorestamento"),
    ("guia", "turismo", "adm_artesaos"),
]


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
@pytest.mark.parametrize("autor, slug, quem", NAO_DECIDEM)
def test_decisao_por_quem_nao_pode(client, autor, slug, quem, acao):
    """ "Autor tenta aprovar" e "Administrador de outra seção": pela tela."""
    usuario = personagem(autor)
    envio = enviar_perfil(usuario, slug)
    client.force_login(usuario if quem == "o_autor" else personagem(quem))
    antes = retrato()

    resposta = client.post(decisao(envio, acao))

    assert resposta.status_code == 403
    assert pendente(envio)
    assert retrato() == antes


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
@pytest.mark.parametrize("autor, slug, quem", NAO_DECIDEM)
def test_servico_decisao_por_quem_nao_pode(autor, slug, quem, acao):
    """ "Quem aprova": o serviço lança PermissionDenied."""
    usuario = personagem(autor)
    envio = enviar_perfil(usuario, slug)
    decisor = usuario if quem == "o_autor" else personagem(quem)
    decidir = getattr(servicos(), acao)

    with pytest.raises(PermissionDenied):
        decidir(envio, decisor)

    assert pendente(envio)
    assert perfil_publicado(vinculo_de(usuario, slug)) == APROVADO_ANTES


@pytest.mark.parametrize("acao, situacao", DECISOES)
def test_servico_decisao_por_quem_aprova(acao, situacao):
    """ "Aprovado" e "Recusado": pelo serviço."""
    usuario = personagem("artesao")
    envio = enviar_perfil(usuario)
    decisor = personagem("adm_artesaos")

    getattr(servicos(), acao)(envio, decisor)

    envio.refresh_from_db()
    assert envio.situacao == situacao
    assert envio.decidido_por == decisor
    esperado = PROPOSTO if acao == "aprovar" else APROVADO_ANTES
    assert perfil_publicado(vinculo_de(usuario, "artesaos")) == esperado


def test_servico_administrador_inativo_nao_aprova():
    """ "Quem aprova": usuário inativo não decide."""
    envio = enviar_perfil(personagem("artesao"))
    decisor = personagem("adm_artesaos", is_active=False)
    aprovar = servicos().aprovar

    with pytest.raises(PermissionDenied):
        aprovar(envio, decisor)

    assert pendente(envio)


def test_administrador_da_secao_aprova_o_proprio_envio(client):
    """ "Quem aprova" (design: quem administra a seção aprova até o próprio)."""
    usuario = personagem("guia")
    vincular(usuario, "administrador", "turismo")
    envio = enviar_perfil(usuario, "turismo")
    client.force_login(usuario)

    assert client.post(decisao(envio, "aprovar")).status_code < 400

    envio.refresh_from_db()
    assert envio.situacao == "aprovado"


@pytest.mark.parametrize("segunda", ["aprovar", "recusar"])
@pytest.mark.parametrize("primeira, situacao", DECISOES)
@pytest.mark.parametrize("por", ["tela", "servico", "objeto_antigo"])
def test_envio_ja_decidido_nao_muda(client, por, primeira, situacao, segunda):
    """ "Aprovado" e "Recusado" (design: um envio decidido não muda mais)."""
    usuario = personagem("artesao")
    envio = enviar_perfil(usuario)
    antigo = modelo_envio().objects.get(pk=envio.pk)
    getattr(servicos(), primeira)(envio, personagem("adm_artesaos"))
    envio.refresh_from_db()
    portal = personagem("portal")
    antes = retrato()

    if por == "tela":
        client.force_login(portal)
        assert client.post(decisao(envio, segunda)).status_code < 500
    else:
        # "objeto_antigo": lido antes da primeira decisão, como em dois
        # pedidos ao mesmo tempo. O design não fixa se há exceção.
        objeto = antigo if por == "objeto_antigo" else envio
        decidir = getattr(servicos(), segunda)
        with contextlib.suppress(Exception):
            decidir(objeto, portal)

    assert retrato() == antes
    envio.refresh_from_db()
    assert envio.situacao == situacao


@pytest.mark.parametrize("acao, _", DECISOES)
def test_envio_novo_depois_de_decidido(acao, _):
    """Aprovação antes de publicar (design: o decidido fica, o novo é outro)."""
    usuario = personagem("artesao")
    primeiro = enviar_perfil(usuario)
    getattr(servicos(), acao)(primeiro, personagem("adm_artesaos"))
    primeiro.refresh_from_db()
    valores = (primeiro.situacao, primeiro.dados, primeiro.decidido_em)
    vinculo = vinculo_de(usuario, "artesaos")

    novo = servicos().enviar(
        usuario,
        perfil_de(vinculo),
        vinculo.secao,
        {**DEPOIS, "apresentacao": "Outra"},
    )

    assert novo.pk != primeiro.pk
    assert novo.situacao == "pendente"
    primeiro.refresh_from_db()
    assert (primeiro.situacao, primeiro.dados, primeiro.decidido_em) == valores


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
def test_decisao_por_get_nao_altera_nada(client, acao):
    """ "Quem aprova": a decisão é só por POST."""
    envio = enviar_perfil(personagem("artesao"))
    entrar_como(client, "portal")
    antes = retrato()

    assert client.get(decisao(envio, acao)).status_code == 405
    assert retrato() == antes


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
def test_decisao_sem_token_csrf(acao):
    """ "Quem aprova": POST vindo de outro site é recusado."""
    envio = enviar_perfil(personagem("artesao"))
    cliente = Client(enforce_csrf_checks=True)
    cliente.force_login(personagem("portal"))

    assert cliente.post(decisao(envio, acao)).status_code == 403
    assert pendente(envio)


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
def test_decisao_de_envio_inexistente(client, acao):
    """ "Quem aprova": id que não existe."""
    entrar_como(client, "portal")
    assert client.get(FILA).status_code == 200

    assert client.post(f"/painel/aprovacoes/999999/{acao}/").status_code == 404


# Fila.


@pytest.mark.parametrize(
    "quem, secoes",
    [
        ("portal", {"artesaos", "turismo"}),
        ("adm_artesaos", {"artesaos"}),
        ("adm_turismo", {"turismo"}),
        ("adm_reflorestamento", set()),
    ],
)
def test_fila_mostra_so_as_secoes_que_administra(client, quem, secoes):
    """ "Quem aprova": a fila tem os pendentes das seções da pessoa."""
    envios = {
        "artesaos": enviar_perfil(personagem("artesao")),
        "turismo": enviar_perfil(personagem("guia"), "turismo"),
    }
    decidido = enviar_perfil(personagem("outro_artesao"))
    servicos().recusar(decidido, personagem("portal"))
    entrar_como(client, quem)

    resposta = client.get(FILA)

    assert resposta.status_code == 200
    pagina = resposta.content.decode()
    vistas = {s for s, e in envios.items() if decisao(e, "aprovar") in pagina}
    assert vistas == secoes
    assert decisao(decidido, "aprovar") not in pagina


@pytest.mark.parametrize(
    "quem", ["artesao", "guia", "sem_papel", "com_modelos_3d", "com_infografico"]
)
def test_fila_negada_a_quem_nao_administra(client, quem):
    """ "Autor tenta aprovar": a fila não abre para quem não administra."""
    entrar_como(client, quem)

    assert client.get(FILA).status_code == 403


def test_fila_abre_depois_de_retirado_o_papel_do_autor(client):
    """Cadastro de artesão e guia: tirar o papel não quebra a fila."""
    usuario = personagem("artesao")
    enviar_perfil(usuario)
    entrar_como(client, "portal")
    vinculo = vinculo_de(usuario, "artesaos")

    resposta = client.post(f"/painel/vinculos/{vinculo.pk}/remover/")

    assert resposta.status_code < 400
    assert client.get(FILA).status_code == 200


def test_remover_papel_recusa_o_envio_pendente(client):
    """Aprovação antes de publicar (design: papel removido recusa o pendente)."""
    pessoa, administrador = personagem("artesao_guia"), personagem("adm_artesaos")
    envio = enviar_perfil(pessoa, "artesaos")
    outro = enviar_perfil(pessoa, "turismo")
    client.force_login(administrador)

    client.post(f"/painel/vinculos/{vinculo_de(pessoa, 'artesaos').pk}/remover/")

    envio.refresh_from_db()
    outro.refresh_from_db()
    assert (envio.situacao, envio.decidido_por) == ("recusado", administrador)
    assert outro.situacao == "pendente"


@pytest.mark.parametrize(
    "nome, apresentacao, valido",
    [("", "texto", False), ("n" * 121, "", False), ("Nome", "t" * 2001, False)]
    + [("n" * 120, "", True), ("Nome", "t" * 2000, True)],
)
def test_perfil_limites(client, nome, apresentacao, valido):
    """Artesão edita só o que é dele (design: perfil válido)."""
    pessoa = personagem("artesao")
    client.force_login(pessoa)

    client.post(
        f"/painel/perfil/{vinculo_de(pessoa, 'artesaos').pk}/",
        {"nome_publico": nome, "apresentacao": apresentacao},
    )

    assert modelo_envio().objects.count() == int(valido)
