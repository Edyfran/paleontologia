"""Os três modelos inventados da biblioteca 3D."""

from django.core.files.base import ContentFile

from modelos3d import conversao
from modelos3d.models import Modelo

from . import malhas

# (slug, nome, malha)
MODELOS = (
    ("exemplo--modelo-ovo", "Ovo de dinossauro (Exemplo)", malhas.ovo),
    (
        "exemplo--modelo-pegada",
        "Pegada de três dedos (Exemplo)",
        malhas.laje_com_pegada,
    ),
    ("exemplo--modelo-amonite", "Amonite (Exemplo)", malhas.amonite),
)
DESCRICAO = (
    "Forma inventada e calculada pelo portal para testar a biblioteca. Não é a "
    "cópia de nenhum fóssil."
)


def carregar(arquivos):
    criados = 0
    for slug, nome, malha in MODELOS:
        if Modelo.objects.filter(slug=slug).exists():
            continue
        original = ContentFile(malhas.stl(malha()))
        leve, triangulos = conversao.gerar_leve(original)
        modelo = Modelo(
            nome=nome,
            slug=slug,
            descricao=DESCRICAO,
            autor="Portal (exemplo)",
            licenca=Modelo.Licenca.CC0,
            triangulos=triangulos,
        )
        for campo, conteudo in (("original", original), ("leve", ContentFile(leve))):
            field = Modelo._meta.get_field(campo)
            destino = field.generate_filename(modelo, "")
            setattr(modelo, campo, arquivos.gravar(field, destino, conteudo))
        modelo.save()
        criados += 1
    return criados


def apagar():
    slugs = [slug for slug, *_ in MODELOS]
    modelos = list(Modelo.objects.select_for_update().filter(slug__in=slugs))
    for modelo in modelos:
        # Os arquivos saem pelos sinais, depois do commit.
        modelo.delete()
    return len(modelos)
