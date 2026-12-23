"""Confere e regrava a imagem enviada. O original não é guardado."""

import io

from django.core.exceptions import ValidationError
from PIL import Image, ImageCms, ImageOps

BYTES_MAXIMOS = 10 * 1024 * 1024
PIXELS_MAXIMOS = 60_000_000
LADO_MAXIMO = 2000
FORMATOS = ("JPEG", "PNG", "WEBP")

INVALIDA = "Não deu para ler este arquivo. Envie uma foto em JPEG, PNG ou WebP."


def processar(arquivo):
    """Devolve os bytes de um JPEG sem metadados, ou levanta `ValidationError`."""
    if arquivo.size > BYTES_MAXIMOS:
        raise ValidationError("A imagem passa de 10 MB.")
    try:
        arquivo.seek(0)
        with Image.open(arquivo, formats=FORMATOS) as original:
            # Só o cabeçalho foi lido até aqui.
            if original.width * original.height > PIXELS_MAXIMOS:
                raise ValidationError("A imagem passa de 60 megapixels.")
            # MPO é a foto de celular com uma segunda imagem junto: vale a primeira.
            if original.format != "MPO" and getattr(original, "is_animated", False):
                raise ValidationError("Imagem animada não é aceita.")
            return _regravar(original)
    except ValidationError:
        raise
    except Image.DecompressionBombError:
        raise ValidationError("A imagem passa de 60 megapixels.") from None
    except Exception:
        # O Pillow levanta erros de vários tipos para arquivo corrompido.
        raise ValidationError(INVALIDA) from None


def _regravar(imagem):
    perfil = imagem.info.get("icc_profile")
    if imagem.mode.startswith("I"):
        # 16 bits: reduz a escala, senão quase tudo vira branco.
        imagem = imagem.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    elif imagem.has_transparency_data:
        if imagem.mode not in ("RGBA", "LA"):
            imagem = imagem.convert("RGBA")
    elif imagem.mode not in ("RGB", "L", "CMYK"):
        imagem = imagem.convert("RGB")
    # Não amplia. No JPEG, já decodifica em tamanho menor (`draft`).
    imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    imagem = ImageOps.exif_transpose(imagem)
    transparencia = None
    if imagem.mode in ("RGBA", "LA"):
        transparencia = imagem.getchannel("A")
        imagem = imagem.convert(imagem.mode[:-1])
    # Imagem nova: nenhum metadado da original vai junto.
    saida = Image.new("RGB", imagem.size, "white")
    saida.paste(_em_srgb(imagem, perfil), mask=transparencia)
    destino = io.BytesIO()
    saida.save(destino, "JPEG", quality=85)
    return destino.getvalue()


def _em_srgb(imagem, perfil):
    if perfil:
        try:
            return ImageCms.profileToProfile(
                imagem,
                ImageCms.ImageCmsProfile(io.BytesIO(perfil)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass  # Perfil que não serve para estas cores: segue sem ele.
    return imagem.convert("RGB")
