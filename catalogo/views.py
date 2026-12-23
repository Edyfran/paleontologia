from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from aprovacao import servicos as aprovacao
from contas import permissoes
from contas.acesso import no_painel
from contas.models import Perfil, Vinculo

from . import forms, servicos
from .models import Arquivo, Categoria, Portfolio


def _administra_artesaos(usuario):
    if not permissoes.administra_secao(usuario, servicos.SECAO):
        raise PermissionDenied


@no_painel
def categorias(request):
    _administra_artesaos(request.user)
    return render(
        request, "catalogo/categorias.html", {"categorias": Categoria.objects.all()}
    )


def _formulario_de_categoria(request, form, titulo, botao):
    return render(
        request,
        "catalogo/categoria.html",
        {"form": form, "titulo": titulo, "botao": botao},
    )


@no_painel
def nova_categoria(request):
    _administra_artesaos(request.user)
    form = forms.NomeDaCategoria(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            categoria = servicos.criar_categoria(
                form.cleaned_data["nome"], request.user
            )
        except servicos.NomeRepetido:
            form.add_error("nome", "Este nome acabou de ser usado.")
        else:
            messages.success(request, f"Categoria {categoria.nome} criada.")
            return redirect("catalogo:categorias")
    return _formulario_de_categoria(request, form, "Nova categoria", "Criar")


@no_painel
def renomear_categoria(request, pk):
    _administra_artesaos(request.user)
    categoria = get_object_or_404(Categoria, pk=pk)
    form = forms.NomeDaCategoria(
        request.POST if request.method == "POST" else None,
        initial={"nome": categoria.nome},
        categoria=categoria,
    )
    if form.is_valid():
        try:
            servicos.renomear_categoria(
                categoria, form.cleaned_data["nome"], request.user
            )
        except servicos.NomeRepetido:
            form.add_error("nome", "Este nome acabou de ser usado.")
        else:
            messages.success(request, "Categoria salva.")
            return redirect("catalogo:categorias")
    return _formulario_de_categoria(
        request, form, f"Renomear {categoria.nome}", "Salvar"
    )


def _vinculo_proprio(request, pk):
    vinculo = get_object_or_404(Vinculo.objects.select_related("usuario"), pk=pk)
    if vinculo.usuario_id != request.user.pk or vinculo.papel != Vinculo.Papel.ARTESAO:
        raise PermissionDenied
    return vinculo


def _endereco(vinculo, categoria):
    return (
        f"{reverse('catalogo:portfolio', args=[vinculo.pk])}?categoria={categoria.slug}"
    )


def _retirado(request):
    messages.error(request, "Este papel foi retirado. Nada foi gravado.")
    return redirect("contas:painel")


@no_painel
def portfolio(request, pk):
    vinculo = _vinculo_proprio(request, pk)
    portfolios = list(
        vinculo.portfolios.select_related("categoria").order_by("categoria__nome")
    )
    slug = request.GET.get("categoria")
    if slug is None:
        escolhido = portfolios[0] if portfolios else None
    else:
        escolhido = next((p for p in portfolios if p.categoria.slug == slug), None)
    if escolhido is None and (slug is not None or request.method == "POST"):
        raise Http404
    contexto = {
        "vinculo": vinculo,
        "perfil": Perfil.objects.filter(vinculo=vinculo).first(),
        "portfolios": portfolios,
        "portfolio": escolhido,
    }
    if escolhido is None:
        return render(request, "catalogo/portfolio.html", contexto)

    conteudo, pendente = servicos.conteudo_em_edicao(escolhido, request.user)
    enviado = request.method == "POST"
    form = forms.EdicaoDePortfolio(
        conteudo["imagens"],
        request.POST if enviado else None,
        request.FILES if enviado else None,
        initial={
            "descricao": conteudo["descricao"],
            "links": "\n".join(conteudo["links"]),
        },
    )
    if form.is_valid():
        try:
            servicos.enviar_portfolio(
                escolhido,
                request.user,
                descricao=form.cleaned_data["descricao"],
                links=form.cleaned_data["links"],
                novas=form.cleaned_data["novas"],
                campos=request.POST,
            )
        except ValidationError as erro:
            form.add_error(None, erro.messages)
        except (IntegrityError, aprovacao.AlvoInexistente):
            return _retirado(request)
        else:
            messages.success(
                request,
                "Enviado para aprovação. Nada aparece no site antes de aprovarem.",
            )
            return redirect(_endereco(vinculo, escolhido.categoria))
    contexto |= {"form": form, "pendente": pendente}
    return render(request, "catalogo/portfolio.html", contexto)


@no_painel
def novo_portfolio(request, pk):
    vinculo = _vinculo_proprio(request, pk)
    form = forms.NovoPortfolio(request.POST if request.method == "POST" else None)
    if form.is_valid():
        categoria = Categoria.objects.get(slug=form.cleaned_data["categoria"])
        existente = Portfolio.objects.filter(vinculo=vinculo, categoria=categoria)
        repetido = existente.exists()
        if not repetido:
            try:
                servicos.criar_portfolio(vinculo, categoria, request.user)
            except IntegrityError:
                # Outro pedido criou antes, ou o papel foi retirado.
                if not existente.exists():
                    return _retirado(request)
                repetido = True
            else:
                return redirect(_endereco(vinculo, categoria))
        form.add_error("categoria", "Você já tem um portfólio nesta categoria.")
    return render(
        request, "catalogo/novo_portfolio.html", {"form": form, "vinculo": vinculo}
    )


@no_painel
@require_GET
def imagem(request, pk):
    arquivo = get_object_or_404(
        Arquivo.objects.select_related("portfolio__vinculo"), pk=pk
    )
    if arquivo.portfolio.vinculo.usuario_id != request.user.pk:
        _administra_artesaos(request.user)
    try:
        conteudo = arquivo.arquivo.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    resposta = FileResponse(conteudo, content_type="image/jpeg")
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta
