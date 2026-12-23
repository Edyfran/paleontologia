import json

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.cache import patch_cache_control
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST, require_safe
from PIL import Image

from config.comum import entregar
from contas import permissoes
from contas.acesso import no_painel

from . import areas as das_areas
from . import forms, servicos
from .borrao import FOLGA_DO_ROSTO
from .models import FOTOS_MAXIMAS, FOTOS_POR_ENVIO, PRONTAS, Acao, Foto, Numero

POR_PAGINA = 12
NO_PAINEL_POR_PAGINA = 24

# Retirar do ar precisa valer no pedido seguinte.
sem_copia_velha = cache_control(no_cache=True)


# Telas públicas.


def _fotos_prontas():
    return Prefetch(
        "fotos", queryset=Foto.objects.filter(pronta=True), to_attr="prontas"
    )


@require_safe
def areas(request):
    return render(request, "acoes/areas.html", {"areas": das_areas.secoes()})


def _area(slug):
    achada = next((s for s in das_areas.secoes() if s.slug == slug), None)
    if achada is None:
        raise Http404
    return achada


@require_safe
@sem_copia_velha
def lista(request, secao):
    area = _area(secao)
    todas = area.acoes.filter(publicada=True).prefetch_related(_fotos_prontas())
    numeros = []
    if area.slug == servicos.SECAO_DO_INFOGRAFICO:
        numeros = Numero.objects.all()
    return render(
        request,
        "acoes/lista.html",
        {
            "area": area,
            "numeros": numeros,
            "pagina": Paginator(todas, POR_PAGINA).get_page(request.GET.get("page")),
        },
    )


@require_safe
@sem_copia_velha
def pagina(request, secao, slug):
    area = _area(secao)
    acao = get_object_or_404(
        area.acoes.filter(publicada=True).prefetch_related(_fotos_prontas()),
        slug=slug,
    )
    return render(request, "acoes/acao.html", {"area": area, "acao": acao})


@require_safe
def foto(request, pk):
    achada = get_object_or_404(Foto, pk=pk, pronta=True, acao__publicada=True)
    # Uma linha errada no banco não leva o Django a entregar um rascunho.
    if not achada.arquivo.name.startswith(f"{PRONTAS}/"):
        raise Http404
    resposta = entregar(achada.arquivo, "image/jpeg")
    patch_cache_control(resposta, no_cache=True)
    return resposta


# Painel: ações.


def _areas_de_quem_publica(request):
    minhas = das_areas.em_que_publica(request.user)
    if not minhas:
        raise PermissionDenied
    return minhas


def _conferir(request, acao):
    if not permissoes.pode_publicar(request.user, acao.secao.slug):
        raise PermissionDenied


def _acao(request, pk):
    acao = get_object_or_404(Acao.objects.select_related("secao"), pk=pk)
    _conferir(request, acao)
    return acao


def _foto(request, pk):
    achada = get_object_or_404(Foto.objects.select_related("acao__secao"), pk=pk)
    _conferir(request, achada.acao)
    return achada


@no_painel
@require_safe
def painel(request):
    minhas = _areas_de_quem_publica(request)
    servicos.apagar_expiradas()
    todas = (
        Acao.objects.filter(secao__in=minhas)
        .select_related("secao")
        .annotate(
            total=Count("fotos"),
            por_conferir=Count("fotos", filter=Q(fotos__pronta=False)),
        )
        .order_by("-data", "-pk")
    )
    pagina = Paginator(todas, NO_PAINEL_POR_PAGINA).get_page(request.GET.get("page"))
    return render(request, "acoes/painel.html", {"pagina": pagina})


@no_painel
def nova(request):
    minhas = _areas_de_quem_publica(request)
    form = forms.FormularioDeAcao(
        request.POST if request.method == "POST" else None, areas=minhas
    )
    if form.is_valid():
        acao = servicos.criar(
            request.user,
            form.areas[form.cleaned_data["secao"]],
            form.campos_da_acao(),
        )
        messages.success(
            request, "Ação criada, ainda fora do site. Envie as fotos e publique."
        )
        return redirect("acoes:editar", acao.pk)
    return render(request, "acoes/nova.html", {"form": form})


@no_painel
def editar(request, pk):
    acao = _acao(request, pk)
    enviado = request.method == "POST"
    form = forms.FormularioDeAcao(
        request.POST if enviado else None,
        initial={c: getattr(acao, c) for c in ("titulo", "data", "local", "relato")},
    )
    if form.is_valid():
        try:
            servicos.alterar(pk, request.user, form.campos_da_acao())
        except Acao.DoesNotExist:
            raise Http404 from None
        messages.success(request, "Texto salvo.")
        return redirect("acoes:editar", pk)
    fotos = list(acao.fotos.all())
    return render(
        request,
        "acoes/editar.html",
        {
            "acao": acao,
            "form": form,
            "fotos": fotos,
            "por_conferir": [f for f in fotos if not f.pronta],
            "cabem": FOTOS_MAXIMAS - len(fotos),
            "maximo": FOTOS_MAXIMAS,
            "por_envio": FOTOS_POR_ENVIO,
        },
    )


@no_painel
@require_POST
def enviar_fotos(request, pk):
    acao = _acao(request, pk)
    servicos.apagar_expiradas()
    try:
        servicos.enviar_fotos(acao.pk, request.user, request.FILES.getlist("fotos"))
    except ValidationError as erro:
        messages.error(request, f"{' '.join(erro.messages)} Nenhuma foto foi gravada.")
    except Acao.DoesNotExist:
        raise Http404 from None
    else:
        proxima = acao.fotos.filter(pronta=False).first()
        if proxima:
            return redirect("acoes:borrar", proxima.pk)
    return redirect("acoes:editar", acao.pk)


@no_painel
@require_POST
def publicar(request, pk):
    _acao(request, pk)
    try:
        servicos.publicar(pk, request.user)
    except Acao.DoesNotExist:
        raise Http404 from None
    except servicos.ComFotoPorConferir:
        messages.error(
            request,
            "Há foto esperando conferência. Confira ou exclua antes de publicar.",
        )
    else:
        messages.success(request, "A ação está no site.")
    return redirect("acoes:editar", pk)


@no_painel
@require_POST
def retirar(request, pk):
    _acao(request, pk)
    try:
        servicos.retirar(pk, request.user)
    except Acao.DoesNotExist:
        raise Http404 from None
    messages.success(request, "A ação saiu do site. Nada foi apagado.")
    return redirect("acoes:editar", pk)


@no_painel
@require_POST
def excluir(request, pk):
    _acao(request, pk)
    try:
        acao = servicos.excluir(pk, request.user)
    except Acao.DoesNotExist:
        raise Http404 from None
    messages.success(request, f"Ação {acao.titulo} excluída.")
    return redirect("acoes:painel")


# Painel: fotos.


def _medidas(foto):
    """(largura, altura) do arquivo, lendo só o cabeçalho."""
    try:
        with foto.arquivo.open("rb") as arquivo, Image.open(arquivo) as imagem:
            return imagem.size
    except OSError:
        raise Http404 from None


def _regioes(foto, form, largura, altura):
    """Onde cada rosto será borrado, em pixels da foto, para desenhar por cima."""
    regioes = []
    for n, (x, y, w, h) in zip(form.numeros, foto.rostos, strict=True):
        rx = w * largura * FOLGA_DO_ROSTO / 2
        ry = h * altura * FOLGA_DO_ROSTO / 2
        cx, cy = (x + w / 2) * largura, (y + h / 2) * altura
        selo = max(largura, altura) * 0.028
        regioes.append(
            {
                "numero": n,
                "campo": form[f"rosto-{n}"],
                "marcado": bool(form[f"rosto-{n}"].value()),
                # Texto, para o template não trocar o ponto por vírgula.
                "cx": f"{cx:.1f}",
                "cy": f"{cy:.1f}",
                "rx": f"{rx:.1f}",
                "ry": f"{ry:.1f}",
                # O número fica sobre a borda de cima, sem sair da foto.
                "nx": f"{min(max(cx, selo), largura - selo):.1f}",
                "ny": f"{min(max(cy - ry, selo), altura - selo):.1f}",
                "selo": f"{selo:.1f}",
                "letra": f"{selo * 1.3:.1f}",
            }
        )
    return regioes


def _tracos_em_pixels(tracos, largura, altura):
    desenhados = []
    for traco in tracos:
        pontos = [f"{x * largura:.1f},{y * altura:.1f}" for x, y in traco["pontos"]]
        desenhados.append(
            {
                # Com um ponto só, a linha precisa de dois para aparecer.
                "pontos": " ".join(pontos * 2 if len(pontos) == 1 else pontos),
                "espessura": f"{traco['raio'] * max(largura, altura) * 2:.1f}",
            }
        )
    return desenhados


@no_painel
def borrar(request, pk):
    achada = _foto(request, pk)
    enviado = request.method == "POST"
    form = forms.FormularioDeBorrao(achada, request.POST if enviado else None)
    if form.is_valid():
        try:
            acao = servicos.confirmar(
                pk,
                request.user,
                marcados=form.marcados(),
                tracos=form.cleaned_data["tracos"],
                descricao=form.cleaned_data["descricao"],
            )
        except (Foto.DoesNotExist, Acao.DoesNotExist):
            raise Http404 from None
        except ValidationError as erro:
            # A foto pode ter mudado: mostra a de agora e pede a confirmação outra vez.
            achada = _foto(request, pk)
            dados = request.POST.copy()
            dados.pop("sem_crianca", None)
            form = forms.FormularioDeBorrao(achada, dados)
            form.is_valid()
            form.errors.pop("sem_crianca", None)
            form.add_error(None, erro)
        else:
            proxima = acao.fotos.filter(pronta=False).first()
            if proxima:
                messages.success(request, "Foto confirmada. Confira a próxima.")
                return redirect("acoes:borrar", proxima.pk)
            messages.success(
                request,
                "Foto confirmada."
                if acao.publicada
                else "Foto confirmada. A ação ainda está fora do site.",
            )
            return redirect("acoes:editar", acao.pk)
    largura, altura = _medidas(achada)
    faltam = achada.acao.fotos.filter(pronta=False).count()
    tracos = form.tracos_para_mostrar()
    return render(
        request,
        "acoes/borrar.html",
        {
            "foto": achada,
            "acao": achada.acao,
            "form": form,
            "largura": largura,
            "altura": altura,
            "regioes": _regioes(achada, form, largura, altura),
            "tracos": _tracos_em_pixels(tracos, largura, altura),
            "tracos_json": json.dumps(tracos, separators=(",", ":")),
            "faltam": faltam,
        },
    )


@no_painel
@require_safe
def imagem(request, pk):
    """A foto, confirmada ou não. Nunca fica guardada no navegador."""
    achada = _foto(request, pk)
    try:
        conteudo = achada.arquivo.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    resposta = FileResponse(conteudo, content_type="image/jpeg")
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta


@no_painel
@require_POST
def excluir_foto(request, pk):
    achada = _foto(request, pk)
    try:
        servicos.excluir_foto(pk, request.user)
    except (Foto.DoesNotExist, Acao.DoesNotExist):
        raise Http404 from None
    messages.success(request, "Foto excluída.")
    return redirect("acoes:editar", achada.acao_id)


# Painel: infográfico.


@no_painel
def infografico(request):
    if not permissoes.pode_editar_infografico(request.user):
        raise PermissionDenied
    form = forms.FormularioDeNumeros(
        list(Numero.objects.values_list("valor", "rotulo")),
        request.POST if request.method == "POST" else None,
    )
    if form.is_valid():
        servicos.gravar_numeros(request.user, form.cleaned_data["numeros"])
        messages.success(request, "Números salvos.")
        return redirect("acoes:infografico")
    return render(request, "acoes/infografico.html", {"form": form})
