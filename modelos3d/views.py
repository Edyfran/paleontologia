from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST, require_safe

from contas import permissoes
from contas.acesso import no_painel

from . import forms, servicos
from .models import Modelo

POR_PAGINA = 24


@require_safe
def lista(request):
    pagina = Paginator(Modelo.objects.all(), POR_PAGINA).get_page(
        request.GET.get("page")
    )
    return render(request, "modelos3d/lista.html", {"pagina": pagina})


def _tamanho(arquivo):
    try:
        return arquivo.size
    except FileNotFoundError:
        return None


@require_safe
def pagina(request, slug):
    modelo = get_object_or_404(Modelo, slug=slug)
    leve = reverse("modelos3d:leve", args=[slug])
    return render(
        request,
        "modelos3d/pagina.html",
        {
            "modelo": modelo,
            "leve": f"{leve}?v={modelo.versao_da_leve}",
            "tamanho": _tamanho(modelo.original),
        },
    )


def _stl(modelo, arquivo, anexo=False):
    """O caminho vem do banco, nunca do visitante."""
    if settings.NGINX_ENTREGA:
        # O Nginx acrescenta o nosniff e responde 404 se o arquivo sumiu.
        resposta = HttpResponse(content_type="model/stl")
        resposta["X-Accel-Redirect"] = f"/_enviados/{arquivo.name}"
        resposta["Content-Disposition"] = content_disposition_header(
            anexo, f"{modelo.slug}.stl"
        )
        return resposta
    try:
        conteudo = arquivo.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    resposta = FileResponse(
        conteudo,
        content_type="model/stl",
        as_attachment=anexo,
        filename=f"{modelo.slug}.stl",
    )
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta


@require_safe
def leve(request, slug):
    modelo = get_object_or_404(Modelo, slug=slug)
    resposta = _stl(modelo, modelo.leve)
    # O endereço com a versão atual nunca muda de conteúdo.
    if request.GET.get("v") == modelo.versao_da_leve:
        patch_cache_control(resposta, public=True, max_age=30 * 24 * 60 * 60)
    return resposta


@require_safe
def original(request, slug):
    modelo = get_object_or_404(Modelo, slug=slug)
    return _stl(modelo, modelo.original, anexo=True)


def _pode_cadastrar(request):
    if not permissoes.pode_cadastrar_modelo(request.user):
        raise PermissionDenied


@no_painel
def painel(request):
    _pode_cadastrar(request)
    return render(request, "modelos3d/painel.html", {"modelos": Modelo.objects.all()})


def _formulario(request, modelo=None):
    enviado = request.method == "POST"
    return forms.FormularioDeModelo(
        request.POST if enviado else None,
        request.FILES if enviado else None,
        modelo=modelo,
    )


def _tela(request, form, titulo, botao):
    return render(
        request,
        "modelos3d/formulario.html",
        {"form": form, "titulo": titulo, "botao": botao},
    )


@no_painel
def novo(request):
    _pode_cadastrar(request)
    form = _formulario(request)
    if form.is_valid():
        modelo = servicos.criar(
            request.user, form.campos_do_modelo(), **form.arquivos()
        )
        messages.success(request, f"Modelo {modelo.nome} publicado.")
        return redirect("modelos3d:painel")
    return _tela(request, form, "Novo modelo 3D", "Publicar")


@no_painel
def editar(request, pk):
    _pode_cadastrar(request)
    modelo = get_object_or_404(Modelo, pk=pk)
    form = _formulario(request, modelo)
    if form.is_valid():
        try:
            servicos.alterar(
                pk, request.user, form.campos_do_modelo(), **form.arquivos()
            )
        except Modelo.DoesNotExist:
            raise Http404 from None
        messages.success(request, "Modelo salvo.")
        return redirect("modelos3d:painel")
    return _tela(request, form, f"Editar {modelo.nome}", "Salvar")


@no_painel
@require_POST
def excluir(request, pk):
    _pode_cadastrar(request)
    try:
        modelo = servicos.excluir(pk, request.user)
    except Modelo.DoesNotExist:
        raise Http404 from None
    messages.success(request, f"Modelo {modelo.nome} excluído.")
    return redirect("modelos3d:painel")
