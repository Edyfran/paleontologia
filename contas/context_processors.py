from django.utils.functional import SimpleLazyObject

from acoes import areas

from . import permissoes


def atalhos_de(usuario):
    """O que o menu e o início do painel mostram. A permissão é conferida na tela."""
    if not usuario.is_authenticated:
        return {}
    perfis = [v for v in usuario.vinculos.select_related("secao") if v.tem_perfil]
    locais = permissoes.pode_cadastrar_local(usuario)
    return {
        "locais": locais,
        "dinotour": permissoes.pode_administrar_dinotour(usuario),
        "roteiros": permissoes.administra_secao(usuario, permissoes.SECAO_TURISMO)
        or any(v.papel == "guia" for v in perfis),
        "pessoas": permissoes.administra_alguma_secao(usuario),
        "categorias": permissoes.administra_secao(usuario, "artesaos"),
        "modelos": permissoes.pode_cadastrar_modelo(usuario),
        "cadastrar": bool(permissoes.cadastros_permitidos(usuario)),
        "perfis": perfis,
        "acoes": bool(areas.em_que_publica(usuario)),
        "infografico": permissoes.pode_editar_infografico(usuario),
    }


def atalhos(request):
    return {"atalhos": SimpleLazyObject(lambda: atalhos_de(request.user))}
