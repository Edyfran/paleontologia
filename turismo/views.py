from django.contrib import messages
from django.core.exceptions import BadRequest, PermissionDenied, ValidationError
from django.db.models import Prefetch
from django.db.models.functions import Lower
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from aprovacao import servicos as aprovacao
from config.comum import avisar_escondidos, entregar, pagina, sem_copia_velha
from contas import permissoes
from contas.acesso import no_painel
from contas.models import FotoDePerfil, Perfil
from dinotour import coordenadas

from . import forms, servicos
from .models import GuiaDoRoteiro, Local, Roteiro

POR_PAGINA = 24


def _pagina(request, itens):
    return pagina(request, itens, POR_PAGINA)


# Telas públicas. As consultas carregam só o que a tela mostra: as coordenadas
# ficam de fora, menos na página do local que não as oculta.


@require_safe
@sem_copia_velha
def locais(request):
    tipo = request.GET.get("tipo")
    todos = Local.objects.only("nome", "slug", "tipo")
    if tipo in Local.Tipo.values:
        todos = todos.filter(tipo=tipo)
    else:
        tipo = ""
    return render(
        request,
        "turismo/locais.html",
        {
            "pagina": _pagina(request, todos),
            "tipo": tipo,
            "tipos": Local.Tipo.choices,
            "consulta": f"tipo={tipo}&" if tipo else "",
        },
    )


@require_safe
@sem_copia_velha
def local(request, slug):
    achado = get_object_or_404(
        Local.objects.select_related("sitio").only(
            "nome", "slug", "tipo", "descricao", "sitio__slug"
        ),
        slug=slug,
    )
    contexto = {
        "local": achado,
        **coordenadas.para_a_pagina(coordenadas.locais_a_mostra(), achado.pk),
    }
    return render(request, "turismo/local.html", contexto)


def _publicados():
    return Roteiro.objects.exclude(nome="")


def _guias_no_site():
    """Perfis aprovados de quem tem o papel de guia e a conta ativa."""
    return (
        Perfil.objects.filter(
            vinculo__papel="guia",
            vinculo__secao__slug=permissoes.SECAO_TURISMO,
            vinculo__usuario__is_active=True,
            nome_publico__gt="",
        )
        .only("nome_publico", "apresentacao", "telefone", "redes", "foto", "vinculo_id")
        .order_by(Lower("nome_publico"), "pk")
    )


@require_safe
@sem_copia_velha
def roteiros(request):
    return render(
        request,
        "turismo/roteiros.html",
        {"pagina": _pagina(request, _publicados())},
    )


@require_safe
@sem_copia_velha
def roteiro(request, slug):
    achado = get_object_or_404(_publicados(), slug=slug)
    por_pk = Local.objects.only("nome", "slug", "tipo").in_bulk(
        [p["local"] for p in achado.pontos]
    )
    return render(
        request,
        "turismo/roteiro.html",
        {
            "roteiro": achado,
            "pontos": [
                (por_pk.get(p["local"]), float(p["km"]), p["fazer"])
                for p in achado.pontos
            ],
            "guias": _guias_no_site().filter(vinculo__roteiros_feitos__roteiro=achado),
        },
    )


@require_safe
@sem_copia_velha
def guias(request):
    feitos = (
        GuiaDoRoteiro.objects.exclude(roteiro__nome="")
        .select_related("roteiro")
        .only("vinculo_id", "roteiro__nome", "roteiro__slug")
        .order_by(Lower("roteiro__nome"), "roteiro_id")
    )
    perfis = _guias_no_site().prefetch_related(
        Prefetch("vinculo__roteiros_feitos", queryset=feitos)
    )
    return render(request, "turismo/guias.html", {"pagina": _pagina(request, perfis)})


@require_safe
@sem_copia_velha
def foto_do_guia(request, pk):
    """Só a foto aprovada de um guia que está no site."""
    foto = get_object_or_404(
        FotoDePerfil, pk=pk, perfil__in=_guias_no_site().filter(foto=str(pk))
    )
    return entregar(foto.arquivo, "image/jpeg")


# Painel: locais.


def _pode_cadastrar_local(request):
    if not permissoes.pode_cadastrar_local(request.user):
        raise PermissionDenied


@no_painel
def painel_locais(request):
    _pode_cadastrar_local(request)
    todos = Local.objects.only("nome", "slug", "tipo", "ocultar_coordenadas")
    return render(request, "turismo/painel_locais.html", {"locais": todos})


def _tela_de_local(request, form, titulo, local=None):
    # A opção do local está desligada, mas o sítio dele esconde as coordenadas.
    oculto_pelo_sitio = bool(
        local
        and local.sitio_id
        and not local.ocultar_coordenadas
        and coordenadas.sitio_oculto(local.sitio_id)
    )
    return render(
        request,
        "turismo/formulario_local.html",
        {"form": form, "titulo": titulo, "oculto_pelo_sitio": oculto_pelo_sitio},
    )


SITIO_EXCLUIDO = "O sítio escolhido acabou de ser excluído. Escolha outro ou Nenhum."


@no_painel
def novo_local(request):
    _pode_cadastrar_local(request)
    form = forms.FormularioDeLocal(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            criado = servicos.criar_local(request.user, form.campos_do_local())
        except servicos.SitioExcluido:
            form.add_error("sitio", SITIO_EXCLUIDO)
        else:
            messages.success(request, f"Local {criado.nome} publicado.")
            return redirect("turismo:painel_locais")
    return _tela_de_local(request, form, "Novo local")


@no_painel
def editar_local(request, pk):
    _pode_cadastrar_local(request)
    achado = get_object_or_404(Local, pk=pk)
    form = forms.FormularioDeLocal(
        request.POST if request.method == "POST" else None, local=achado
    )
    if form.is_valid():
        try:
            escondidos = servicos.alterar_local(
                pk,
                request.user,
                form.campos_do_local(),
                form.cleaned_data["versao"],
            )
        except Local.DoesNotExist:
            raise Http404 from None
        except servicos.SitioExcluido:
            form.add_error("sitio", SITIO_EXCLUIDO)
        except servicos.LocalMudou:
            form.add_error(
                None,
                "Outra pessoa mudou este local depois que você abriu o formulário. "
                "Recarregue a página e tente de novo. Nada foi gravado.",
            )
        else:
            messages.success(request, "Local salvo.")
            avisar_escondidos(request, escondidos)
            return redirect("turismo:painel_locais")
    return _tela_de_local(request, form, f"Editar {achado.nome}", achado)


@no_painel
@require_POST
def excluir_local(request, pk):
    _pode_cadastrar_local(request)
    try:
        nome, escondidos = servicos.excluir_local(pk, request.user)
    except Local.DoesNotExist:
        raise Http404 from None
    except servicos.LocalEmUso as erro:
        if erro.roteiros:
            onde = f"Roteiros publicados: {', '.join(erro.roteiros)}."
        else:
            onde = "Há um roteiro esperando aprovação que passa por ele."
        messages.error(
            request, f"Este local não pode ser excluído porque está em uso. {onde}"
        )
    else:
        messages.success(request, f"Local {nome} excluído.")
        avisar_escondidos(request, escondidos)
    return redirect("turismo:painel_locais")


# Painel: roteiros.


def _guia(request):
    vinculo = permissoes.vinculo_de_guia(request.user)
    if vinculo is None:
        raise PermissionDenied
    return vinculo


def _administra_turismo(usuario):
    return permissoes.administra_secao(usuario, permissoes.SECAO_TURISMO)


@no_painel
def painel_roteiros(request):
    vinculo = permissoes.vinculo_de_guia(request.user)
    administra = _administra_turismo(request.user)
    if not (vinculo or administra):
        raise PermissionDenied
    contexto = {"vinculo": vinculo, "administra": administra}
    if vinculo:
        meus = list(vinculo.roteiros.all())
        contexto |= {
            "meus": servicos.com_situacao(meus),
            "publicados": _publicados().only("nome", "slug"),
            "faco": set(vinculo.roteiros_feitos.values_list("roteiro_id", flat=True)),
            "sem_perfil": not Perfil.objects.filter(
                vinculo=vinculo, nome_publico__gt=""
            ).exists(),
        }
    if administra:
        contexto["todos"] = servicos.com_situacao(list(Roteiro.objects.all()))
    return render(request, "turismo/painel_roteiros.html", contexto)


def _retirado(request):
    messages.error(
        request, "O roteiro ou o seu papel de guia foi retirado. Nada foi enviado."
    )
    return redirect("contas:painel")


def _formulario_de_roteiro(request, vinculo, roteiro=None):
    conteudo, pendente = {"nome": "", "descricao": "", "pontos": []}, None
    if roteiro:
        conteudo, pendente = servicos.conteudo_em_edicao(roteiro, request.user)
    locais = list(Local.objects.values_list("pk", "nome"))
    foco, aviso = None, ""
    if request.method == "POST":
        linhas = forms.linhas_do_post(request.POST)
        acao = request.POST.get("acao", "")
        if forms.e_mudanca_de_linhas(acao):
            # Só devolve o formulário: nada é gravado nem conferido.
            linhas, foco, aviso = forms.mudar_linhas(linhas, acao)
            form = forms.FormularioDeRoteiro(
                locais,
                linhas,
                initial={c: request.POST.get(c, "") for c in ("nome", "descricao")},
            )
        else:
            form = forms.FormularioDeRoteiro(locais, linhas, request.POST)
    else:
        form = forms.FormularioDeRoteiro(
            locais,
            forms.linhas_do_conteudo(conteudo["pontos"]),
            initial={c: conteudo[c] for c in ("nome", "descricao")},
        )

    if form.is_valid():
        try:
            if roteiro:
                servicos.editar_roteiro(roteiro, request.user, form.conteudo())
            else:
                servicos.criar_roteiro(vinculo, request.user, form.conteudo())
        except ValidationError as erro:
            form.add_error(None, erro.messages)
        except (servicos.PapelRetirado, aprovacao.AlvoInexistente):
            return _retirado(request)
        else:
            messages.success(
                request,
                "Enviado para aprovação. Nada muda no site antes de aprovarem.",
            )
            return redirect("turismo:painel_roteiros")
    return render(
        request,
        "turismo/formulario_roteiro.html",
        {
            "form": form,
            "roteiro": roteiro,
            "pendente": pendente,
            "foco": foco,
            "aviso": aviso,
            "sem_locais": not locais,
        },
    )


@no_painel
def novo_roteiro(request):
    return _formulario_de_roteiro(request, _guia(request))


@no_painel
def editar_roteiro(request, pk):
    vinculo = _guia(request)
    achado = get_object_or_404(Roteiro, pk=pk)
    if achado.criador_id != vinculo.pk:
        raise PermissionDenied
    return _formulario_de_roteiro(request, vinculo, achado)


@no_painel
@require_POST
def marcar_roteiro(request, pk):
    vinculo = _guia(request)
    faz = request.POST.get("faz")
    if faz not in ("0", "1"):
        raise BadRequest("Diga se faz ou não.")
    try:
        servicos.marcar(pk, vinculo, request.user, faz == "1")
    except Roteiro.DoesNotExist:
        raise Http404 from None
    except servicos.PapelRetirado:
        return _retirado(request)
    messages.success(request, "Marcação salva.")
    return redirect("turismo:painel_roteiros")


@no_painel
@require_POST
def excluir_roteiro(request, pk):
    if not _administra_turismo(request.user):
        raise PermissionDenied
    try:
        nome = servicos.excluir_roteiro(pk, request.user)
    except Roteiro.DoesNotExist:
        raise Http404 from None
    messages.success(request, f"Roteiro {nome} excluído.")
    return redirect("turismo:painel_roteiros")
