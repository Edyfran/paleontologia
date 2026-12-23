"""Os quatro sítios inventados do Dinotour, com fotos e sem vídeo."""

import io
import uuid
from decimal import Decimal

from django.core.files.base import ContentFile
from PIL import Image

from catalogo import imagens
from dinotour.models import PRONTOS, Envio, Midia, Sitio
from turismo.models import Local

from . import desenhos

SLUGS = [f"exemplo--sitio-{n:02}" for n in range(1, 5)]
DESCRICAO = (
    "Sítio inventado para testar o portal. Não existe, e as coordenadas não são "
    "de nenhum lugar de interesse."
)
FOTO, FOTO_360 = Midia.Tipo.FOTO, Midia.Tipo.FOTO_360

# (nome, latitude, longitude, ocultar coordenadas, mídias)
SITIOS = (
    (
        "Sítio Exemplo Lajedo do Calango",
        "-6.710000",
        "-38.120000",
        False,
        (FOTO_360, FOTO, FOTO),
    ),
    (
        "Sítio Exemplo Serrote da Asa Branca",
        "-6.730000",
        "-38.180000",
        False,
        (FOTO,) * 2,
    ),
    ("Sítio Exemplo Riacho do Preá", "-6.750000", "-38.240000", False, ()),
    ("Sítio Exemplo Furna do Carcará", "-6.770000", "-38.330000", True, (FOTO,)),
)
_FRENTES = ("pedras", "cactos", "arvores")


def _criar_midia(sitio, tipo, numero, arquivos):
    e_360 = tipo == FOTO_360
    if e_360:
        jpeg = imagens.processar_360(desenhos.panorama_360())
    else:
        desenho = desenhos.paisagem(numero, _FRENTES[numero % len(_FRENTES)])
        jpeg = imagens.processar(desenho)
    with Image.open(io.BytesIO(jpeg)) as imagem:
        largura, altura = imagem.size
    nome = f"{PRONTOS}/{uuid.uuid4().hex}.jpg"
    Midia.objects.create(
        sitio=sitio,
        tipo=tipo,
        titulo="Vista 360 de exemplo" if e_360 else f"Foto de exemplo {numero}",
        arquivo=arquivos.gravar(
            Midia._meta.get_field("arquivo"), nome, ContentFile(jpeg)
        ),
        largura=largura,
        altura=altura,
    )


def carregar(arquivos):
    criados = foto = 0
    for slug, (nome, latitude, longitude, oculto, midias) in zip(
        SLUGS, SITIOS, strict=True
    ):
        primeira, foto = foto, foto + len(midias)
        if Sitio.objects.filter(slug=slug).exists():
            continue
        sitio = Sitio.objects.create(
            nome=nome,
            slug=slug,
            descricao=DESCRICAO,
            latitude=Decimal(latitude),
            longitude=Decimal(longitude),
            ocultar_coordenadas=oculto,
        )
        for numero, tipo in enumerate(midias, primeira + 1):
            _criar_midia(sitio, tipo, numero, arquivos)
        criados += 1
    return criados


def travar():
    """Antes dos locais, na mesma ordem da exclusão de um sítio pelo painel."""
    sitios = list(
        Sitio.objects.select_for_update(no_key=True)
        .filter(slug__in=SLUGS)
        .order_by("pk")
    )
    midias = list(
        Midia.objects.select_for_update(no_key=True)
        .filter(sitio__in=sitios)
        .values_list("pk", flat=True)
    )
    list(Envio.objects.select_for_update().filter(midia__in=midias))
    return sitios


def apagar(sitios, avisar):
    """Os que nenhum local usa. Chame depois de apagar os locais de exemplo."""
    apagados = 0
    for sitio in sitios:
        if Local.objects.filter(sitio=sitio).exists():
            avisar(
                f"O sítio {sitio.nome} ficou: há um local ligado a ele, e excluí-lo "
                "tiraria o passeio desse cadastro."
            )
        else:
            sitio.delete()
            apagados += 1
    return apagados
