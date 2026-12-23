"""Regras de quem pode o quê. Toda tela usa estas funções.

Quem não entrou ou está inativo não pode nada.
"""

from .models import Secao, Vinculo

# Artesão e guia só existem na própria seção.
SECAO_DO_PAPEL = {"artesao": "artesaos", "guia": "turismo"}
SECAO_BIBLIOTECA_3D = "biblioteca-3d"


def _ativo(usuario):
    return bool(usuario.is_authenticated and usuario.is_active)


def administra_portal(usuario):
    return _ativo(usuario) and bool(usuario.is_superuser)


def secoes_administradas(usuario):
    if administra_portal(usuario):
        return Secao.objects.all()
    if not _ativo(usuario):
        return Secao.objects.none()
    return Secao.objects.filter(
        vinculo__usuario=usuario, vinculo__papel=Vinculo.Papel.ADMINISTRADOR
    )


def administra_secao(usuario, slug):
    if not _ativo(usuario):
        return False
    return (
        administra_portal(usuario)
        or secoes_administradas(usuario).filter(slug=slug).exists()
    )


def administra_alguma_secao(usuario):
    return administra_portal(usuario) or secoes_administradas(usuario).exists()


def pode_aprovar(usuario, slug):
    return administra_secao(usuario, slug)


def pode_publicar(usuario, slug):
    return administra_secao(usuario, slug)


def pode_cadastrar(usuario, papel, slug):
    if papel == Vinculo.Papel.ADMINISTRADOR:
        return administra_portal(usuario)
    return SECAO_DO_PAPEL.get(papel) == slug and administra_secao(usuario, slug)


def cadastros_permitidos(usuario):
    """Pares (papel, slug da seção) que a pessoa pode cadastrar."""
    if not _ativo(usuario):
        return []
    pares = [(papel, slug) for papel, slug in SECAO_DO_PAPEL.items()]
    pares += [
        (Vinculo.Papel.ADMINISTRADOR.value, slug)
        for slug in Secao.objects.values_list("slug", flat=True)
    ]
    return [par for par in pares if pode_cadastrar(usuario, *par)]


def pode_editar_infografico(usuario):
    return _ativo(usuario) and bool(usuario.is_superuser or usuario.pode_infografico)


def pode_cadastrar_modelo(usuario):
    return _ativo(usuario) and bool(
        usuario.pode_modelos_3d or administra_secao(usuario, SECAO_BIBLIOTECA_3D)
    )
