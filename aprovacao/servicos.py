"""Envio e decisão. A trava é sempre no alvo primeiro e no envio depois."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from contas import permissoes
from registro.servicos import registrar

from .models import Envio


class EnvioJaDecidido(Exception):
    """O envio não está mais pendente: já foi decidido ou substituído."""


class AlvoInexistente(Exception):
    """O registro que receberia o conteúdo foi apagado."""


def _conferir_campos(alvo, dados):
    """Só entram os campos que o modelo declara em `CAMPOS_ENVIO`."""
    fora = set(dados) - set(alvo.CAMPOS_ENVIO)
    if fora:
        raise ValueError(f"Campos que não aceitam envio: {', '.join(sorted(fora))}")
    for nome, valor in dados.items():
        alvo._meta.get_field(nome).clean(valor, alvo)


def _campos_que_mudam(alvo, dados):
    """Nomes dos campos, nunca os valores: o registro não guarda o conteúdo."""
    return ", ".join(
        str(alvo._meta.get_field(nome).verbose_name)
        for nome, valor in dados.items()
        if getattr(alvo, nome) != valor
    )


def _registrar_envio(quem, acao, envio, detalhe=""):
    registrar(
        quem, acao, envio.autor.get_username(), secao=envio.secao, detalhe=detalhe
    )


def _travar(modelo, pk):
    return modelo._default_manager.select_for_update().filter(pk=pk).first()


@transaction.atomic
def enviar(autor, alvo, secao, dados):
    """Põe o conteúdo na fila. Substitui o pendente do mesmo autor e alvo.

    O pendente antigo é apagado, e não editado: quem estava olhando a fila não
    aprova sem querer um texto que não viu.
    """
    _conferir_campos(alvo, dados)
    atual = _travar(type(alvo), alvo.pk)
    if atual is None:
        raise AlvoInexistente
    Envio.pendentes.do_alvo(alvo).filter(autor=autor).delete()
    envio = Envio.objects.create(autor=autor, secao=secao, alvo=alvo, dados=dict(dados))
    _registrar_envio(autor, "enviou", envio, _campos_que_mudam(atual, dados))
    return envio


def _travar_pendente(envio, quem):
    """Trava o envio e o alvo e confere, no banco, se ainda dá para decidir.

    O alvo volta como `None` se foi apagado: aí só dá para recusar.
    """
    atual = Envio.objects.select_related("secao", "tipo").filter(pk=envio.pk).first()
    if atual is None:
        raise EnvioJaDecidido
    if not permissoes.pode_aprovar(quem, atual.secao.slug):
        raise PermissionDenied
    alvo = _travar(atual.tipo.model_class(), atual.alvo_id)
    travado = (
        Envio.pendentes.select_for_update(of=("self",)).filter(pk=envio.pk).first()
    )
    if travado is None:
        raise EnvioJaDecidido
    return travado, alvo


def _decidir(envio, quem, situacao):
    envio.situacao = situacao
    envio.decidido_por = quem
    envio.decidido_em = timezone.now()
    envio.save(update_fields=["situacao", "decidido_por", "decidido_em"])


@transaction.atomic
def aprovar(envio, quem):
    travado, alvo = _travar_pendente(envio, quem)
    if alvo is None:
        raise EnvioJaDecidido
    _conferir_campos(alvo, travado.dados)
    mudam = _campos_que_mudam(alvo, travado.dados)
    for nome, valor in travado.dados.items():
        setattr(alvo, nome, valor)
    alvo.save(update_fields=list(travado.dados))
    _decidir(travado, quem, Envio.Situacao.APROVADO)
    _registrar_envio(quem, "aprovou", travado, mudam)


@transaction.atomic
def recusar(envio, quem):
    travado, _ = _travar_pendente(envio, quem)
    _decidir(travado, quem, Envio.Situacao.RECUSADO)
    _registrar_envio(quem, "recusou", travado)


@transaction.atomic
def recusar_pendentes(autor, secao, quem):
    """Usado quando o papel é retirado. Quem chama confere a permissão."""
    pendentes = list(Envio.pendentes.filter(autor=autor, secao=secao))
    for envio in pendentes:
        _travar(envio.tipo.model_class(), envio.alvo_id)
    for envio in Envio.pendentes.select_for_update().filter(
        pk__in=[e.pk for e in pendentes]
    ):
        _decidir(envio, quem, Envio.Situacao.RECUSADO)
        registrar(
            quem,
            "recusou",
            autor.get_username(),
            secao=secao,
            detalhe="o papel foi retirado",
        )


def pendentes_para(usuario):
    return Envio.pendentes.filter(secao__in=permissoes.secoes_administradas(usuario))
