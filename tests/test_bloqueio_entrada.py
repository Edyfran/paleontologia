"""Mudança add-recuperacao-acesso: requisito "Bloqueio após senhas erradas".

O tempo passa recuando a data das tentativas gravadas.
"""

import hashlib
import html
import re
import secrets
import threading
import time
from datetime import timedelta

import pytest
from conftest import (
    VARIAS_CONEXOES,
    caminho_do_redirecionamento,
    em_paralelo,
    personagem,
    senha_nova,
)
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import MD5PasswordHasher
from django.db.models import F
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

BLOQUEIO = (
    "Muitas tentativas. Espere 15 minutos e tente de novo, "
    "ou fale com quem fez o seu cadastro."
)
ERRADA = "Usuário ou senha incorretos."
CASA, RUA = "203.0.113.10", "198.51.100.20"


def tentativas():
    from contas.models import TentativaErrada

    return TentativaErrada.objects.all()


def passar(**tempo):
    """Faz de conta que o tempo passou para o que já foi gravado."""
    tentativas().update(quando=F("quando") - timedelta(**tempo))


def conta(senha=None, **extra):
    senha = senha or senha_nova()
    return personagem("artesao", senha=senha, **extra), senha


def tentar(nome, senha, ip=None, **meta):
    """Um pedido de entrada, de um navegador novo. Devolve a resposta."""
    if ip is not None:
        meta["HTTP_X_REAL_IP"] = ip
    return Client().post("/entrar/", {"username": nome, "password": senha}, **meta)


def texto(resposta):
    return html.unescape(resposta.content.decode())


def entrou(resposta):
    if resposta.status_code != 302:
        return False
    assert caminho_do_redirecionamento(resposta).startswith("/painel/")
    return True


def errar(nome, vezes, ip=None, **meta):
    for _ in range(vezes):
        resposta = tentar(nome, senha_nova(), ip, **meta)
        assert resposta.status_code == 200
        assert ERRADA in texto(resposta)


def bloqueada(resposta):
    if resposta.status_code != 200:
        return False
    pagina = texto(resposta)
    formulario = re.search(r"<form\b.*?</form>", pagina, re.DOTALL).group(0)
    return BLOQUEIO in formulario


def redes(quantas):
    return [f"192.0.2.{n}" for n in range(1, quantas + 1)]


def trinta_erros(nome, faltando=0):
    """Até 5 erros por endereço, em endereços diferentes, somando 30 - faltando."""
    for numero, ip in enumerate(redes(6)):
        errar(nome, 5 - faltando if numero == 5 else 5, ip)


@pytest.fixture
def conferencias(monkeypatch):
    """Conta quantas vezes uma senha foi comparada com a gravada."""
    feitas = []
    trava = threading.Lock()
    original = MD5PasswordHasher.verify

    def contar(self, senha, gravada):
        with trava:
            feitas.append(1)
        return original(self, senha, gravada)

    monkeypatch.setattr(MD5PasswordHasher, "verify", contar)
    return feitas


# 5 erros por conta e endereço.


def test_sexta_tentativa_recusada_mesmo_com_a_senha_certa(client, conferencias):
    """Bloqueio após senhas erradas, cenário "Várias senhas erradas"."""
    pessoa, senha = conta()
    errar(pessoa.username, 5)
    assert len(conferencias) == 5

    resposta = client.post("/entrar/", {"username": pessoa.username, "password": senha})

    assert bloqueada(resposta)
    assert client.session.get("_auth_user_id") is None
    assert len(conferencias) == 5, "durante o bloqueio a senha não é conferida"


def test_quatro_erros_nao_bloqueiam():
    """Bloqueio após senhas erradas, "Várias senhas erradas": o limite é 5."""
    pessoa, senha = conta()
    errar(pessoa.username, 4)
    assert tentativas().count() == 4

    assert entrou(tentar(pessoa.username, senha))
    assert tentativas().count() == 0


def test_bloqueio_de_uma_conta_nao_pega_as_outras():
    """Bloqueio após senhas erradas: o bloqueio é por conta."""
    pessoa, senha = conta()
    outra, senha_da_outra = conta()
    errar(pessoa.username, 5)

    assert bloqueada(tentar(pessoa.username, senha))
    assert entrou(tentar(outra.username, senha_da_outra))


@pytest.mark.parametrize("antes, depois", [(14, False), (16, True)])
def test_fim_do_bloqueio(antes, depois):
    """Bloqueio após senhas erradas, cenário "Fim do bloqueio"."""
    pessoa, senha = conta()
    errar(pessoa.username, 5)
    assert bloqueada(tentar(pessoa.username, senha))

    passar(minutes=antes)

    assert entrou(tentar(pessoa.username, senha)) is depois


def test_erros_espalhados_em_mais_de_15_minutos_nao_bloqueiam():
    """Bloqueio após senhas erradas, "Várias senhas erradas": em menos de 15 min."""
    pessoa, senha = conta()
    errar(pessoa.username, 4)
    passar(minutes=16)
    errar(pessoa.username, 4)
    assert tentativas().count() == 4

    assert entrou(tentar(pessoa.username, senha))


def test_insistir_nao_prolonga_o_bloqueio():
    """Bloqueio após senhas erradas, "Fim do bloqueio" (design: a tentativa
    durante o bloqueio não conta)."""
    pessoa, senha = conta()
    errar(pessoa.username, 5)
    passar(minutes=14)
    for _ in range(8):
        assert bloqueada(tentar(pessoa.username, senha_nova()))
    assert tentativas().count() == 5

    passar(minutes=1, seconds=5)

    assert entrou(tentar(pessoa.username, senha))


def test_maiusculas_no_nome_somam_na_mesma_conta():
    """Bloqueio após senhas erradas (design: nome de usuário em minúsculas)."""
    pessoa, senha = conta()
    nome = pessoa.username
    for variante in (nome.upper(), nome.title(), nome.swapcase(), nome, nome.upper()):
        errar(variante, 1)

    assert bloqueada(tentar(nome, senha))
    assert bloqueada(tentar(nome.upper(), senha))


@pytest.mark.parametrize("falta", ["username", "password"])
def test_formulario_incompleto_nao_conta(client, falta):
    """Bloqueio após senhas erradas (design: formulário incompleto não conta)."""
    pessoa, senha = conta()
    errar(pessoa.username, 4)
    dados = {"username": pessoa.username, "password": senha_nova(), falta: ""}
    for _ in range(8):
        resposta = client.post("/entrar/", dados)
        assert resposta.status_code == 200
        assert BLOQUEIO not in texto(resposta)

    assert tentativas().count() == 4
    errar(pessoa.username, 1)
    assert bloqueada(tentar(pessoa.username, senha))


def test_conta_desativada_com_a_senha_certa_conta_como_erro():
    """Bloqueio após senhas erradas (design: conta desativada conta como erro)."""
    pessoa, senha = conta(is_active=False)
    for _ in range(5):
        resposta = tentar(pessoa.username, senha)
        assert ERRADA in texto(resposta)
    assert bloqueada(tentar(pessoa.username, senha))

    get_user_model().objects.filter(pk=pessoa.pk).update(is_active=True)

    assert bloqueada(tentar(pessoa.username, senha))


# Endereço de rede.


def test_dono_da_conta_em_outra_rede():
    """Bloqueio após senhas erradas, cenário "Dono da conta em outra rede"."""
    pessoa, senha = conta()
    errar(pessoa.username, 5, RUA)
    assert bloqueada(tentar(pessoa.username, senha, RUA))

    assert entrou(tentar(pessoa.username, senha, CASA))
    assert bloqueada(tentar(pessoa.username, senha, RUA)), "o outro continua"


def test_entrada_certa_zera_so_aquele_endereco():
    """Bloqueio após senhas erradas, "Dono da conta em outra rede" (design:
    entrada certa apaga os erros daquele endereço)."""
    pessoa, senha = conta()
    errar(pessoa.username, 4, CASA)
    errar(pessoa.username, 4, RUA)

    assert entrou(tentar(pessoa.username, senha, CASA))

    assert tentativas().count() == 4
    errar(pessoa.username, 4, CASA)
    assert entrou(tentar(pessoa.username, senha, CASA))
    errar(pessoa.username, 1, RUA)
    assert bloqueada(tentar(pessoa.username, senha, RUA))


@pytest.mark.parametrize(
    "primeiro, segundo",
    [("203.0.113.10", "203.0.113.11"), ("2001:db8:0:1::1", "2001:db8:0:2::1")],
)
def test_endereco_vem_do_x_real_ip(primeiro, segundo):
    """Bloqueio após senhas erradas, "Dono da conta em outra rede" (design:
    cabeçalho X-Real-IP, antes do REMOTE_ADDR)."""
    pessoa, senha = conta()
    errar(pessoa.username, 5, primeiro, REMOTE_ADDR="10.0.0.5")

    assert bloqueada(tentar(pessoa.username, senha, primeiro, REMOTE_ADDR="10.0.0.6"))
    assert entrou(tentar(pessoa.username, senha, segundo, REMOTE_ADDR="10.0.0.5"))


def test_sem_x_real_ip_vale_o_remote_addr():
    """Bloqueio após senhas erradas (design: REMOTE_ADDR se o cabeçalho faltar)."""
    pessoa, senha = conta()
    errar(pessoa.username, 5, REMOTE_ADDR="10.0.0.5")

    assert bloqueada(tentar(pessoa.username, senha, REMOTE_ADDR="10.0.0.5"))
    assert entrou(tentar(pessoa.username, senha, REMOTE_ADDR="10.0.0.6"))


def test_x_real_ip_invalido_cai_no_remote_addr():
    """Bloqueio após senhas erradas (design: valor inválido cai no REMOTE_ADDR)."""
    pessoa, senha = conta()
    invalidos = ["nao-e-endereco", "999.1.1.1", "", f"{CASA}, {RUA}", "a" * 5000]
    for valor in invalidos:
        errar(pessoa.username, 1, valor, REMOTE_ADDR="10.0.0.5")

    assert bloqueada(tentar(pessoa.username, senha, REMOTE_ADDR="10.0.0.5"))
    assert bloqueada(tentar(pessoa.username, senha, "outro", REMOTE_ADDR="10.0.0.5"))
    assert entrou(tentar(pessoa.username, senha, "outro", REMOTE_ADDR="10.0.0.6"))


def test_x_forwarded_for_nao_muda_o_endereco():
    """Bloqueio após senhas erradas (design: só X-Real-IP, que o Nginx regrava)."""
    pessoa, senha = conta()
    for ip in redes(5):
        errar(pessoa.username, 1, HTTP_X_FORWARDED_FOR=ip)

    resposta = tentar(pessoa.username, senha, HTTP_X_FORWARDED_FOR=RUA)

    assert bloqueada(resposta)


# 30 erros por conta.


def test_trinta_erros_bloqueiam_todos_os_enderecos():
    """Bloqueio após senhas erradas, cenário "Tentativas de muitos endereços"."""
    pessoa, senha = conta()
    outra, senha_da_outra = conta()
    trinta_erros(pessoa.username)

    assert bloqueada(tentar(pessoa.username, senha, CASA))
    assert bloqueada(tentar(pessoa.username.upper(), senha, RUA))
    assert entrou(tentar(outra.username, senha_da_outra, CASA))

    passar(minutes=16)
    assert entrou(tentar(pessoa.username, senha, CASA))


def test_vinte_e_nove_erros_ainda_deixam_entrar():
    """Bloqueio após senhas erradas, "Tentativas de muitos endereços": são 30."""
    pessoa, senha = conta()
    trinta_erros(pessoa.username, faltando=1)
    assert tentativas().count() == 29

    assert entrou(tentar(pessoa.username, senha, CASA))


def test_tentativas_bloqueadas_nao_somam_no_total():
    """Bloqueio após senhas erradas, "Dono da conta em outra rede" (design: durante
    o bloqueio a tentativa não conta)."""
    pessoa, senha = conta()
    errar(pessoa.username, 5, RUA)
    for _ in range(35):
        assert bloqueada(tentar(pessoa.username, senha_nova(), RUA))

    assert entrou(tentar(pessoa.username, senha, CASA))


# Conta que não existe.


def resposta_limpa(resposta, nome):
    pagina = texto(resposta).replace(nome, "NOME")
    pagina = re.sub(r'(name="csrfmiddlewaretoken" value=")[^"]*', r"\1", pagina)
    return resposta.status_code, pagina


def test_conta_que_nao_existe_responde_igual():
    """Bloqueio após senhas erradas, cenário "Conta que não existe"."""
    pessoa, _ = conta()
    inventado = f"pessoa-{secrets.token_hex(4)}"
    assert len(inventado) == len("pessoa-") + 8

    respostas = {
        nome: [resposta_limpa(tentar(nome, senha_nova()), nome) for _ in range(7)]
        for nome in (pessoa.username, inventado)
    }

    assert respostas[inventado] == respostas[pessoa.username]
    assert [BLOQUEIO in pagina for _, pagina in respostas[inventado]] == (
        [False] * 5 + [True] * 2
    )


def test_conta_que_nao_existe_tambem_tem_o_limite_total():
    """Bloqueio após senhas erradas, "Conta que não existe" e "Tentativas de
    muitos endereços"."""
    inventado = f"pessoa-{secrets.token_hex(4)}"
    trinta_erros(inventado)

    assert bloqueada(tentar(inventado, senha_nova(), CASA))


# O que fica no banco.


@pytest.mark.parametrize("digitado", ["existe", "nao-existe"])
def test_nome_digitado_nao_fica_legivel(digitado):
    """Bloqueio após senhas erradas (design: `conta` é um HMAC do nome, porque às
    vezes a senha é digitada no campo errado)."""
    nome = conta()[0].username if digitado == "existe" else senha_nova()

    errar(nome, 1)

    (linha,) = tentativas().values()
    gravado = " ".join(str(valor) for valor in linha.values()).lower()
    assert nome.lower() not in gravado
    for algoritmo in ("md5", "sha1", "sha256", "sha512"):
        resumo = hashlib.new(algoritmo, nome.lower().encode()).hexdigest()
        assert resumo[:24] not in gravado, "resumo sem chave não é HMAC"


@pytest.mark.parametrize("certa", [False, True])
def test_linhas_antigas_somem(certa):
    """Bloqueio após senhas erradas (design: linhas com mais de 15 minutos são
    apagadas a cada tentativa nova)."""
    errar(conta()[0].username, 3, RUA)
    errar(f"pessoa-{secrets.token_hex(4)}", 2, CASA)
    passar(minutes=16)
    pessoa, senha = conta()

    tentar(pessoa.username, senha if certa else senha_nova())

    assert tentativas().count() == (0 if certa else 1)


# Redefinir a senha destranca.


def test_redefinir_destranca_a_conta():
    """Bloqueio após senhas erradas e "Administrador do portal redefine" (design:
    redefinir apaga as tentativas da conta)."""
    pessoa, _ = conta()
    outra, senha_da_outra = conta()
    trinta_erros(pessoa.username)
    errar(outra.username, 5, CASA)
    assert bloqueada(tentar(pessoa.username, senha_nova(), CASA))
    portal = Client()
    portal.force_login(personagem("portal"))
    senha = senha_nova()

    resposta = portal.post(f"/painel/pessoas/{pessoa.pk}/senha/", {"senha": senha})

    assert resposta.status_code == 302
    assert tentativas().count() == 5
    assert entrou(tentar(pessoa.username, senha, redes(1)[0]))
    assert bloqueada(tentar(outra.username, senha_da_outra, CASA))


# Muitos pedidos ao mesmo tempo.


@pytest.fixture
def conferencias_lentas(conferencias, monkeypatch):
    """Cada comparação demora, para os pedidos se cruzarem."""
    contada = MD5PasswordHasher.verify

    def devagar(self, senha, gravada):
        time.sleep(0.05)
        return contada(self, senha, gravada)

    monkeypatch.setattr(MD5PasswordHasher, "verify", devagar)
    return conferencias


def ao_mesmo_tempo(nome, enderecos, trabalhadores):
    largada = threading.Barrier(trabalhadores, timeout=20)
    primeiros = threading.local()

    def pedir(ip):
        if not getattr(primeiros, "largou", False):
            primeiros.largou = True
            largada.wait()
        return tentar(nome, senha_nova(), ip)

    return em_paralelo(pedir, enderecos, trabalhadores)


@VARIAS_CONEXOES
def test_concorrencia_no_mesmo_endereco(conferencias_lentas):
    """Bloqueio após senhas erradas, "Várias senhas erradas" (design: reserva com
    trava por conta): muitos pedidos ao mesmo tempo não passam de 5."""
    pessoa, _ = conta()

    respostas = ao_mesmo_tempo(pessoa.username, [CASA] * 24, 12)

    assert [r.status_code for r in respostas] == [200] * 24
    assert len(conferencias_lentas) == 5
    assert sum(bloqueada(r) for r in respostas) == 19
    assert tentativas().count() == 5


@VARIAS_CONEXOES
def test_concorrencia_de_muitos_enderecos(conferencias_lentas):
    """Bloqueio após senhas erradas, "Tentativas de muitos endereços" (design: a
    trava é por conta): ao mesmo tempo, o total não passa de 30."""
    pessoa, _ = conta()

    respostas = ao_mesmo_tempo(pessoa.username, redes(48), 12)

    assert [r.status_code for r in respostas] == [200] * 48
    assert len(conferencias_lentas) == 30
    assert tentativas().count() == 30


@pytest.mark.parametrize(
    ("um", "outro", "iguais"),
    [
        ("2001:db8:1:1::1", "2001:db8:1:1:ffff::2", True),
        ("2001:db8:1:1::1", "2001:db8:1:2::1", False),
        ("::ffff:192.0.2.1", "192.0.2.1", True),
        ("192.0.2.1", "192.0.2.2", False),
    ],
)
def test_bloqueio_junta_a_rede_ipv6(rf, um, outro, iguais):
    """Bloqueio, "Dono da conta em outra rede" (design: IPv6 conta por rede /64,
    porque uma só conexão tem endereços à vontade)."""
    from contas import bloqueio
    from contas.models import TentativaErrada

    for endereco in (um, outro):
        bloqueio.reservar(rf.post("/entrar/", HTTP_X_REAL_IP=endereco), "alguem")

    distintos = TentativaErrada.objects.values("endereco").distinct().count()
    assert distintos == (1 if iguais else 2)
