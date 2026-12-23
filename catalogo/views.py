from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_safe

from aprovacao import servicos as aprovacao
from config.comum import entregar, pagina, sem_copia_velha
from contas import permissoes
from contas.acesso import no_painel
from contas.models import Perfil, Vinculo

from . import forms, pdf, publico, servicos
from .models import Arquivo, Categoria, Credito, PdfGuardado, Portfolio

ARTESAOS_POR_PAGINA = 12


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
    form = forms.DadosDaCategoria(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            categoria = servicos.criar_categoria(
                form.cleaned_data["nome"],
                form.cleaned_data["cor"],
                form.cleaned_data["tecnicas"],
                request.user,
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
    form = forms.DadosDaCategoria(
        request.POST if request.method == "POST" else None, categoria=categoria
    )
    if form.is_valid():
        try:
            servicos.renomear_categoria(
                categoria,
                form.cleaned_data["nome"],
                form.cleaned_data["cor"],
                form.cleaned_data["tecnicas"],
                request.user,
            )
        except servicos.NomeRepetido:
            form.add_error("nome", "Este nome acabou de ser usado.")
        else:
            messages.success(request, "Categoria salva.")
            return redirect("catalogo:categorias")
    return _formulario_de_categoria(request, form, f"Editar {categoria.nome}", "Salvar")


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
        conteudo["foto"],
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
                foto=form.cleaned_data["foto"],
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
    contexto |= {"form": form, "pendente": pendente, "foto": conteudo["foto"]}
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


# Painel: equipe e realizadores.


def _formulario_de_credito(request, credito=None):
    _administra_artesaos(request.user)
    enviado = request.method == "POST"
    form = forms.DadosDoCredito(
        request.POST if enviado else None,
        request.FILES if enviado else None,
        credito=credito,
    )
    if form.is_valid():
        dados = form.cleaned_data
        try:
            servicos.salvar_credito(
                credito and credito.pk,
                grupo=dados["grupo"],
                nome=dados["nome"],
                ordem=dados["ordem"],
                imagem=dados["imagem"],
                remover_imagem=dados.get("remover_imagem", False),
                quem=request.user,
            )
        except servicos.GrupoCheio:
            form.add_error(
                "grupo", f"São no máximo {Credito.MAXIMO_POR_GRUPO} em cada grupo."
            )
        except Credito.DoesNotExist:
            raise Http404 from None
        else:
            messages.success(request, "Salvo.")
            return redirect("catalogo:creditos")
    return render(request, "catalogo/credito.html", {"form": form, "credito": credito})


@no_painel
def creditos(request):
    _administra_artesaos(request.user)
    todos = Credito.objects.all()
    grupos = [
        (titulo, [c for c in todos if c.grupo == grupo])
        for grupo, titulo in (("equipe", "Equipe"), ("realizador", "Realizadores"))
    ]
    return render(request, "catalogo/creditos.html", {"grupos": grupos})


@no_painel
def novo_credito(request):
    return _formulario_de_credito(request)


@no_painel
def editar_credito(request, pk):
    _administra_artesaos(request.user)
    return _formulario_de_credito(request, get_object_or_404(Credito, pk=pk))


@no_painel
def excluir_credito(request, pk):
    _administra_artesaos(request.user)
    credito = get_object_or_404(Credito, pk=pk)
    if request.method == "POST":
        servicos.excluir_credito(credito.pk, request.user)
        messages.success(request, f"{credito.nome} saiu do catálogo.")
        return redirect("catalogo:creditos")
    return render(request, "catalogo/excluir_credito.html", {"credito": credito})


@no_painel
@require_GET
def imagem_de_credito(request, pk):
    _administra_artesaos(request.user)
    credito = get_object_or_404(Credito, pk=pk)
    if not credito.imagem:
        raise Http404
    try:
        conteudo = credito.imagem.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    resposta = FileResponse(conteudo, content_type="image/jpeg")
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta


# Telas públicas. Tudo sobre artesãos passa por `publico.publicados()`.


@require_safe
@sem_copia_velha
def artesanato(request):
    categorias = (
        Categoria.objects.filter(portfolio__in=publico.publicados())
        .annotate(artesaos=Count("portfolio"))
        .order_by("nome")
    )
    creditos = list(Credito.objects.all())
    return render(
        request,
        "catalogo/artesanato.html",
        {
            "categorias": categorias,
            "equipe": [c for c in creditos if c.grupo == Credito.Grupo.EQUIPE],
            "realizadores": [
                c for c in creditos if c.grupo == Credito.Grupo.REALIZADOR
            ],
        },
    )


@require_safe
@sem_copia_velha
def artesanato_categoria(request, slug):
    categoria = get_object_or_404(Categoria, slug=slug)
    achados = publico.publicados().filter(categoria=categoria)
    itens = pagina(request, achados, ARTESAOS_POR_PAGINA, "pagina")
    quadros = []
    for portfolio in itens:
        perfil = portfolio.vinculo.perfil
        quadros.append(
            {
                "perfil": perfil,
                "portfolio": portfolio,
                "foto": publico.foto_de(portfolio),
                "produtos": publico.imagens_de(portfolio),
                "contato": publico.colunas_do_contato(perfil),
            }
        )
    return render(
        request,
        "catalogo/artesanato_categoria.html",
        {"categoria": categoria, "pagina": itens, "quadros": quadros},
    )


@require_safe
@sem_copia_velha
def credito_publico(request, pk):
    """Equipe e realizadores não passam por aprovação: o cadastrado é público."""
    credito = get_object_or_404(Credito, pk=pk)
    if not credito.imagem:
        raise Http404
    return entregar(credito.imagem, "image/jpeg")


def _imagem_publica(pk):
    """(arquivo, portfólio, item) de uma imagem que está no site, ou 404."""
    arquivo = get_object_or_404(Arquivo, pk=pk)
    portfolio = publico.publicados().filter(pk=arquivo.portfolio_id).first()
    if portfolio:
        for item in (publico.foto_de(portfolio), *publico.imagens_de(portfolio)):
            if item and item["id"] == str(arquivo.pk):
                return arquivo, portfolio, item
    raise Http404


@require_safe
@sem_copia_velha
def imagem_publica(request, pk):
    _, portfolio, item = _imagem_publica(pk)
    return render(
        request,
        "catalogo/artesanato_imagem.html",
        {"portfolio": portfolio, "imagem": item},
    )


@require_safe
@sem_copia_velha
def arquivo_publico(request, pk):
    arquivo, _, _ = _imagem_publica(pk)
    return entregar(arquivo.arquivo, "image/jpeg")


@require_safe
@sem_copia_velha
def miniatura_publica(request, pk):
    arquivo, _, _ = _imagem_publica(pk)
    return entregar(arquivo.miniatura or arquivo.arquivo, "image/jpeg")


@require_safe
@sem_copia_velha
def catalogo_pdf(request, slug=None):
    """Entrega o PDF guardado, só se ele mostra o que está no site agora."""
    categoria = get_object_or_404(Categoria, slug=slug) if slug else None
    marca = pdf.impressao_atual(categoria)
    if marca is None:
        raise Http404
    guardado = PdfGuardado.objects.filter(categoria=categoria).first()
    if guardado and guardado.impressao == marca:
        nome = f"catalogo-{slug or 'artesanato'}.pdf"
        return entregar(guardado.arquivo, "application/pdf", nome=nome, anexo=True)
    # No máximo um pedido por minuto em cada processo do portal.
    if cache.add("catalogo-pdf-pedido", True, 60):
        pdf.iniciar_processo()
    resposta = render(request, "catalogo/pdf_atualizando.html", status=503)
    resposta["Retry-After"] = "30"
    return resposta
