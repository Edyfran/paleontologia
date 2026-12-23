from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_GET

from contas import permissoes
from contas.acesso import no_painel

from .models import Registro


@no_painel
@require_GET
def registros(request):
    if not permissoes.administra_alguma_secao(request.user):
        raise PermissionDenied
    lista = Registro.objects.select_related("autor", "secao")
    # Sem seção, o registro só aparece para o administrador do portal.
    if not permissoes.administra_portal(request.user):
        lista = lista.filter(secao__in=permissoes.secoes_administradas(request.user))
    pagina = Paginator(lista, 50).get_page(request.GET.get("page"))
    return render(request, "registro/lista.html", {"pagina": pagina})
