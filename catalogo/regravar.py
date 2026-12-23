"""Regrava uma imagem em JPEG. Roda em um processo separado, com limites.

Lê a imagem na entrada padrão e escreve o JPEG na saída padrão. Com o argumento
`360`, trata de uma foto panorâmica; com `360-sem-metadata`, dispensa a metadata, para
quem já sabe que a foto é 360. Com `miniatura`, escreve o tamanho do JPEG em
4 bytes, o JPEG e a miniatura dele. Se recusar, sai com um dos códigos abaixo.
Não depende do Django, para começar depressa.
"""

import io
import re
import sys

from PIL import Image, ImageCms, ImageOps

GRANDE, ANIMADA, INVALIDA = 10, 11, 12
SEM_360, PROPORCAO, CORTADA = 13, 14, 15

FORMATOS = ("JPEG", "PNG", "WEBP")
PIXELS_JPEG = 60_000_000
# PNG e WebP são abertos inteiros na memória, no tamanho original.
PIXELS_OUTROS = 25_000_000
# Cada varredura refaz a imagem inteira. Uma foto progressiva tem cerca de 10.
VARREDURAS_MAXIMAS = 30
LADO_MAXIMO = 2000
LADO_DA_MINIATURA = 640
PIXELS_360 = 80_000_000
LADO_MAXIMO_360 = 6000
SEGUNDOS_DE_CPU_360 = 30

SEGUNDOS_DE_CPU = 10
MEMORIA = 1024 * 1024 * 1024


class Recusada(Exception):
    pass


def limitar(segundos):
    try:
        import resource
    except ImportError:  # Windows: só na máquina de quem desenvolve.
        return
    resource.setrlimit(resource.RLIMIT_CPU, (segundos, segundos))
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


def regravar(imagem, lado=LADO_MAXIMO):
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
    imagem.thumbnail((lado, lado))
    imagem = ImageOps.exif_transpose(imagem)
    transparencia = None
    if imagem.mode in ("RGBA", "LA"):
        transparencia = imagem.getchannel("A")
        imagem = imagem.convert(imagem.mode[:-1])
    # Imagem nova: nenhum metadado da original vai junto.
    saida = Image.new("RGB", imagem.size, "white")
    saida.paste(_em_srgb(imagem, perfil), mask=transparencia)
    return _jpeg(saida)


def _jpeg(imagem):
    destino = io.BytesIO()
    imagem.save(destino, "JPEG", quality=85)
    return destino.getvalue()


def com_miniatura(jpeg):
    """Recebe o JPEG já regravado, que não tem metadados."""
    with Image.open(io.BytesIO(jpeg)) as imagem:
        imagem.thumbnail((LADO_DA_MINIATURA, LADO_DA_MINIATURA))
        return len(jpeg).to_bytes(4, "big") + jpeg + _jpeg(imagem)


def abrir_360(dados):
    """Só JPEG equirretangular, da esfera inteira, com a metadata GPano."""
    with Image.open(io.BytesIO(dados), formats=("JPEG",)) as original:
        largura, altura = original.size
        if largura * altura > PIXELS_360:
            raise Recusada(GRANDE)
        if dados.count(b"\xff\xda") > VARREDURAS_MAXIMAS:
            raise Recusada(INVALIDA)
        xmp = original.info.get("xmp", b"").decode("utf-8", "replace")
        if _gpano(xmp, "ProjectionType") != "equirectangular":
            raise Recusada(SEM_360)
        # Folga de 1% sobre o 2 para 1.
        if abs(largura / altura - 2) > 0.02:
            raise Recusada(PROPORCAO)
        cortes = (
            ("CroppedAreaImageWidthPixels", _gpano(xmp, "FullPanoWidthPixels")),
            ("CroppedAreaImageHeightPixels", _gpano(xmp, "FullPanoHeightPixels")),
            ("CroppedAreaLeftPixels", "0"),
            ("CroppedAreaTopPixels", "0"),
        )
        for nome, esperado in cortes:
            valor = _gpano(xmp, nome)
            if valor is not None and esperado is not None and valor != esperado:
                raise Recusada(CORTADA)
        return regravar(original, LADO_MAXIMO_360)


def abrir_360_sem_metadata(dados):
    """Em qualquer formato aceito. Só a proporção diz que a foto é 360."""
    with Image.open(io.BytesIO(dados), formats=FORMATOS) as original:
        largura, altura = original.size
        jpeg = original.format in ("JPEG", "MPO")
        if largura * altura > (PIXELS_360 if jpeg else PIXELS_OUTROS):
            raise Recusada(GRANDE)
        if jpeg and dados.count(b"\xff\xda") > VARREDURAS_MAXIMAS:
            raise Recusada(INVALIDA)
        if not jpeg and getattr(original, "is_animated", False):
            raise Recusada(ANIMADA)
        if abs(largura / altura - 2) > 0.02:
            raise Recusada(PROPORCAO)
        return regravar(original, LADO_MAXIMO_360)


def _gpano(xmp, nome):
    """O valor escrito como atributo ou como elemento. Lido como texto."""
    achado = re.search(rf"""GPano:{nome}(?:\s*=\s*["']([^"']*)["']|>([^<]*)<)""", xmp)
    return (achado[1] or achado[2] or "").strip() if achado else None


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
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    tratar = {"360": abrir_360, "360-sem-metadata": abrir_360_sem_metadata}
    limitar(SEGUNDOS_DE_CPU_360 if modo in tratar else SEGUNDOS_DE_CPU)
    try:
        saida = tratar.get(modo, abrir)(sys.stdin.buffer.read())
        if modo == "miniatura":
            saida = com_miniatura(saida)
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
