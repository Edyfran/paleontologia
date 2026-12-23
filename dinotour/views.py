from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.views.decorators.http import require_POST, require_safe

from config.comum import avisar_escondidos, entregar, sem_copia_velha
from contas import permissoes
from contas.acesso import no_painel

from . import coordenadas, forms, servicos
from .models import MIDIAS_MAXIMAS, PRONTOS, Envio, Midia, Sitio, Versao

POR_PAGINA = 24
# Do maior para o menor: a ordem em que aparecem.
_ORDEM = {classe: n for n, classe in enumerate(Versao.Classe.values)}


def _versoes(midia):
    return sorted(midia.versoes.all(), key=lambda v: _ORDEM[v.classe])


# Telas públicas.


@require_safe
@sem_copia_velha
def lista(request):
    capa = Midia.objects.filter(sitio=OuterRef("pk"), tipo=Midia.Tipo.FOTO)
    todos = Sitio.objects.only("nome", "slug").annotate(
        capa=Subquery(capa.values("pk")[:1]),
        titulo_da_capa=Subquery(capa.values("titulo")[:1]),
    )
    pagina = Paginator(todos, POR_PAGINA).get_page(request.GET.get("page"))
    contexto = {"pagina": pagina, "sitios_do_mapa": _sitios_do_mapa()}
    if contexto["sitios_do_mapa"]:
        contexto |= {
            "mapa_url": settings.MAPA_URL,
            "mapa_credito": settings.MAPA_CREDITO,
        }
    return render(request, "dinotour/lista.html", contexto)


def _sitios_do_mapa():
    """O que o marcador e o cartão mostram, só de quem tem coordenadas públicas."""
    midias = Midia.objects.filter(sitio=OuterRef("pk"))
    foto = midias.filter(tipo=Midia.Tipo.FOTO)
    foto_360 = midias.filter(tipo=Midia.Tipo.FOTO_360)
    video = midias.filter(tipo=Midia.Tipo.VIDEO, versoes__isnull=False)
    sitios = coordenadas.sitios_a_mostra().annotate(
        capa=Subquery(foto.values("pk")[:1]),
        foto_360=Subquery(foto_360.values("pk")[:1]),
        video=Subquery(video.values("pk")[:1]),
    )
    dados = []
    for s in sitios:
        pagina = reverse("dinotour:sitio", args=[s.slug])
        dados.append(
            {
                "nome": s.nome,
                "descricao": s.descricao,
                "latitude": float(s.latitude),
                "longitude": float(s.longitude),
                "foto": reverse("dinotour:foto", args=[s.capa]) if s.capa else "",
                "pagina": pagina,
                "rota": coordenadas.rota(s.latitude, s.longitude),
                "foto360": f"{pagina}#midia-{s.foto_360.hex}" if s.foto_360 else "",
                "video": f"{pagina}#midia-{s.video.hex}" if s.video else "",
            }
        )
    return dados


@require_safe
@sem_copia_velha
def sitio(request, slug):
    achado = get_object_or_404(
        Sitio.objects.only("nome", "slug", "descricao"), slug=slug
    )
    oculto = coordenadas.sitio_oculto(achado.pk)
    videos, fotos_360, fotos = [], [], []
    for midia in achado.midias.prefetch_related("versoes"):
        if midia.tipo == Midia.Tipo.VIDEO:
            versoes = [
                {
                    "classe": v.classe,
                    "nome": v.get_classe_display(),
                    "url": f"/dinotour/videos/{v.pk}.mp4",
                    "largura": v.largura,
                    "altura": v.altura,
                    "codec": v.codec,
                    "bytes": v.bytes,
                    "duracao": v.duracao,
                }
                for v in _versoes(midia)
                # O arquivo pode trazer a localização que a página esconde.
                if not (oculto and v.tem_local)
            ]
            if versoes:
                videos.append((midia, versoes, f"versoes-{midia.pk.hex}"))
        elif midia.tipo == Midia.Tipo.FOTO_360:
            fotos_360.append(midia)
        else:
            fotos.append(midia)
    return render(
        request,
        "dinotour/sitio.html",
        {
            "sitio": achado,
            "videos": videos,
            "fotos_360": fotos_360,
            "fotos": fotos,
            **coordenadas.para_a_pagina(coordenadas.sitios_a_mostra(), achado.pk),
        },
    )


def _entregar(arquivo, tipo):
    # Uma linha errada no banco não leva o Django a entregar outra pasta.
    if not arquivo.name.startswith(f"{PRONTOS}/"):
        raise Http404
    resposta = entregar(arquivo, tipo)
    patch_cache_control(resposta, no_cache=True)
    return resposta


@require_safe
def foto(request, pk):
    achada = get_object_or_404(
        Midia.objects.exclude(tipo=Midia.Tipo.VIDEO), pk=pk, arquivo__gt=""
    )
    return _entregar(achada.arquivo, "image/jpeg")


@require_safe
def video(request, pk):
    versao = get_object_or_404(Versao.objects.select_related("midia"), pk=pk)
    if versao.tem_local and coordenadas.sitio_oculto(versao.midia.sitio_id):
        raise Http404
    return _entregar(versao.arquivo, "video/mp4")


# Painel.


def _conferir(request):
    if not permissoes.pode_administrar_dinotour(request.user):
        raise PermissionDenied


def _tela_do_painel(request, form):
    """O formulário de sítio novo e, abaixo, a tabela."""
    capa = Midia.objects.filter(sitio=OuterRef("pk"), tipo=Midia.Tipo.FOTO)

    def quantas(tipo, **filtro):
        # `distinct`: a ligação com as versões repete as linhas.
        filtro = Q(midias__tipo=tipo, **filtro)
        return Count("midias", filter=filtro, distinct=True)

    sitios = list(
        Sitio.objects.defer("descricao").annotate(
            capa=Subquery(capa.values("pk")[:1]),
            fotos=quantas(Midia.Tipo.FOTO),
            fotos_360=quantas(Midia.Tipo.FOTO_360),
            videos=quantas(Midia.Tipo.VIDEO, midias__versoes__isnull=False),
        )
    )
    ocultos = set(coordenadas.sitios_ocultos().values_list("pk", flat=True))
    for sitio in sitios:
        sitio.coordenadas = f"{sitio.latitude:f}, {sitio.longitude:f}"
        sitio.oculto = sitio.pk in ocultos
    return render(request, "dinotour/painel.html", {"form": form, "sitios": sitios})


@no_painel
@require_safe
def painel(request):
    _conferir(request)
    return _tela_do_painel(request, forms.FormularioDeSitioNovo())


@no_painel
def novo(request):
    _conferir(request)
    if request.method != "POST":
        return _tela_do_painel(request, forms.FormularioDeSitioNovo())
    form = forms.FormularioDeSitioNovo(request.POST, request.FILES)
    if form.is_valid():
        try:
            criado = servicos.criar_sitio(
                request.user, form.campos_do_sitio(), form.fotos()
            )
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(
                request, f"Sítio {criado.nome} publicado. Agora envie fotos e vídeos."
            )
            return redirect("dinotour:editar", criado.pk)
    return _tela_do_painel(request, form)


def _tela_do_sitio(request, achado, form=None, foto=None, video=None):
    midias = list(achado.midias.prefetch_related("versoes"))
    for midia in midias:
        midia.classes = [v.get_classe_display() for v in _versoes(midia)]
    return render(
        request,
        "dinotour/editar.html",
        {
            "sitio": achado,
            "form": form or forms.FormularioDeSitio(sitio=achado),
            "form_foto": foto or forms.FormularioDeFoto(auto_id="foto_%s"),
            "form_video": video or forms.FormularioDeTitulo(auto_id="video_%s"),
            "midias": midias,
            "maximo": MIDIAS_MAXIMAS,
            "cabe": len(midias) < MIDIAS_MAXIMAS,
            "oculto_por_local": not achado.ocultar_coordenadas
            and coordenadas.sitio_oculto(achado.pk),
        },
    )


@no_painel
def editar(request, pk):
    _conferir(request)
    achado = get_object_or_404(Sitio, pk=pk)
    if request.method != "POST":
        return _tela_do_sitio(request, achado)
    form = forms.FormularioDeSitio(request.POST, sitio=achado)
    if form.is_valid():
        try:
            servicos.alterar_sitio(
                pk,
                request.user,
                form.campos_do_sitio(),
                form.cleaned_data["versao"],
            )
        except Sitio.DoesNotExist:
            raise Http404 from None
        except servicos.SitioMudou:
            form.add_error(
                None,
                "Outra pessoa mudou este sítio depois que você abriu o formulário. "
                "Recarregue a página e tente de novo. Nada foi gravado.",
            )
        else:
            messages.success(request, "Sítio salvo.")
            return redirect("dinotour:editar", pk)
    return _tela_do_sitio(request, achado, form=form)


@no_painel
@require_POST
def excluir(request, pk):
    _conferir(request)
    try:
        nome, escondidos = servicos.excluir_sitio(pk, request.user)
    except Sitio.DoesNotExist:
        raise Http404 from None
    messages.success(request, f"Sítio {nome} excluído.")
    avisar_escondidos(request, escondidos)
    return redirect("dinotour:painel")


@no_painel
@require_POST
def enviar_foto(request, pk):
    _conferir(request)
    achado = get_object_or_404(Sitio, pk=pk)
    form = forms.FormularioDeFoto(request.POST, request.FILES, auto_id="foto_%s")
    if form.is_valid():
        try:
            servicos.enviar_foto(
                pk,
                request.user,
                form.cleaned_data["titulo"],
                form.cleaned_data["tipo"],
                form.cleaned_data["foto"],
            )
        except ValidationError as erro:
            form.add_error("foto", erro)
        except Sitio.DoesNotExist:
            raise Http404 from None
        else:
            messages.success(request, "Foto enviada.")
            return redirect("dinotour:editar", pk)
    return _tela_do_sitio(request, achado, foto=form)


@no_painel
@require_POST
def criar_video(request, pk):
    _conferir(request)
    achado = get_object_or_404(Sitio, pk=pk)
    form = forms.FormularioDeTitulo(request.POST, auto_id="video_%s")
    if form.is_valid():
        try:
            criado = servicos.criar_video(pk, request.user, form.cleaned_data["titulo"])
        except ValidationError as erro:
            form.add_error(None, erro)
        except Sitio.DoesNotExist:
            raise Http404 from None
        else:
            messages.success(request, "Vídeo criado. Agora envie o arquivo.")
            return redirect("dinotour:midia", criado.pk)
    return _tela_do_sitio(request, achado, video=form)


@no_painel
def midia(request, pk):
    _conferir(request)
    achada = get_object_or_404(Midia.objects.select_related("sitio"), pk=pk)
    enviado = request.method == "POST"
    form = forms.FormularioDeTitulo(
        request.POST if enviado else None, initial={"titulo": achada.titulo}
    )
    if form.is_valid():
        try:
            servicos.alterar_titulo(pk, request.user, form.cleaned_data["titulo"])
        except Midia.DoesNotExist:
            raise Http404 from None
        messages.success(request, "Título salvo.")
        return redirect("dinotour:midia", pk)
    contexto = {"midia": achada, "sitio": achada.sitio, "form": form}
    if achada.tipo == Midia.Tipo.VIDEO:
        versoes = _versoes(achada)
        tem = {v.classe for v in versoes}
        contexto |= {
            "versoes": versoes,
            "faltam": [c.label for c in Versao.Classe if c not in tem],
            "so_8k": tem == {Versao.Classe.K8},
            "oculto": coordenadas.sitio_oculto(achada.sitio_id),
            "envio": Envio.objects.select_related("quem").filter(midia=achada).first(),
        }
    return render(request, "dinotour/midia.html", contexto)


@no_painel
@require_POST
def excluir_midia(request, pk):
    _conferir(request)
    try:
        sitio_pk, titulo = servicos.excluir_midia(pk, request.user)
    except Midia.DoesNotExist:
        raise Http404 from None
    messages.success(request, f"{titulo}: excluída.")
    return redirect("dinotour:editar", sitio_pk)


@no_painel
@require_POST
def excluir_versao(request, pk):
    _conferir(request)
    try:
        midia = servicos.excluir_versao(pk, request.user)
    except Versao.DoesNotExist:
        raise Http404 from None
    messages.success(request, "Versão excluída.")
    return redirect("dinotour:midia", midia.pk)


# O envio em partes: respostas em JSON.


def _inteiro(texto):
    """Um inteiro não negativo escrito só com algarismos, ou None."""
    if texto and texto.isascii() and texto.isdigit() and len(texto) <= 18:
        return int(texto)
    return None


@no_painel
@require_POST
def comecar(request, pk):
    _conferir(request)
    tamanho = _inteiro(request.POST.get("tamanho"))
    if not tamanho:
        return JsonResponse({"erro": "Escolha o arquivo do vídeo."}, status=400)
    marca = request.POST.get("marca", "")
    if len(marca) > 100 or "\0" in marca:
        return JsonResponse({"erro": "Marca do arquivo inválida."}, status=400)
    try:
        envio = servicos.comecar(pk, request.user, tamanho, marca)
    except Midia.DoesNotExist:
        raise Http404 from None
    except servicos.Recusa as recusa:
        return JsonResponse(recusa.corpo, status=recusa.status)
    return JsonResponse(
        {"envio": str(envio.pk), "recebido": envio.recebido, "parte": servicos.PARTE}
    )


@no_painel
@require_POST
def parte(request, pk):
    _conferir(request)
    inicio = _inteiro(request.GET.get("inicio"))
    quantos = _inteiro(request.META.get("CONTENT_LENGTH"))
    if inicio is None or quantos is None:
        return JsonResponse({"erro": "Parte sem início ou sem tamanho."}, status=400)
    try:
        # O corpo é lido aos pedaços, direto para o disco.
        recebido, classe = servicos.receber(pk, request.user, inicio, request, quantos)
    except Envio.DoesNotExist:
        raise Http404 from None
    except servicos.Recusa as recusa:
        return JsonResponse(recusa.corpo, status=recusa.status)
    except OSError:
        servicos.log.exception("Falha ao gravar uma parte do envio.")
        return JsonResponse(
            {"erro": "O servidor não conseguiu gravar no disco."}, status=507
        )
    if classe:
        return JsonResponse({"recebido": recebido, "pronto": True, "classe": classe})
    return JsonResponse({"recebido": recebido, "pronto": False})


@no_painel
@require_POST
def cancelar(request, pk):
    _conferir(request)
    try:
        servicos.cancelar(pk)
    except Envio.DoesNotExist:
        raise Http404 from None
    return JsonResponse({})
