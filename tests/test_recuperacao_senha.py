"""Mudança add-recuperacao-acesso: requisito "Redefinir a senha de outra pessoa"."""

import html
import re
import secrets
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest
from conftest import (
    VARIAS_CONEXOES,
    caminho_do_redirecionamento,
    com_a_linha_presa,
    criar_pessoa,
    em_paralelo,
    pede_login,
    retrato,
    senha_nova,
    vincular,
)
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.signals import got_request_exception
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.views.debug import ExceptionReporter

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

PESSOAS = "/painel/pessoas/"
TROCA = "/painel/senha/"
AJUDA = "Pelo menos 8 caracteres, não só números."


ARTESAO, GUIA = ("artesao", "artesaos"), ("guia", "turismo")


def adm(slug):
    return ("administrador", slug)


# Quem redefine: nome -> (vínculos, outros campos).
AUTORES = {
    "portal": ((), {"portal": True}),
    "adm_artesaos": ((adm("artesaos"),), {}),
    "adm_turismo": ((adm("turismo"),), {}),
    "adm_das_duas": ((adm("artesaos"), adm("turismo")), {}),
    "adm_educacao": ((adm("educacao"),), {}),
    "adm_biblioteca": ((adm("biblioteca-3d"),), {}),
    "artesao_adm_do_turismo": ((ARTESAO, adm("turismo")), {}),
    "artesao": ((ARTESAO,), {}),
    "guia": ((GUIA,), {}),
    "sem_papel": ((), {}),
    "com_modelos_3d": ((), {"pode_modelos_3d": True}),
    "com_infografico": ((), {"pode_infografico": True}),
}

# De quem: nome -> (vínculos, outros campos).
ALVOS = {
    "artesao": ((ARTESAO,), {}),
    "guia": ((GUIA,), {}),
    "artesao_guia": ((ARTESAO, GUIA), {}),
    "sem_papel": ((), {}),
    "artesao_com_modelos": ((ARTESAO,), {"pode_modelos_3d": True}),
    "artesao_com_infografico": ((ARTESAO,), {"pode_infografico": True}),
    "guia_com_modelos": ((GUIA,), {"pode_modelos_3d": True}),
    "adm_artesaos": ((adm("artesaos"),), {}),
    "adm_turismo": ((adm("turismo"),), {}),
    "artesao_e_adm_da_secao": ((ARTESAO, adm("artesaos")), {}),
    "artesao_e_adm_de_outra": ((ARTESAO, adm("educacao")), {}),
    "artesao_do_portal": ((ARTESAO,), {"portal": True}),
    "portal": ((), {"portal": True}),
}

# O que cada autor alcança entre os alvos. Quem não está aqui não alcança ninguém.
ALCANCA = {
    "portal": set(ALVOS),
    "adm_artesaos": {"artesao"},
    "adm_turismo": {"guia"},
    "artesao_adm_do_turismo": {"guia"},
    "adm_das_duas": {"artesao", "guia", "artesao_guia"},
}


def nova_de(tabela, nome, **extra):
    vinculos, campos = tabela[nome]
    return criar_pessoa("pessoa", *vinculos, **campos, **extra)


def autor(nome="portal", **extra):
    return nova_de(AUTORES, nome, **extra)


def alvo(nome="artesao", **extra):
    return nova_de(ALVOS, nome, **extra)


def endereco(pessoa):
    return f"/painel/pessoas/{pessoa.pk}/senha/"


def logado(usuario, **extra):
    client = Client(**extra)
    client.force_login(usuario)
    return client


def registros():
    from registro.models import Registro

    return list(Registro.objects.order_by("pk").values())


def do_banco(pessoa):
    return get_user_model().objects.get(pk=pessoa.pk)


def atualizar(pessoa, **campos):
    """Muda o banco sem mexer no objeto que já foi carregado."""
    get_user_model().objects.filter(pk=pessoa.pk).update(**campos)


def redefinir(autor_, pessoa, senha):
    from contas import servicos

    servicos.redefinir_senha(autor_, pessoa, senha)


def entra(usuario, senha):
    client = Client()
    client.post("/entrar/", {"username": usuario.username, "password": senha})
    return client.session.get("_auth_user_id") == str(usuario.pk)


def texto(resposta):
    return html.unescape(resposta.content.decode())


def painel_aberto(client):
    return client.get("/painel/").status_code == 200


# Matriz de quem redefine a de quem, pela tela.


@pytest.mark.parametrize("quem", AUTORES)
@pytest.mark.parametrize("de_quem", ALVOS)
def test_matriz_pela_tela(quem, de_quem):
    """Redefinir a senha, "Administrador de seção redefine", "Pessoa com mais
    poder" e "Outros papéis" (design: `pode_redefinir_senha`, sem permissão 403)."""
    from contas import permissoes

    usuario, pessoa = autor(quem), alvo(de_quem)
    pode = de_quem in ALCANCA.get(quem, set())
    client = logado(usuario)
    antes, log = retrato(), registros()
    senha = senha_nova()

    assert permissoes.pode_redefinir_senha(usuario, pessoa) is pode
    assert client.get(endereco(pessoa)).status_code == (200 if pode else 403)
    assert retrato() == antes

    resposta = client.post(endereco(pessoa), {"senha": senha})

    if pode:
        assert caminho_do_redirecionamento(resposta) == PESSOAS
        assert do_banco(pessoa).check_password(senha)
        assert do_banco(pessoa).deve_trocar_senha
        assert len(registros()) == len(log) + 1
    else:
        assert resposta.status_code == 403
        assert retrato() == antes
        assert registros() == log


@pytest.mark.parametrize("quem", AUTORES)
def test_ninguem_redefine_a_propria(quem):
    """Redefinir a senha, "Outros papéis" (design: a própria é em /painel/senha/)."""
    from contas import permissoes

    usuario = autor(quem)
    client = logado(usuario)
    antes = retrato()

    assert permissoes.pode_redefinir_senha(usuario, usuario) is False
    assert client.get(endereco(usuario)).status_code == 403
    assert client.post(endereco(usuario), {"senha": senha_nova()}).status_code == 403
    assert retrato() == antes
    with pytest.raises(PermissionDenied):
        redefinir(usuario, usuario, senha_nova())
    assert retrato() == antes


def test_sem_login_vai_para_a_entrada(client):
    """Redefinir a senha, "Outros papéis": quem não entrou não redefine."""
    pessoa = alvo()
    antes = retrato()

    pede_login(client.get(endereco(pessoa)), endereco(pessoa))
    resposta = client.post(endereco(pessoa), {"senha": senha_nova()})

    pede_login(resposta, endereco(pessoa))
    assert retrato() == antes


def test_autor_com_senha_provisoria_so_troca_a_propria():
    """Redefinir a senha, "Administrador do portal redefine": senha provisória."""
    pessoa = alvo()
    client = logado(autor("portal", deve_trocar_senha=True))
    antes = retrato()

    for resposta in (
        client.get(endereco(pessoa)),
        client.post(endereco(pessoa), {"senha": senha_nova()}),
    ):
        assert caminho_do_redirecionamento(resposta) == TROCA
    assert retrato() == antes


def test_get_nao_redefine():
    """Redefinir a senha (design: tela; alterar nunca acontece por GET)."""
    pessoa = alvo()
    client = logado(autor())
    antes = retrato()

    resposta = client.get(endereco(pessoa), {"senha": senha_nova()})

    assert resposta.status_code == 200
    assert retrato() == antes
    assert registros() == []


def test_post_sem_csrf_e_recusado():
    """Redefinir a senha (design: tela): pedido forjado não redefine."""
    pessoa = alvo()
    usuario = autor()
    client = logado(usuario, enforce_csrf_checks=True)
    antes = retrato()

    assert client.get(endereco(pessoa)).status_code == 200
    resposta = client.post(endereco(pessoa), {"senha": senha_nova()})

    assert resposta.status_code == 403
    assert retrato() == antes


# Efeitos.


@pytest.mark.parametrize(
    "quem, de_quem", [("portal", "adm_turismo"), ("adm_artesaos", "artesao")]
)
def test_redefinir_troca_a_senha_e_obriga_a_trocar(quem, de_quem):
    """Redefinir a senha, "Administrador do portal redefine" e "Administrador de
    seção redefine": a antiga não vale, e com a provisória só se troca a senha."""
    antiga, provisoria, nova = senha_nova(), senha_nova(), senha_nova()
    pessoa = alvo(de_quem, senha=antiga)
    assert entra(pessoa, antiga)
    usuario = autor(quem)
    meu = logado(usuario)

    resposta = meu.post(endereco(pessoa), {"senha": provisoria})

    assert caminho_do_redirecionamento(resposta) == PESSOAS
    assert painel_aberto(meu)
    assert not entra(pessoa, antiga)
    assert entra(pessoa, provisoria)

    dela = Client()
    dela.post("/entrar/", {"username": pessoa.username, "password": provisoria})
    for destino in ("/painel/", PESSOAS, "/painel/aprovacoes/"):
        assert caminho_do_redirecionamento(dela.get(destino)) == TROCA
    troca = {"old_password": provisoria}
    troca.update(new_password1=nova, new_password2=nova)
    assert dela.post(TROCA, troca).status_code == 302
    assert painel_aberto(dela)
    assert not do_banco(pessoa).deve_trocar_senha


def test_redefinir_encerra_as_sessoes_abertas():
    """Redefinir a senha, "Administrador do portal redefine": sessões terminam."""
    pessoa, outra = alvo(), alvo()
    abertas = [logado(pessoa), logado(pessoa)]
    de_outra = logado(outra)
    assert all(painel_aberto(c) for c in (*abertas, de_outra))

    logado(autor()).post(endereco(pessoa), {"senha": senha_nova()})

    for client in abertas:
        assert caminho_do_redirecionamento(client.get("/painel/")) == "/entrar/"
    assert painel_aberto(de_outra)


def test_redefinir_grava_um_registro_sem_a_senha():
    """Redefinir a senha, "Administrador do portal redefine": o log mostra quem
    redefiniu e de quem (design: um registro, sem seção e sem a senha)."""
    usuario = autor("adm_artesaos", first_name="Autoria")
    pessoa = alvo()
    senha = senha_nova()
    client = logado(usuario)

    client.post(endereco(pessoa), {"senha": senha})

    (registro,) = registros()
    assert registro["autor_id"] == usuario.pk
    assert registro["acao"] == "alterou"
    assert registro["item"] == pessoa.username
    assert registro["detalhe"] == "senha redefinida"
    assert registro["secao_id"] is None
    pagina = texto(logado(autor()).get("/painel/registros/"))
    assert pessoa.username in pagina
    assert "senha redefinida" in pagina
    for segredo in (senha, do_banco(pessoa).password):
        assert segredo not in str(registro)
        assert segredo not in pagina


def test_mensagem_depois_de_redefinir():
    """Redefinir a senha (design: volta para a lista e manda entregar a senha
    somente à própria pessoa)."""
    pessoa = alvo()
    senha = senha_nova()

    resposta = logado(autor()).post(endereco(pessoa), {"senha": senha}, follow=True)

    pagina = texto(resposta)
    assert resposta.redirect_chain[-1][0] == PESSOAS
    assert "própria pessoa" in pagina
    assert senha not in pagina


def test_conta_desativada_continua_desativada():
    """Redefinir a senha (design: conta desativada)."""
    pessoa = alvo(is_active=False)
    senha = senha_nova()

    resposta = logado(autor("adm_artesaos")).post(endereco(pessoa), {"senha": senha})

    assert resposta.status_code == 302
    assert not do_banco(pessoa).is_active
    assert do_banco(pessoa).check_password(senha)
    assert not entra(pessoa, senha)


def test_senha_atual_e_aceita():
    """Redefinir a senha (design: não se confere se é igual à atual)."""
    senha = senha_nova()
    pessoa = alvo(senha=senha)

    resposta = logado(autor()).post(endereco(pessoa), {"senha": senha})

    assert resposta.status_code == 302
    assert do_banco(pessoa).deve_trocar_senha


def test_senha_e_guardada_como_digitada():
    """Redefinir a senha (design: mesmas regras do cadastro, sem cortar espaços)."""
    pessoa = alvo()
    senha = f"  {senha_nova()}  "

    logado(autor()).post(endereco(pessoa), {"senha": senha})

    assert do_banco(pessoa).check_password(senha)


def test_tela_tem_o_campo_e_a_ajuda_do_cadastro():
    """Redefinir a senha (design: campo `senha` com a ajuda do cadastro)."""
    pagina = texto(logado(autor()).get(endereco(alvo())))

    campo = re.search(r'<input[^>]*name="senha"[^>]*>', pagina)
    assert campo and 'type="password"' in campo.group(0)
    assert AJUDA in pagina


@pytest.mark.parametrize(
    "caso", ["vazia", "curta", "so_numeros", "comum", "usuario", "nome"]
)
def test_senha_fraca_e_recusada(caso):
    """Redefinir a senha (design: mesmas regras da senha provisória do cadastro)."""
    pessoa = alvo(first_name="Fulaninhadetal")
    senha = {
        "vazia": "",
        "curta": secrets.token_hex(3),
        "so_numeros": str(secrets.randbelow(10**12)).zfill(12),
        "comum": "pass" + "word",
        "usuario": pessoa.username,
        "nome": pessoa.first_name,
    }[caso]
    client = logado(autor())
    antes = retrato()

    resposta = client.post(endereco(pessoa), {"senha": senha})

    assert resposta.status_code == 200
    assert 'aria-invalid="true"' in texto(resposta)
    if senha:
        assert f'value="{senha}"' not in texto(resposta)
    assert retrato() == antes
    assert registros() == []


def quebrar_o_registro():
    """O banco passa a recusar o log. O fim do teste desfaz o gatilho."""
    from registro.models import Registro

    tabela = connection.ops.quote_name(Registro._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE FUNCTION falha_no_registro() RETURNS trigger LANGUAGE plpgsql "
            "AS $$ BEGIN RAISE EXCEPTION 'falha de teste'; END $$"
        )
        cursor.execute(
            f"CREATE TRIGGER falha_no_registro BEFORE INSERT ON {tabela} "
            "FOR EACH ROW EXECUTE FUNCTION falha_no_registro()"
        )


def test_falha_do_registro_desfaz_tudo():
    """Redefinir a senha (design: tudo na mesma transação), e a senha não aparece
    no relatório de erro."""
    from contas.models import TentativaErrada

    pessoa = alvo()
    Client().post("/entrar/", {"username": pessoa.username, "password": senha_nova()})
    dela = logado(pessoa)
    client = logado(autor(), raise_request_exception=False)
    senha = senha_nova()
    relatorios = []

    def relatar(sender, request, **kwargs):
        relatorio = ExceptionReporter(request, *sys.exc_info())
        relatorios.append(relatorio.get_traceback_text())
        relatorios.append(relatorio.get_traceback_html())

    quebrar_o_registro()
    antes = retrato()
    tentativas = list(TentativaErrada.objects.values())
    assert len(tentativas) == 1

    got_request_exception.connect(relatar)
    try:
        resposta = client.post(endereco(pessoa), {"senha": senha})
    finally:
        got_request_exception.disconnect(relatar)

    assert resposta.status_code == 500
    assert retrato() == antes
    assert list(TentativaErrada.objects.values()) == tentativas
    assert painel_aberto(dela)
    assert relatorios
    assert all(senha not in relatorio for relatorio in relatorios)


# Serviço: a permissão é conferida de novo no banco.


def perde_o_portal(usuario, pessoa):
    atualizar(usuario, is_superuser=False)


def autor_desativado(usuario, pessoa):
    atualizar(usuario, is_active=False)


def perde_o_papel(usuario, pessoa):
    usuario.vinculos.all().delete()


def alvo_ganha_modelos(usuario, pessoa):
    atualizar(pessoa, pode_modelos_3d=True)


def alvo_ganha_infografico(usuario, pessoa):
    atualizar(pessoa, pode_infografico=True)


def alvo_vira_do_portal(usuario, pessoa):
    atualizar(pessoa, is_superuser=True)


def alvo_vira_administrador(usuario, pessoa):
    vincular(pessoa, "administrador", "artesaos")


def alvo_ganha_outra_secao(usuario, pessoa):
    vincular(pessoa, "guia", "turismo")


def alvo_perde_o_papel(usuario, pessoa):
    pessoa.vinculos.all().delete()


@pytest.mark.parametrize(
    "quem, mudanca",
    [
        ("portal", perde_o_portal),
        ("portal", autor_desativado),
        ("adm_artesaos", autor_desativado),
        ("adm_artesaos", perde_o_papel),
        ("adm_artesaos", alvo_ganha_modelos),
        ("adm_artesaos", alvo_ganha_infografico),
        ("adm_artesaos", alvo_vira_do_portal),
        ("adm_artesaos", alvo_vira_administrador),
        ("adm_artesaos", alvo_ganha_outra_secao),
        ("adm_artesaos", alvo_perde_o_papel),
    ],
)
def test_servico_confere_de_novo_no_banco(quem, mudanca):
    """Redefinir a senha, "Pessoa com mais poder" (design: o serviço confere de
    novo no banco e lança `PermissionDenied`)."""
    from contas import permissoes

    usuario, pessoa = autor(quem), alvo()
    assert permissoes.pode_redefinir_senha(usuario, pessoa)
    mudanca(usuario, pessoa)
    antes = retrato()

    with pytest.raises(PermissionDenied):
        redefinir(usuario, pessoa, senha_nova())

    assert retrato() == antes
    assert registros() == []


def test_servico_redefine_sem_desfazer_o_que_mudou():
    """Redefinir a senha (design: conta desativada continua desativada), mesmo
    com a pessoa carregada antes da desativação."""
    usuario, pessoa = autor(), alvo(first_name="Antes")
    atualizar(pessoa, is_active=False, first_name="Depois")
    senha = senha_nova()

    redefinir(usuario, pessoa, senha)

    gravada = do_banco(pessoa)
    assert not gravada.is_active
    assert gravada.first_name == "Depois"
    assert gravada.deve_trocar_senha
    assert gravada.check_password(senha)


# Papel e permissão contra senha provisória, no serviço.


def recusado(acao):
    """O design não diz qual exceção o serviço usa: só que nada é gravado."""
    antes, log = retrato(), registros()
    try:
        acao()
    except Exception:
        pass
    else:
        pytest.fail("o serviço aceitou")
    assert retrato() == antes
    assert registros() == log


def test_dar_papel_de_administrador_confere_a_senha_provisoria():
    """Redefinir a senha (design: `dar_papel` confere no banco a regra "senha
    provisória não acumula poder")."""
    from contas import servicos

    quem, pessoa = autor(), alvo()
    redefinir(quem, do_banco(pessoa), senha_nova())
    assert pessoa.deve_trocar_senha is False  # objeto carregado antes

    recusado(lambda: servicos.dar_papel(pessoa, "administrador", "turismo", quem))

    # Papel de guia não é poder: continua podendo.
    servicos.dar_papel(pessoa, "guia", "turismo", quem)


def salvar(quem, pessoa, **campos):
    from contas import servicos

    valores = {"pode_modelos_3d": False, "pode_infografico": False, "is_active": True}
    servicos.salvar_permissoes(quem, pessoa, **{**valores, **campos})


@pytest.mark.parametrize("campo", ["pode_modelos_3d", "pode_infografico"])
def test_salvar_permissoes_confere_a_senha_provisoria(campo):
    """Redefinir a senha (design: `salvar_permissoes` confere no banco)."""
    quem, pessoa = autor(), alvo()
    atualizar(pessoa, deve_trocar_senha=True)

    recusado(lambda: salvar(quem, pessoa, **{campo: True}))


def test_salvar_permissoes_com_senha_provisoria_mantem_e_tira():
    """Redefinir a senha (design: não acumula poder novo; o que já tinha pode
    ficar ou sair, e a conta pode ser desativada)."""
    quem, pessoa = autor(), alvo("artesao_com_modelos")
    redefinir(quem, pessoa, senha_nova())
    pessoa = do_banco(pessoa)

    salvar(quem, pessoa, pode_modelos_3d=True, is_active=False)
    assert do_banco(pessoa).pode_modelos_3d
    assert not do_banco(pessoa).is_active

    recusado(lambda: salvar(quem, pessoa, pode_modelos_3d=True, pode_infografico=True))
    salvar(quem, pessoa)
    assert not do_banco(pessoa).pode_modelos_3d


@pytest.mark.parametrize("tela", ["papel", "permissoes"])
def test_recusa_do_servico_volta_no_formulario(monkeypatch, tela):
    """Redefinir a senha (design: se a regra falhar no serviço, a tela volta com o
    erro no formulário, sem gravar nada). A senha vira provisória depois de o
    formulário conferir."""
    from contas import servicos

    pessoa = alvo()
    client = logado(autor())
    nome = "dar_papel" if tela == "papel" else "salvar_permissoes"
    original = getattr(servicos, nome)

    def no_meio(*args, **kwargs):
        atualizar(pessoa, deve_trocar_senha=True)
        return original(*args, **kwargs)

    monkeypatch.setattr(servicos, nome, no_meio)
    antes = retrato()

    if tela == "papel":
        resposta = client.post(
            "/painel/pessoas/papel/",
            {"username": pessoa.username, "papel": "administrador", "secao": "turismo"},
        )
    else:
        resposta = client.post(
            f"/painel/pessoas/{pessoa.pk}/permissoes/",
            {"pode_modelos_3d": "on", "is_active": "on"},
        )

    assert resposta.status_code == 200
    assert "senha provisória" in texto(resposta)
    atualizar(pessoa, deve_trocar_senha=False)
    assert retrato() == antes
    assert registros() == []


# Trava na linha da pessoa, com outra conexão.


def alterar_pessoa(pessoa, coluna):
    def alterar(cursor):
        tabela = get_user_model()._meta.db_table
        cursor.execute(
            f"UPDATE {tabela} SET {coluna} = true WHERE id = %s", [pessoa.pk]
        )

    return alterar


@VARIAS_CONEXOES
def test_redefinir_trava_a_pessoa():
    """Redefinir a senha, "Pessoa com mais poder" (design: trava a pessoa e
    confere de novo), com a permissão dada ao mesmo tempo."""
    usuario, pessoa = autor("adm_artesaos"), alvo()
    senha = senha_nova()

    erro = com_a_linha_presa(
        alterar_pessoa(pessoa, "pode_modelos_3d"),
        lambda: redefinir(usuario, pessoa, senha),
    )

    assert isinstance(erro, PermissionDenied), repr(erro)
    assert not do_banco(pessoa).check_password(senha)
    assert registros() == []


@VARIAS_CONEXOES
@pytest.mark.parametrize("servico", ["dar_papel", "salvar_permissoes"])
def test_dar_poder_trava_a_pessoa(servico):
    """Redefinir a senha (design: `dar_papel` e `salvar_permissoes` travam a
    pessoa), com a senha redefinida ao mesmo tempo."""
    from contas import servicos

    quem, pessoa = autor(), alvo()

    def dar():
        if servico == "dar_papel":
            servicos.dar_papel(pessoa, "administrador", "turismo", quem)
        else:
            salvar(quem, pessoa, pode_infografico=True)

    erro = com_a_linha_presa(alterar_pessoa(pessoa, "deve_trocar_senha"), dar)

    assert erro is not None
    assert not do_banco(pessoa).pode_infografico
    assert not pessoa.vinculos.filter(papel="administrador").exists()
    assert registros() == []


@VARIAS_CONEXOES
def test_redefinir_e_promover_ao_mesmo_tempo():
    """Redefinir a senha, "Pessoa com mais poder": quem administra uma seção nunca
    fica sabendo a senha de quem passou a administrar."""
    from contas import servicos

    assert callable(servicos.redefinir_senha)

    portal, usuario = autor(), autor("adm_artesaos")

    for _ in range(5):
        pessoa = alvo()

        def fazer(passo, pessoa=pessoa):
            try:
                if passo == "redefinir":
                    redefinir(usuario, do_banco(pessoa), senha_nova())
                else:
                    servicos.dar_papel(pessoa, "administrador", "turismo", portal)
            except Exception:
                return None
            return passo

        feitos = em_paralelo(fazer, ["redefinir", "promover"], 2)

        assert len([f for f in feitos if f]) == 1, feitos


# Lista de pessoas.


class Links(HTMLParser):
    def __init__(self, pagina):
        super().__init__()
        self.botoes = {}
        self._aberto = None
        self.feed(pagina)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            caminho = urlsplit(dict(attrs).get("href") or "").path
            if re.fullmatch(r"/painel/pessoas/\d+/senha/", caminho):
                self._aberto = caminho
                self.botoes[caminho] = ""

    def handle_endtag(self, tag):
        if tag == "a":
            self._aberto = None

    def handle_data(self, dados):
        if self._aberto:
            self.botoes[self._aberto] += dados


@pytest.mark.parametrize(
    "quem",
    [
        "portal",
        "adm_artesaos",
        "adm_turismo",
        "adm_das_duas",
        "artesao_adm_do_turismo",
        "adm_educacao",
    ],
)
def test_botao_so_para_quem_pode(quem):
    """Redefinir a senha, "Pessoa com mais poder" (design: o botão aparece só
    para quem pode)."""
    from contas import permissoes

    pessoas = {nome: alvo(nome) for nome in ALVOS}
    usuario = autor(quem)

    resposta = logado(usuario).get(PESSOAS)

    botoes = Links(resposta.content.decode()).botoes
    esperados = {endereco(pessoas[nome]) for nome in ALCANCA.get(quem, set())}
    assert set(botoes) == esperados
    for nome, pessoa in pessoas.items():
        pode = nome in ALCANCA.get(quem, set())
        assert permissoes.pode_redefinir_senha(usuario, pessoa) is pode
    assert all("Redefinir senha" in rotulo for rotulo in botoes.values())


@pytest.mark.parametrize("quem", ["portal", "adm_artesaos", "adm_das_duas"])
def test_lista_nao_consulta_por_linha(quem):
    """Redefinir a senha (design: sem uma consulta por linha)."""
    client = logado(autor(quem))

    def consultas():
        with CaptureQueriesContext(connection) as capturadas:
            resposta = client.get(PESSOAS)
        return len(capturadas), Links(resposta.content.decode()).botoes

    for nome in ALVOS:
        alvo(nome)
    poucas, botoes = consultas()
    for _ in range(3):
        for nome in ALVOS:
            alvo(nome)
    muitas, mais_botoes = consultas()

    assert botoes and len(mais_botoes) > len(botoes)
    assert muitas == poucas


def test_troca_em_andamento_nao_desfaz_a_redefinicao():
    """Redefinir a senha, "Administrador do portal redefine": quem ainda usava a
    senha antiga não consegue gravar outra por cima da provisória."""
    from contas import servicos
    from contas.forms import TrocaDeSenha

    antiga, nova, provisoria = senha_nova(), senha_nova(), senha_nova()
    pessoa = alvo(senha=antiga)
    troca = TrocaDeSenha(
        pessoa,
        {"old_password": antiga, "new_password1": nova, "new_password2": nova},
    )
    assert troca.is_valid(), troca.errors
    servicos.redefinir_senha(autor(), do_banco(pessoa), provisoria)

    with pytest.raises(PermissionDenied):
        troca.save()

    depois = do_banco(pessoa)
    assert depois.check_password(provisoria)
    assert depois.deve_trocar_senha


def test_hash_atualizado_na_entrada_nao_desfaz_a_redefinicao(settings):
    """Redefinir a senha, "Administrador do portal redefine": o Django regrava o
    hash antigo quando a pessoa entra. Isso não pode apagar a provisória."""
    from contas import servicos

    antiga, provisoria = senha_nova(), senha_nova()
    pessoa = alvo(senha=antiga)
    entrando = do_banco(pessoa)
    servicos.redefinir_senha(autor(), do_banco(pessoa), provisoria)
    settings.PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
        *settings.PASSWORD_HASHERS,
    ]

    entrando.check_password(antiga)

    assert do_banco(pessoa).check_password(provisoria)


def test_hash_antigo_continua_sendo_atualizado(settings):
    """Entrada no painel: sem redefinição no meio, o hash novo é gravado."""
    senha = senha_nova()
    pessoa = alvo(senha=senha)
    settings.PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
        *settings.PASSWORD_HASHERS,
    ]

    assert pessoa.check_password(senha)

    assert do_banco(pessoa).password.startswith("pbkdf2_sha1$")
    assert do_banco(pessoa).check_password(senha)
