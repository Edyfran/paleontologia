"""Regrava uma imagem em JPEG. Roda em um processo separado, com limites.

Lê a imagem na entrada padrão e escreve o JPEG na saída padrão. Se recusar, sai
com um dos códigos abaixo. Não depende do Django, para começar depressa.
"""

import io
import sys

from PIL import Image, ImageCms, ImageOps

GRANDE, ANIMADA, INVALIDA = 10, 11, 12

FORMATOS = ("JPEG", "PNG", "WEBP")
PIXELS_JPEG = 60_000_000
# PNG e WebP são abertos inteiros na memória, no tamanho original.
PIXELS_OUTROS = 25_000_000
# Cada varredura refaz a imagem inteira. Uma foto progressiva tem cerca de 10.
VARREDURAS_MAXIMAS = 100
LADO_MAXIMO = 2000

SEGUNDOS_DE_CPU = 10
MEMORIA = 1536 * 1024 * 1024


class Recusada(Exception):
    pass


def limitar():
    try:
        import resource
    except ImportError:  # Windows: só na máquina de quem desenvolve.
        return
    resource.setrlimit(resource.RLIMIT_CPU, (SEGUNDOS_DE_CPU, SEGUNDOS_DE_CPU))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORIA, MEMORIA))


def abrir(dados):
    with Image.open(io.BytesIO(dados), formats=FORMATOS) as original:
        # Só o cabeçalho foi lido até aqui. MPO é a foto de celular com uma
        # segunda imagem junto: vale a primeira.
        jpeg = original.format in ("JPEG", "MPO")
        maximo = PIXELS_JPEG if jpeg else PIXELS_OUTROS
        if original.width * original.height > maximo:
            raise Recusada(GRANDE)
        if jpeg and dados.count(b"\xff\xda") > VARREDURAS_MAXIMAS:
            raise Recusada(INVALIDA)
        if not jpeg and getattr(original, "is_animated", False):
            raise Recusada(ANIMADA)
        return regravar(original)


def regravar(imagem):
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


def main():
    limitar()
    try:
        saida = abrir(sys.stdin.buffer.read())
    except Recusada as recusa:
        return recusa.args[0]
    except Image.DecompressionBombError:
        return GRANDE
    except Exception:
        # O Pillow levanta erros de vários tipos para arquivo corrompido.
        return INVALIDA
    sys.stdout.buffer.write(saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
