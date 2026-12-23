"""Bloqueio da entrada depois de senhas erradas.

A tentativa é gravada antes de conferir a senha e apagada se a senha estiver certa.
Toda leitura ou exclusão das tentativas de uma conta passa pela trava dessa conta.
"""

import ipaddress
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import TentativaErrada

JANELA = timedelta(minutes=15)
LIMITE_POR_ENDERECO = 5
LIMITE_POR_CONTA = 30
MENSAGEM = (
    "Muitas tentativas. Espere 15 minutos e tente de novo, "
    "ou fale com quem fez o seu cadastro."
)


def _conta(username):
    """O nome não é guardado: às vezes a pessoa digita a senha no campo dele."""
    return salted_hmac(
        "contas.bloqueio", username.lower(), algorithm="sha256"
    ).hexdigest()


def _endereco(request):
    # O Nginx do portal sempre regrava o X-Real-IP.
    for chave in ("HTTP_X_REAL_IP", "REMOTE_ADDR"):
        valor = request.META.get(chave, "")
        # O sufixo de zona do IPv6 ("%...") aceita texto de qualquer tamanho.
        if "%" in valor:
            continue
        try:
            endereco = ipaddress.ip_address(valor)
        except ValueError:
            continue
        if endereco.version == 4:
            return str(endereco)
        if endereco.ipv4_mapped:
            return str(endereco.ipv4_mapped)
        # Uma só conexão IPv6 tem uma rede /64 inteira: conta como um endereço.
        return str(ipaddress.ip_network((endereco, 64), strict=False))
    return ""


def _travar(conta):
    """Vale até o fim da transação."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [conta])


def reservar(request, username):
    """Conta a tentativa antes de conferir a senha. `None` se estiver bloqueada."""
    conta, endereco = _conta(username), _endereco(request)
    # `durable`: a reserva precisa estar confirmada antes de a senha ser conferida.
    with transaction.atomic(durable=True):
        _travar(conta)
        agora = timezone.now()
        limite = agora - JANELA
        # `skip_locked`: a limpeza pega as outras contas e não pode esperar por elas.
        velhas = TentativaErrada.objects.filter(quando__lte=limite)
        TentativaErrada.objects.filter(
            pk__in=velhas.select_for_update(skip_locked=True).values("pk")
        ).delete()
        recentes = TentativaErrada.objects.filter(conta=conta, quando__gt=limite)
        if (
            recentes.filter(endereco=endereco).count() >= LIMITE_POR_ENDERECO
            or recentes.count() >= LIMITE_POR_CONTA
        ):
            return None
        return TentativaErrada.objects.create(
            conta=conta, endereco=endereco, quando=agora
        )


@transaction.atomic
def acertou(tentativa):
    """Senha certa: apaga os erros desta conta neste endereço."""
    _travar(tentativa.conta)
    TentativaErrada.objects.filter(
        conta=tentativa.conta, endereco=tentativa.endereco
    ).delete()


@transaction.atomic
def destrancar(username):
    """Apaga os erros da conta, de todos os endereços."""
    conta = _conta(username)
    _travar(conta)
    TentativaErrada.objects.filter(conta=conta).delete()
