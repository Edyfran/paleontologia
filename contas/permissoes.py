"""Regras de quem pode o quê. Toda tela usa estas funções.

Quem não entrou ou está inativo não pode nada.
"""

from .models import Secao, Vinculo

# Artesão e guia só existem na própria seção.
SECAO_DO_PAPEL = {"artesao": "artesaos", "guia": "turismo"}
SECAO_TURISMO = "turismo"
SECAO_BIBLIOTECA_3D = "biblioteca-3d"
SECAO_DINOTOUR = "dinotour"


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


def senhas_redefiniveis(autor, pessoas):
    """Os pk, entre `pessoas`, de quem `autor` pode redefinir a senha.

    O número de consultas não depende de quantas pessoas vierem.
    """
    if not _ativo(autor):
        return set()
    # A própria senha é trocada em /painel/senha/.
    outras = [p for p in pessoas if p.pk != autor.pk]
    if administra_portal(autor):
        return {p.pk for p in outras}
    secoes = set(secoes_administradas(autor).values_list("slug", flat=True))
    papeis = {}
    # Todos os papéis da pessoa, também os de seções que o autor não vê.
    for pk, papel, slug in Vinculo.objects.filter(usuario__in=outras).values_list(
        "usuario_id", "papel", "secao__slug"
    ):
        papeis.setdefault(pk, []).append((papel, slug))
    # Sem papel, com permissão avulsa ou com outro papel: a resposta é não.
    return {
        p.pk
        for p in outras
        if not (p.is_superuser or p.pode_modelos_3d or p.pode_infografico)
        and p.pk in papeis
        and all(
            SECAO_DO_PAPEL.get(papel) == slug and slug in secoes
            for papel, slug in papeis[p.pk]
        )
    }


def pode_redefinir_senha(autor, pessoa):
    return pessoa.pk in senhas_redefiniveis(autor, [pessoa])


def pode_editar_infografico(usuario):
    return _ativo(usuario) and bool(usuario.is_superuser or usuario.pode_infografico)


def pode_cadastrar_modelo(usuario):
    return _ativo(usuario) and bool(
        usuario.pode_modelos_3d or administra_secao(usuario, SECAO_BIBLIOTECA_3D)
    )


def pode_cadastrar_local(usuario):
    """Só quem administra o turismo. Para liberar aos guias, o cadastro deles
    precisa passar pela aprovação.
    """
    return administra_secao(usuario, SECAO_TURISMO)


def pode_administrar_dinotour(usuario):
    return administra_secao(usuario, SECAO_DINOTOUR)


def vinculo_de_guia(usuario):
    """O vínculo de guia de quem está ativo, ou None."""
    if not _ativo(usuario):
        return None
    return Vinculo.objects.filter(
        usuario=usuario, papel=Vinculo.Papel.GUIA, secao__slug=SECAO_TURISMO
    ).first()
