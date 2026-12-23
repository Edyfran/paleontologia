"""Proteção das telas do painel."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache

PAINEL = "/painel/"


def no_painel(view):
    """Exige login e não deixa o navegador guardar a página."""
    return login_required(never_cache(view))


class TrocaDeSenhaObrigatoria:
    """Com senha provisória, o painel só abre a troca de senha."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        usuario = request.user
        if (
            usuario.is_authenticated
            and usuario.deve_trocar_senha
            and request.path_info.startswith(PAINEL)
            and request.resolver_match.view_name != "contas:senha"
        ):
            return redirect("contas:senha")
        return None
