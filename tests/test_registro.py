"""Mudança add-registro-atividades: o log de quem fez o quê e a tela de consulta.

Requisitos "Registro de quem fez o quê", "Quem vê o log", "Log sem edição" e
"Guarda por um ano". As ações do painel são feitas pela tela. Infográfico e
Dinotour ainda não têm tela e são registrados pelo serviço.
"""

import html
import io
import re
import secrets
import unicodedata
from datetime import UTC, datetime, timedelta

import pytest
from conftest import (
    ANTES,
    DEPOIS,
    SECOES,
    enviar_perfil,
    pede_login,
    perfil_de,
    personagem,
    retrato,
    secao,
    senha_nova,
    vincular,
    vinculo_de,
)
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.utils import timezone

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

TELA = "/painel/registros/"
NOVA = "/painel/pessoas/nova/"
PAPEL = "/painel/pessoas/papel/"
SENHA = "/painel/senha/"

SEM_PAPEL_DE_ADMINISTRADOR = [
    "artesao",
    "guia",
    "artesao_guia",
    "sem_papel",
    "com_modelos_3d",
    "com_infografico",
]


def modelo():
    from registro.models import Registro

    return Registro


def registrar(*args, **kwargs):
    from registro.servicos import registrar as servico

    return servico(*args, **kwargs)


def marca():
    """Texto de item que não se confunde com nada mais na página."""
    return f"item-{secrets.token_hex(6)}"


def autor(nome="portal", **extra):
    return personagem(nome, first_name="Autoria", last_name=nome, **extra)


def entrar_como(client, nome, **extra):
    usuario = autor(nome, **extra)
    client.force_login(usuario)
    return usuario


def ids():
    return set(modelo().objects.values_list("pk", flat=True))


def novos(antes):
    """Registros que surgiram depois do retrato de ids dado."""
    return list(modelo().objects.exclude(pk__in=antes).order_by("pk"))


def linhas_do_log():
    return list(modelo().objects.order_by("pk").values())


def simples(texto):
    """Minúsculas e sem acento."""
    decomposto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def tela(usuario=None, **parametros):
    """Texto da tela de registros, para a pessoa dada."""
    client = Client()
    client.force_login(usuario or personagem("portal"))
    resposta = client.get(TELA, parametros)
    assert resposta.status_code == 200, resposta.status_code
    return html.unescape(resposta.content.decode())


def ve_o_autor(pagina, usuario):
    return usuario.username in pagina or usuario.get_full_name() in pagina


def conferir(registro, quem, acao, contem, slug):
    """Um registro: autor, ação, item, seção, data e o que aparece na tela."""
    assert registro.autor == quem
    assert registro.acao == acao
    assert contem in registro.item
    if slug is None:
        assert registro.secao is None
    else:
        assert registro.secao.slug == slug
    assert abs(timezone.now() - registro.quando) < timedelta(minutes=5)

    pagina = tela()
    assert ve_o_autor(pagina, quem)
    assert acao in pagina.lower()
    assert registro.item in pagina
    assert registro.detalhe in pagina
    if slug is not None:
        assert secao(slug).nome in pagina


def papel_no_item(registro, usuario, papel):
    """O item traz o papel além do nome de usuário."""
    assert papel in simples(registro.item.replace(usuario.username, ""))


def cadastro(papel="artesao", slug="artesaos", **troca):
    return {
        "username": f"pessoa-{secrets.token_hex(4)}",
        "first_name": "Nome",
        "last_name": "Sobrenome",
        "senha": senha_nova(),
        "papel": papel,
        "secao": slug,
        **troca,
    }


def permissoes_de(usuario):
    return f"/painel/pessoas/{usuario.pk}/permissoes/"


def remover(vinculo):
    return f"/painel/vinculos/{vinculo.pk}/remover/"


def decisao(envio, acao):
    return f"/painel/aprovacoes/{envio.pk}/{acao}/"


def troca_de_senha(antiga, nova):
    return {"old_password": antiga, "new_password1": nova, "new_password2": nova}


def pessoa(nome="sem_papel", **extra):
    """Alvo das ações, com nome de usuário que não repete o nome de um papel."""
    usuario = personagem(nome, **extra)
    usuario.username = f"pessoa-{secrets.token_hex(4)}"
    usuario.save(update_fields=["username"])
    return usuario


def datar(registro, quando):
    modelo().objects.filter(pk=registro.pk).update(quando=quando)


# Registro de quem fez o quê: ações do painel.


@pytest.mark.parametrize(
    "quem, papel, slug",
    [
        ("portal", "artesao", "artesaos"),
        ("adm_turismo", "guia", "turismo"),
        ("portal", "administrador", "biblioteca-3d"),
    ],
)
def test_registro_cadastrar_pessoa(client, quem, papel, slug):
    """Registro de quem fez o quê (design: cadastrar gera um registro só)."""
    usuario = entrar_como(client, quem)
    dados = cadastro(papel, slug)
    antes = ids()

    assert client.post(NOVA, dados).status_code == 302

    (registro,) = novos(antes)
    conferir(registro, usuario, "criou", dados["username"], slug)
    criado = get_user_model().objects.get(username=dados["username"])
    papel_no_item(registro, criado, papel)


@pytest.mark.parametrize(
    "quem, papel, slug",
    [
        ("adm_artesaos", "artesao", "artesaos"),
        ("portal", "guia", "turismo"),
        ("portal", "administrador", "educacao"),
    ],
)
def test_registro_dar_outro_papel(client, quem, papel, slug):
    """Registro de quem fez o quê (design: dar outro papel)."""
    usuario = entrar_como(client, quem)
    alvo = pessoa()
    antes = ids()

    resposta = client.post(
        PAPEL, {"username": alvo.username, "papel": papel, "secao": slug}
    )

    assert resposta.status_code == 302
    (registro,) = novos(antes)
    conferir(registro, usuario, "criou", alvo.username, slug)
    papel_no_item(registro, alvo, papel)


@pytest.mark.parametrize(
    "quem, papel, slug",
    [
        ("adm_artesaos", "artesao", "artesaos"),
        ("portal", "guia", "turismo"),
        ("portal", "administrador", "dinotour"),
    ],
)
def test_registro_tirar_papel(client, quem, papel, slug):
    """Registro de quem fez o quê, "Exclusão" (design: tirar papel)."""
    usuario = entrar_como(client, quem)
    alvo = pessoa()
    vinculo = vincular(alvo, papel, slug)
    antes = ids()

    assert client.post(remover(vinculo)).status_code == 302

    (registro,) = novos(antes)
    conferir(registro, usuario, "excluiu", alvo.username, slug)
    papel_no_item(registro, alvo, papel)


def test_registro_envio_recusado_porque_o_papel_foi_tirado(client):
    """Registro de quem fez o quê (design: envio recusado com o papel tirado)."""
    usuario = entrar_como(client, "adm_artesaos")
    alvo = pessoa("artesao")
    enviar_perfil(alvo)
    antes = ids()

    client.post(remover(vinculo_de(alvo, "artesaos")))

    registros = {r.acao: r for r in novos(antes)}
    assert len(novos(antes)) == 2
    assert set(registros) == {"excluiu", "recusou"}
    for acao, registro in registros.items():
        conferir(registro, usuario, acao, alvo.username, "artesaos")


@pytest.mark.parametrize(
    "envio_de_formulario, termos, valor",
    [
        ({"is_active": "on", "pode_modelos_3d": "on"}, ["3d"], "sim"),
        ({"is_active": "on", "pode_infografico": "on"}, ["infografico"], "sim"),
        ({}, ["ativ|activ"], "nao"),
    ],
    ids=["modelos-3d", "infografico", "desativar"],
)
def test_registro_permissoes_e_conta_ativa(client, envio_de_formulario, termos, valor):
    """Registro de quem fez o quê (design: permissões e conta ativa, sim ou não)."""
    usuario = entrar_como(client, "portal")
    alvo = pessoa()
    antes = ids()

    assert client.post(permissoes_de(alvo), envio_de_formulario).status_code == 302

    (registro,) = novos(antes)
    conferir(registro, usuario, "alterou", alvo.username, None)
    detalhe = simples(registro.detalhe)
    for termo in termos:
        assert re.search(termo, detalhe), registro.detalhe
    assert re.search(rf"\b{valor}\b", detalhe), registro.detalhe


def test_registro_permissoes_duas_mudancas_um_registro(client):
    """Registro de quem fez o quê (design: o detalhe diz o que mudou)."""
    entrar_como(client, "portal")
    alvo = pessoa()
    antes = ids()

    client.post(permissoes_de(alvo), {"pode_infografico": "on"})

    (registro,) = novos(antes)
    detalhe = simples(registro.detalhe)
    assert "infografico" in detalhe
    assert re.search("ativ|activ", detalhe)
    assert re.search(r"\bsim\b", detalhe)
    assert re.search(r"\bnao\b", detalhe)
    assert "3d" not in detalhe


@pytest.mark.parametrize("provisoria", [False, True])
def test_registro_trocar_a_propria_senha(client, provisoria):
    """Registro de quem fez o quê (design: troca de senha)."""
    antiga, nova = senha_nova(), senha_nova()
    usuario = entrar_como(
        client, "adm_turismo", senha=antiga, deve_trocar_senha=provisoria
    )
    antes = ids()

    resposta = client.post(SENHA, troca_de_senha(antiga, nova))

    assert resposta.status_code == 302
    (registro,) = novos(antes)
    conferir(registro, usuario, "alterou", usuario.username, None)


@pytest.mark.parametrize("nome, slug", [("artesao", "artesaos"), ("guia", "turismo")])
def test_registro_enviar_perfil(client, nome, slug):
    """Registro de quem fez o quê (design: enviar perfil)."""
    usuario = entrar_como(client, nome)
    vinculo = vinculo_de(usuario, slug)
    antes = ids()

    assert client.post(f"/painel/perfil/{vinculo.pk}/", DEPOIS).status_code == 302

    (registro,) = novos(antes)
    conferir(registro, usuario, "enviou", usuario.username, slug)


@pytest.mark.parametrize(
    "quem, nome, slug",
    [
        ("adm_turismo", "guia", "turismo"),
        ("portal", "artesao", "artesaos"),
    ],
)
@pytest.mark.parametrize(
    "acao, feito", [("aprovar", "aprovou"), ("recusar", "recusou")]
)
def test_registro_aprovacao(client, quem, nome, slug, acao, feito):
    """Registro de quem fez o quê, cenário "Aprovação": quem, o quê e quando."""
    dono = pessoa(nome)
    envio = enviar_perfil(dono, slug)
    usuario = entrar_como(client, quem)
    antes = ids()

    assert client.post(decisao(envio, acao)).status_code == 302

    (registro,) = novos(antes)
    conferir(registro, usuario, feito, dono.username, slug)


def test_registro_recusa_de_envio_sem_alvo(client):
    """Registro de quem fez o quê, "Aprovação" (recusa com o cadastro apagado)."""
    dono = pessoa("artesao")
    envio = enviar_perfil(dono)
    envio.alvo.delete()
    usuario = entrar_como(client, "adm_artesaos")
    antes = ids()

    client.post(decisao(envio, "recusar"))

    (registro,) = novos(antes)
    conferir(registro, usuario, "recusou", dono.username, "artesaos")


# Infográfico e Dinotour, pelo serviço.


def test_registro_alteracao_fora_das_aprovacoes():
    """Registro de quem fez o quê, cenário "Alteração fora das aprovações"."""
    usuario = autor("com_infografico")
    item = "Número de pegadas catalogadas"
    antes = ids()

    registro = registrar(usuario, "alterou", item)

    assert novos(antes) == [registro]
    conferir(registro, usuario, "alterou", item, None)
    assert registro.detalhe == ""


def test_registro_exclusao_de_sitio():
    """Registro de quem fez o quê, cenário "Exclusão" (serviço)."""
    usuario = autor("portal")
    antes = ids()

    registro = registrar(
        usuario, "excluiu", "Sítio de exemplo", secao=secao("dinotour")
    )

    assert novos(antes) == [registro]
    conferir(registro, usuario, "excluiu", "Sítio de exemplo", "dinotour")


@pytest.mark.parametrize(
    "acao",
    ["criou", "alterou", "excluiu", "publicou", "enviou", "aprovou", "recusou"],
)
def test_registro_servico_grava_cada_acao(acao):
    """Registro de quem fez o quê (design: ações e serviço `registrar`)."""
    usuario = autor()
    item = marca()

    registro = registrar(
        usuario, acao, item, secao=secao("turismo"), detalhe="campo: nome"
    )

    assert acao in modelo().Acao.values
    conferir(modelo().objects.get(pk=registro.pk), usuario, acao, item, "turismo")


def test_registro_continua_depois_da_exclusao(client):
    """Registro de quem fez o quê, "Exclusão": o registro continua no log."""
    usuario = entrar_como(client, "portal")
    dados = cadastro()
    client.post(NOVA, dados)
    criado = get_user_model().objects.get(username=dados["username"])
    client.post(remover(vinculo_de(criado, "artesaos")))
    antes = linhas_do_log()

    criado.delete()

    assert linhas_do_log() == antes
    assert [r["acao"] for r in antes] == ["criou", "excluiu"]
    assert all(dados["username"] in r["item"] for r in antes)
    assert all(r["autor_id"] == usuario.pk for r in antes)
    assert dados["username"] in tela(usuario)


def test_registro_autor_nao_pode_ser_apagado():
    """Registro de quem fez o quê (design: `autor` é PROTECT)."""
    from django.db.models import ProtectedError

    usuario = autor("sem_papel")
    registrar(usuario, "alterou", marca())

    with pytest.raises(ProtectedError):
        usuario.delete()

    assert modelo().objects.count() == 1


@pytest.mark.parametrize("tamanho", [256, 5000])
def test_registro_texto_longo_e_cortado(tamanho):
    """Registro de quem fez o quê (design: texto maior que o limite é cortado)."""
    registro = registrar(autor(), "criou", "a" * tamanho, detalhe="b" * tamanho)

    registro = modelo().objects.get(pk=registro.pk)
    assert len(registro.item) <= 255
    assert len(registro.detalhe) <= 255
    assert registro.item.startswith("a" * 250)
    assert registro.detalhe.startswith("b" * 250)


# Senha e conteúdo nunca entram no registro.


def sem_vestigio(*segredos):
    gravado = " ".join(f"{r['item']} {r['detalhe']}" for r in modelo().objects.values())
    pagina = tela()
    for segredo in segredos:
        assert segredo not in gravado
        assert segredo not in pagina


def test_registro_sem_a_senha_do_cadastro(client):
    """Registro de quem fez o quê (design: a senha nunca entra no registro)."""
    entrar_como(client, "portal")
    dados = cadastro()

    client.post(NOVA, dados)

    criado = get_user_model().objects.get(username=dados["username"])
    assert modelo().objects.count() == 1
    sem_vestigio(dados["senha"], criado.password)


def test_registro_sem_as_senhas_da_troca(client):
    """Registro de quem fez o quê (design: a senha nunca entra no registro)."""
    antiga, nova = senha_nova(), senha_nova()
    usuario = entrar_como(client, "sem_papel", senha=antiga)
    hash_antigo = usuario.password

    client.post(SENHA, troca_de_senha(antiga, nova))

    usuario.refresh_from_db()
    assert modelo().objects.count() == 1
    sem_vestigio(antiga, nova, hash_antigo, usuario.password)


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
def test_registro_sem_o_texto_do_conteudo(client, acao):
    """Registro de quem fez o quê (design: o texto enviado nunca entra)."""
    usuario = entrar_como(client, "artesao")
    vinculo = vinculo_de(usuario, "artesaos")
    perfil_de(vinculo, **ANTES)
    client.post(f"/painel/perfil/{vinculo.pk}/", DEPOIS)
    from aprovacao.models import Envio

    client.force_login(personagem("portal"))
    client.post(decisao(Envio.objects.get(), acao))

    assert modelo().objects.count() == 2
    sem_vestigio(*ANTES.values(), *DEPOIS.values())


# Se o registro falhar, a ação não acontece.


def quebrar_o_registro(quando="true"):
    """O banco passa a recusar a gravação. O fim do teste desfaz o gatilho."""
    tabela = connection.ops.quote_name(modelo()._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE FUNCTION falha_no_registro() RETURNS trigger LANGUAGE plpgsql "
            "AS $$ BEGIN RAISE EXCEPTION 'falha de teste'; END $$"
        )
        cursor.execute(
            f"CREATE TRIGGER falha_no_registro BEFORE INSERT ON {tabela} "
            f"FOR EACH ROW WHEN ({quando}) EXECUTE FUNCTION falha_no_registro()"
        )


def preparar_acao(nome):
    """Devolve (quem age, endereço, dados) de uma ação que daria certo."""
    if nome == "cadastrar":
        return autor(), NOVA, cadastro()
    if nome == "outro_papel":
        alvo = pessoa()
        dados = {"username": alvo.username, "papel": "guia", "secao": "turismo"}
        return autor(), PAPEL, dados
    if nome in ("tirar_papel", "tirar_papel_com_envio"):
        alvo = pessoa("artesao")
        if nome == "tirar_papel_com_envio":
            enviar_perfil(alvo)
        return autor(), remover(vinculo_de(alvo, "artesaos")), {}
    if nome == "permissoes":
        return autor(), permissoes_de(pessoa()), {"pode_modelos_3d": "on"}
    if nome == "senha":
        antiga = senha_nova()
        quem = autor("sem_papel", senha=antiga)
        return quem, SENHA, troca_de_senha(antiga, senha_nova())
    if nome in ("primeiro_envio", "enviar", "enviar_de_novo"):
        quem = autor("artesao")
        vinculo = vinculo_de(quem, "artesaos")
        if nome != "primeiro_envio":
            perfil_de(vinculo, **ANTES)
        if nome == "enviar_de_novo":
            enviar_perfil(quem)
        novo = {**DEPOIS, "apresentacao": "Outra versão"}
        return quem, f"/painel/perfil/{vinculo.pk}/", novo
    envio = enviar_perfil(pessoa("artesao"))
    return autor("adm_artesaos"), decisao(envio, nome), {}


@pytest.mark.parametrize(
    "nome",
    [
        "cadastrar",
        "outro_papel",
        "tirar_papel",
        "tirar_papel_com_envio",
        "permissoes",
        "senha",
        "primeiro_envio",
        "enviar",
        "enviar_de_novo",
        "aprovar",
        "recusar",
    ],
)
def test_registro_falhou_a_acao_nao_acontece(nome):
    """Registro de quem fez o quê (design: ação e registro na mesma transação)."""
    quem, endereco, dados = preparar_acao(nome)
    client = Client(raise_request_exception=False)
    client.force_login(quem)
    quebrar_o_registro()
    antes, log = retrato(), linhas_do_log()

    client.post(endereco, dados)

    assert retrato() == antes
    assert linhas_do_log() == log


def test_registro_da_recusa_falhou_o_papel_fica():
    """Registro de quem fez o quê (design: mesma transação, recusa do envio)."""
    quem, endereco, dados = preparar_acao("tirar_papel_com_envio")
    client = Client(raise_request_exception=False)
    client.force_login(quem)
    quebrar_o_registro("NEW.acao = 'recusou'")
    antes, log = retrato(), linhas_do_log()

    client.post(endereco, dados)

    assert retrato() == antes
    assert linhas_do_log() == log


# O que não gera registro.


@pytest.mark.parametrize(
    "nome, acao",
    [
        ("guia", "cadastrar"),
        ("adm_turismo", "cadastrar"),
        ("adm_artesaos", "outro_papel"),
        ("adm_turismo", "tirar_papel"),
        ("adm_turismo", "permissoes"),
        ("outro_artesao", "enviar"),
        ("adm_turismo", "aprovar"),
        ("artesao", "recusar"),
    ],
)
def test_registro_acao_recusada_nao_entra(client, nome, acao):
    """Registro de quem fez o quê (design: ação recusada não gera registro)."""
    _, endereco, dados = preparar_acao(acao)
    entrar_como(client, nome)
    antes, log = retrato(), ids()

    assert client.post(endereco, dados).status_code == 403

    assert retrato() == antes
    assert novos(log) == []


@pytest.mark.parametrize(
    "acao, troca",
    [
        ("cadastrar", {"first_name": ""}),
        ("cadastrar", {"senha": "1"}),
        ("outro_papel", {"username": "ninguem-com-este-nome"}),
        ("senha", {"new_password2": ""}),
        ("senha", {"old_password": ""}),
        ("enviar", {"nome_publico": ""}),
    ],
)
def test_registro_formulario_invalido_nao_entra(client, acao, troca):
    """Registro de quem fez o quê (design: o que não muda nada não entra)."""
    quem, endereco, dados = preparar_acao(acao)
    client.force_login(quem)
    antes, log = retrato(), ids()

    assert client.post(endereco, {**dados, **troca}).status_code == 200

    assert retrato() == antes
    assert novos(log) == []


@pytest.mark.parametrize(
    "campos",
    [{}, {"pode_modelos_3d": True, "pode_infografico": True}],
    ids=["sem-permissoes", "com-permissoes"],
)
def test_registro_salvar_sem_mudar_nao_entra(client, campos):
    """Registro de quem fez o quê (design: salvar sem mexer em nada)."""
    entrar_como(client, "portal")
    alvo = pessoa()
    get_user_model().objects.filter(pk=alvo.pk).update(**campos)
    dados = {"is_active": "on", **{campo: "on" for campo in campos}}
    log = ids()

    assert client.post(permissoes_de(alvo), dados).status_code == 302

    assert novos(log) == []


def test_registro_segunda_decisao_nao_entra(client):
    """Registro de quem fez o quê (design: o que não muda nada não entra)."""
    envio = enviar_perfil(pessoa("artesao"))
    entrar_como(client, "adm_artesaos")
    client.post(decisao(envio, "aprovar"))
    log = ids()

    client.post(decisao(envio, "aprovar"))
    client.post(decisao(envio, "recusar"))

    assert novos(log) == []


def test_registro_abrir_telas_entrar_e_sair_nao_entram(client):
    """Registro de quem fez o quê (design: só ações; entradas não são registradas)."""
    senha = senha_nova()
    usuario = autor(senha=senha)
    envio = enviar_perfil(pessoa("artesao"))
    log = ids()

    client.post("/entrar/", {"username": usuario.username, "password": senha})
    for endereco in (NOVA, PAPEL, SENHA, permissoes_de(envio.autor), TELA):
        assert client.get(endereco).status_code == 200
    assert client.get(decisao(envio, "aprovar")).status_code == 405
    client.post("/sair/")

    assert novos(log) == []


# Quem vê o log.


def um_registro_por_secao():
    """Um item por seção e um sem seção (chave None)."""
    quem = autor()
    itens = {None: marca(), **{slug: marca() for slug in SECOES}}
    for slug, item in itens.items():
        registrar(quem, "alterou", item, secao=slug and secao(slug))
    return itens


def vistos(pagina, itens):
    return {slug for slug, item in itens.items() if item in pagina}


def test_quem_ve_administrador_do_portal():
    """Quem vê o log, cenário "Administrador do portal"."""
    itens = um_registro_por_secao()

    assert vistos(tela(), itens) == set(itens)


@pytest.mark.parametrize("slug", SECOES)
def test_quem_ve_administrador_de_secao(slug):
    """Quem vê o log, "Administrador de seção": só a própria, nem os sem seção."""
    itens = um_registro_por_secao()

    assert vistos(tela(personagem(f"adm_{slug}")), itens) == {slug}


def test_quem_ve_administrador_de_duas_secoes():
    """Quem vê o log, "Administrador de seção": quem tem duas vê as duas."""
    itens = um_registro_por_secao()
    usuario = personagem("adm_turismo")
    vincular(usuario, "administrador", "dinotour")

    assert vistos(tela(usuario), itens) == {"turismo", "dinotour"}


def test_quem_ve_administrador_que_tambem_e_artesao():
    """Quem vê o log, "Administrador de seção": o outro papel não abre a seção."""
    itens = um_registro_por_secao()
    usuario = personagem("adm_turismo")
    vincular(usuario, "artesao", "artesaos")

    assert vistos(tela(usuario), itens) == {"turismo"}


def test_quem_ve_registro_de_acao_feita_pela_tela(client):
    """Quem vê o log, "Administrador de seção": ações reais de cada seção."""
    entrar_como(client, "portal")
    guia, artesao = cadastro("guia", "turismo"), cadastro()
    client.post(NOVA, guia)
    client.post(NOVA, artesao)

    pagina = tela(personagem("adm_turismo"))

    assert guia["username"] in pagina
    assert artesao["username"] not in pagina


@pytest.mark.parametrize("nome", SEM_PAPEL_DE_ADMINISTRADOR)
def test_quem_ve_outros_papeis_sao_negados(client, nome):
    """Quem vê o log, cenário "Artesão" (e os demais que não administram)."""
    itens = um_registro_por_secao()
    entrar_como(client, nome)

    resposta = client.get(TELA)

    assert resposta.status_code == 403
    assert vistos(resposta.content.decode(), itens) == set()


def test_quem_ve_sem_login(client):
    """Quem vê o log (design: sem login vai para /entrar/)."""
    pede_login(client.get(TELA), TELA)


@pytest.mark.parametrize("nome", ["portal", "adm_turismo", "adm_biblioteca-3d"])
def test_quem_ve_tem_o_link_no_menu(client, nome):
    """Quem vê o log (design: link "Registros" no menu)."""
    entrar_como(client, nome)

    menu = menu_de(client)

    assert f'href="{TELA}"' in menu
    assert "Registros" in menu


@pytest.mark.parametrize("nome", SEM_PAPEL_DE_ADMINISTRADOR)
def test_quem_nao_ve_nao_tem_o_link(client, nome):
    """Quem vê o log, "Artesão" (design: link só para quem pode ver)."""
    entrar_como(client, nome)

    # Sem esta linha, o teste passaria antes de o link existir.
    assert f'href="{TELA}"' in menu_de(admin_logado())
    assert TELA not in client.get("/painel/").content.decode()


def admin_logado():
    client = Client()
    client.force_login(personagem("portal"))
    return client


def menu_de(client):
    pagina = client.get("/painel/").content.decode()
    return re.search(r"<nav\b.*?</nav>", pagina, re.DOTALL).group(0)


# Tela: ordem, páginas, horário e escape.


def test_tela_mais_novos_primeiro():
    """Quem vê o log (design: os mais novos primeiro)."""
    quem = autor()
    agora = timezone.now()
    itens = {}
    # Gravados fora de ordem: quem manda é a data, e não a ordem de gravação.
    for dias in (2, 3, 1):
        itens[dias] = marca()
        datar(registrar(quem, "criou", itens[dias]), agora - timedelta(days=dias))

    pagina = tela()

    posicoes = [pagina.index(itens[dias]) for dias in (1, 2, 3)]
    assert posicoes == sorted(posicoes)


def muitos(quantos, slug=None):
    """Itens do mais novo para o mais antigo."""
    quem = autor()
    agora = timezone.now()
    itens = []
    for numero in range(quantos):
        itens.append(marca())
        registro = registrar(quem, "criou", itens[-1], secao=slug and secao(slug))
        datar(registro, agora - timedelta(minutes=numero + 1))
    return itens


def presentes(pagina, itens):
    return [item for item in itens if item in pagina]


def test_tela_cinquenta_por_pagina():
    """Quem vê o log (design: 50 por página, com ?page=)."""
    itens = muitos(101)

    assert presentes(tela(), itens) == itens[:50]
    assert presentes(tela(page=2), itens) == itens[50:100]
    assert presentes(tela(page=3), itens) == itens[100:]


@pytest.mark.parametrize("numero", ["4", "999999", "0", "-1"])
def test_tela_pagina_fora_do_intervalo_mostra_a_ultima(numero):
    """Quem vê o log (design: página fora do intervalo mostra a última)."""
    itens = muitos(101)

    assert presentes(tela(page=numero), itens) == itens[100:]


@pytest.mark.parametrize("numero", ["abc", "", "1.5"])
def test_tela_pagina_que_nao_e_numero_nao_quebra(numero):
    """Quem vê o log (design: página inválida)."""
    muitos(2)

    tela(page=numero)


def test_tela_filtra_a_secao_antes_de_paginar():
    """Quem vê o log, "Administrador de seção": os de fora não ocupam página."""
    (do_turismo,) = muitos(1, "turismo")
    datar(modelo().objects.get(), timezone.now() - timedelta(days=30))
    outros = muitos(60, "artesaos")

    pagina = tela(personagem("adm_turismo"))

    assert do_turismo in pagina
    assert presentes(pagina, outros) == []


def test_tela_hora_de_fortaleza():
    """Registro de quem fez o quê, "Aprovação": quando, no horário de Fortaleza."""
    registro = registrar(autor(), "criou", "Item datado")
    datar(registro, datetime(2026, 3, 15, 2, 30, tzinfo=UTC))

    pagina = tela()

    assert "23:30" in pagina
    assert "02:30" not in pagina
    assert re.search(r"14/03/(20)?26|14 de [Mm]ar\w* de 2026", pagina)


def test_tela_escapa_o_html(client):
    """Quem vê o log (design: o item é texto)."""
    item, detalhe = "<script>alert(1)</script>", "<img src=x onerror=alert(2)>"
    registrar(autor(), "criou", item, detalhe=detalhe)
    entrar_como(client, "portal")

    pagina = client.get(TELA).content.decode()

    assert item not in pagina
    assert detalhe not in pagina
    assert html.escape(item) in pagina
    assert html.escape(detalhe) in pagina


# Log sem edição.


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_log_sem_edicao_tentativa_de_apagar(client, metodo):
    """Log sem edição, cenário "Tentativa de apagar"."""
    usuario = entrar_como(client, "portal")
    registro = registrar(usuario, "criou", marca())
    antes = linhas_do_log()

    for endereco in (TELA, f"{TELA}?id={registro.pk}"):
        assert getattr(client, metodo)(endereco).status_code == 405

    assert linhas_do_log() == antes


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_log_sem_edicao_nao_ha_outro_endereco(client, metodo):
    """Log sem edição, "Tentativa de apagar": endereços de um registro."""
    usuario = entrar_como(client, "portal")
    registro = registrar(usuario, "criou", marca())
    antes = linhas_do_log()

    for sufixo in ("", "apagar/", "excluir/", "editar/", "alterar/"):
        endereco = f"{TELA}{registro.pk}/{sufixo}"
        assert getattr(client, metodo)(endereco).status_code in (404, 405)

    assert linhas_do_log() == antes


def test_log_sem_edicao_get_nao_apaga(client):
    """Log sem edição, "Tentativa de apagar": parâmetros no GET não mudam nada."""
    usuario = entrar_como(client, "portal")
    registro = registrar(usuario, "criou", marca())
    antes = linhas_do_log()

    resposta = client.get(TELA, {"apagar": registro.pk, "excluir": registro.pk})

    assert resposta.status_code == 200
    assert linhas_do_log() == antes


# Guarda por um ano.


def registro_com_idade(dias):
    registro = registrar(autor("sem_papel"), "criou", marca())
    datar(registro, timezone.now() - timedelta(days=dias))
    return registro.pk


def apagar_antigos():
    saida = io.StringIO()
    call_command("apagar_registros_antigos", stdout=saida)
    return saida.getvalue()


def test_guarda_registro_com_menos_de_um_ano():
    """Guarda por um ano, cenário "Registro com menos de um ano"."""
    ficam = {registro_com_idade(dias) for dias in (0, 334, 364)}
    for _ in range(3):
        registro_com_idade(366)
    registro_com_idade(800)

    saida = apagar_antigos()

    assert ids() == ficam
    assert re.search(r"\b4\b", saida), saida


def test_guarda_sem_nada_antigo_nao_apaga():
    """Guarda por um ano, "Registro com menos de um ano": onze meses."""
    ficam = {registro_com_idade(334)}

    saida = apagar_antigos()

    assert ids() == ficam
    assert re.search(r"\b0\b", saida), saida
