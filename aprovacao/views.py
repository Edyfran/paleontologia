from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from contas import permissoes
from contas.acesso import no_painel

from . import servicos
from .models import Envio


def _comparacao(envio):
    """Campo a campo: o que está no ar e o que foi proposto."""
    alvo = envio.alvo
    linhas = []
    for campo in alvo.CAMPOS_ENVIO if alvo else ():
        atual = getattr(alvo, campo)
        if campo not in envio.dados and not atual:
            # Não foi enviado e não tem valor, como o endereço no perfil do guia.
            continue
        proposto = envio.dados.get(campo, atual)
        linha = {
            "rotulo": alvo._meta.get_field(campo).verbose_name,
            "atual": atual,
            "proposto": proposto,
            "mudou": atual != proposto,
        }
        mostrar = getattr(alvo, "mostrar_na_fila", None)
        if mostrar and (especial := mostrar(campo, atual)):
            linha["modelo"], linha["atual"] = especial
            linha["proposto"] = mostrar(campo, proposto)[1]
        linhas.append(linha)
    return linhas


@no_painel
def fila(request):
    if not permissoes.administra_alguma_secao(request.user):
        raise PermissionDenied
    envios = servicos.pendentes_para(request.user).select_related("autor", "secao")
    return render(
        request,
        "aprovacao/fila.html",
        {"itens": [(envio, _comparacao(envio)) for envio in envios]},
    )


def _decisao(request, pk, decidir, feito):
    envio = get_object_or_404(Envio, pk=pk)
    try:
        decidir(envio, request.user)
    except servicos.EnvioJaDecidido:
        messages.warning(request, "Este envio já tinha sido decidido ou substituído.")
    except (ValueError, ValidationError):
        messages.error(
            request, "Este envio tem um conteúdo inválido e não pode ser aprovado."
        )
    else:
        messages.success(request, feito)
    return redirect("aprovacao:fila")


@no_painel
@require_POST
def aprovar(request, pk):
    return _decisao(request, pk, servicos.aprovar, "Envio aprovado.")


@no_painel
@require_POST
def recusar(request, pk):
    return _decisao(
        request, pk, servicos.recusar, "Envio recusado. O site continua como estava."
    )
