from django.utils.functional import SimpleLazyObject

from . import permissoes


def atalhos_de(usuario):
    """O que o menu e o início do painel mostram. A permissão é conferida na tela."""
    if not usuario.is_authenticated:
        return {}
    return {
        "pessoas": permissoes.administra_alguma_secao(usuario),
        "categorias": permissoes.administra_secao(usuario, "artesaos"),
        "modelos": permissoes.pode_cadastrar_modelo(usuario),
        "cadastrar": bool(permissoes.cadastros_permitidos(usuario)),
        "perfis": [v for v in usuario.vinculos.select_related("secao") if v.tem_perfil],
    }


def atalhos(request):
    return {"atalhos": SimpleLazyObject(lambda: atalhos_de(request.user))}
