"""Confere o MP4 enviado lendo só a estrutura, sem abrir a imagem.

Só o `moov` é lido inteiro para a memória. O arquivo não é alterado.
"""

import os
import re

from django.core.exceptions import ValidationError

LARGURA_MAXIMA = 8192
MOOV_MAXIMO = 64 * 1024 * 1024
FORA_DO_MDAT = 64 * 1024 * 1024
NIVEIS_MAXIMOS = 10
CAIXAS_MAXIMAS = 10_000
_XML_MAXIMO = 64 * 1024
_PEDACO = 1024 * 1024
_EMENDA = 256

CODECS = (b"avc1", b"avc3", b"hvc1", b"hev1", b"vp09", b"av01")
_UUID_V1 = bytes.fromhex("ffcc8263f8554a938814587a02521fdd")
# Procuradas em minúsculas e sem os zeros, para achar também o texto em UTF-16.
_MARCAS_DE_LOCAL = (
    b"\xa9xyz",
    b"loci",
    b"quicktime.location",
    b"gpslat",
    b"gpslon",
    b"latitude",
    b"longitude",
)
# "-06.7591-038.2314" (ISO 6709) e "-6.7591, -38.2314".
_PAR_DE_COORDENADAS = re.compile(
    rb"[+-]\d{2,3}\.\d{3,12}[+-]\d{2,3}\.\d{3,12}"
    rb"|\d{1,3}\.\d{4,12}\s{0,4}[,;]\s{0,4}[+-]?\d{1,3}\.\d{4,12}"
)
# Na dúvida, o vídeo pode trazer a localização. Câmeras a gravam em legendas, em
# faixas próprias e em caixas próprias: só o que está aqui não levanta dúvida.
_FAIXAS_COMUNS = (b"vide", b"soun", b"tmcd")
_TOPO_COMUM = (
    *(b"ftyp", b"styp", b"moov", b"moof", b"mfra", b"sidx", b"pdin"),
    *(b"free", b"skip", b"wide"),
)
_UDTA_COMUM = (
    *(b"meta", b"name", b"free", b"cprt", b"titl"),
    *(b"\xa9too", b"\xa9swr", b"\xa9enc", b"\xa9nam", b"\xa9cpy"),
    *(b"\xa9day", b"\xa9mak", b"\xa9mod"),
)
_UUID_XMP = bytes.fromhex("be7acfcb97a942e89c71999491e3afac")
# Caixas que só guardam outras caixas.
_PASTAS = {
    b"moov",
    b"trak",
    b"mdia",
    b"minf",
    b"stbl",
    b"udta",
    b"meta",
    b"dinf",
    b"edts",
    b"mvex",
    b"sv3d",
    b"proj",
}

_NAO_MP4 = "Este arquivo não é um vídeo MP4. Envie o vídeo em MP4."
_QUEBRADO = (
    "O arquivo MP4 está cortado ou corrompido. Exporte o vídeo de novo e envie outra "
    "vez."
)
_SEM_360 = (
    "O vídeo não tem a metadata de 360 graus. Exporte-o como vídeo 360 "
    "equirretangular, ou ponha a metadata com o Spatial Media Metadata Injector, do "
    "Google, e envie de novo."
)
_PROJECAO = "O vídeo 360 precisa ser equirretangular e cobrir a volta inteira."
_3D = "Vídeo 3D (estereoscópico) não é aceito. Envie o vídeo em 2D."


def _recusar(motivo=_QUEBRADO):
    raise ValidationError(motivo)


def _numero(dados, inicio, bytes_=4):
    trecho = dados[inicio : inicio + bytes_]
    if len(trecho) != bytes_:
        _recusar()
    return int.from_bytes(trecho, "big")


class _Caixa:
    def __init__(self, tipo, dados):
        self.tipo = tipo
        self.dados = dados  # o conteúdo, sem o cabeçalho
        self.filhas = []

    def todas(self, tipo):
        return [c for c in self.filhas if c.tipo == tipo]

    def uma(self, *caminho):
        atual = self
        for tipo in caminho:
            atual = next(iter(atual.todas(tipo)), None)
            if atual is None:
                return None
        return atual


class _Leitor:
    """Monta a árvore do `moov`, com os limites."""

    def __init__(self):
        self.caixas = 0

    def contar(self):
        self.caixas += 1
        if self.caixas > CAIXAS_MAXIMAS:
            _recusar("O arquivo MP4 tem caixas demais. Exporte o vídeo de novo.")

    def filhas(self, dados, nivel):
        achadas, inicio = [], 0
        while inicio < len(dados):
            resto = len(dados) - inicio
            # O QuickTime pode fechar uma lista com zeros.
            if resto < 8:
                if any(dados[inicio:]):
                    _recusar()
                break
            tamanho, cabecalho = _numero(dados, inicio), 8
            if tamanho == 1:
                tamanho, cabecalho = _numero(dados, inicio + 8, 8), 16
            if not cabecalho <= tamanho <= resto:
                _recusar()
            tipo = bytes(dados[inicio + 4 : inicio + 8])
            achadas.append(
                self.caixa(tipo, dados[inicio + cabecalho : inicio + tamanho], nivel)
            )
            inicio += tamanho
        return achadas

    def caixa(self, tipo, dados, nivel):
        self.contar()
        if nivel > NIVEIS_MAXIMOS:
            _recusar("O arquivo MP4 tem caixas aninhadas demais.")
        caixa = _Caixa(tipo, dados)
        if tipo in _PASTAS:
            # No ISO, `meta` começa com versão e marcas. No QuickTime, não.
            pular = 4 if tipo == b"meta" and bytes(dados[4:8]) != b"hdlr" else 0
            caixa.filhas = self.filhas(dados[pular:], nivel + 1)
        elif tipo == b"stsd":
            caixa.filhas = self.filhas(dados[8:], nivel + 1)
            if len(caixa.filhas) != _numero(dados, 4):
                _recusar()
        return caixa


def _topo(arquivo, total, leitor):
    """(tipo, início do conteúdo, tamanho do conteúdo) das caixas de fora."""
    inicio = 0
    while inicio < total:
        arquivo.seek(inicio)
        cabeca = arquivo.read(16)
        if len(cabeca) < 8:
            _recusar()
        tamanho, tipo, cabecalho = _numero(cabeca, 0), cabeca[4:8], 8
        if tamanho == 1:
            tamanho, cabecalho = _numero(cabeca, 8, 8), 16
        elif tamanho == 0:
            # "Até o fim do arquivo". Só onde os programas de fato usam.
            if tipo not in (b"mdat", b"free", b"skip"):
                _recusar()
            tamanho = total - inicio
        if not cabecalho <= tamanho <= total - inicio:
            _recusar()
        leitor.contar()
        yield tipo, inicio + cabecalho, tamanho - cabecalho
        inicio += tamanho


def _marcado(dados):
    # Sem os zeros, o texto em UTF-16 fica igual ao comum.
    texto = dados.replace(b"\0", b"").lower()
    return (
        any(marca in texto for marca in _MARCAS_DE_LOCAL)
        or _PAR_DE_COORDENADAS.search(texto) is not None
    )


def _uuid_estranho(dados):
    return bytes(dados[:16]) not in (_UUID_V1, _UUID_XMP)


def _procurar_local(arquivo, tipo, inicio, tamanho):
    """Em uma caixa de fora que não é `moov` nem `mdat`."""
    if tipo not in _TOPO_COMUM and tipo not in (b"uuid", b"meta"):
        return True
    arquivo.seek(inicio)
    if tipo == b"uuid" and _uuid_estranho(arquivo.read(min(tamanho, 16))):
        return True
    arquivo.seek(inicio)
    sobra = b""
    while tamanho > 0:
        pedaco = arquivo.read(min(tamanho, _PEDACO))
        if not pedaco:
            break
        tamanho -= len(pedaco)
        if _marcado(sobra + pedaco):
            return True
        # Uma marca pode ficar dividida entre dois pedaços.
        sobra = pedaco[-_EMENDA:]
    return False


def _caixa_estranha(caixa):
    """Alguma caixa em `udta` ou `uuid` que o portal não conhece."""
    for filha in caixa.filhas:
        if caixa.tipo == b"udta" and filha.tipo not in _UDTA_COMUM:
            return True
        if filha.tipo == b"uuid" and _uuid_estranho(filha.dados):
            return True
        if _caixa_estranha(filha):
            return True
    return False


def conferir(caminho):
    """Devolve `largura`, `altura`, `codec`, `duracao` e `tem_local`.

    Levanta `ValidationError` com o motivo.
    """
    leitor = _Leitor()
    with open(caminho, "rb") as arquivo:
        total = os.fstat(arquivo.fileno()).st_size
        arquivo.seek(4)
        if arquivo.read(4) != b"ftyp":
            _recusar(_NAO_MP4)
        moov, mdat, tem_local, fora = None, False, False, 0
        for tipo, inicio, tamanho in _topo(arquivo, total, leitor):
            if tipo == b"mdat":
                mdat = True
            elif tipo == b"moov":
                if moov is not None:
                    _recusar()
                if tamanho > MOOV_MAXIMO:
                    _recusar("O índice (moov) do vídeo passa de 64 MB.")
                arquivo.seek(inicio)
                moov = arquivo.read(tamanho)
            else:
                fora += tamanho
                if fora > FORA_DO_MDAT:
                    _recusar(
                        "O arquivo tem mais de 64 MB que não são vídeo. Exporte-o "
                        "de novo."
                    )
                tem_local = tem_local or _procurar_local(arquivo, tipo, inicio, tamanho)
    if moov is None or not mdat:
        _recusar(
            "O vídeo está incompleto: falta o índice (moov) ou os dados (mdat). "
            "Exporte-o de novo."
        )
    tem_local = tem_local or _marcado(moov)
    raiz = _Caixa(b"moov", memoryview(moov))
    raiz.filhas = leitor.filhas(raiz.dados, 2)
    tem_local = tem_local or _caixa_estranha(raiz)

    videos = []
    for trak in raiz.todas(b"trak"):
        hdlr = trak.uma(b"mdia", b"hdlr")
        if hdlr is None:
            _recusar()
        manipulador = bytes(hdlr.dados[8:12])
        stsd = trak.uma(b"mdia", b"minf", b"stbl", b"stsd")
        entradas = stsd.filhas if stsd else []
        if manipulador not in _FAIXAS_COMUNS:
            tem_local = True
        if manipulador == b"vide":
            videos.append((trak, entradas))
    if len(videos) != 1:
        _recusar("O arquivo precisa ter uma faixa de vídeo, e só uma.")

    trak, entradas = videos[0]
    if len(entradas) != 1:
        _recusar()
    entrada = entradas[0]
    if entrada.tipo not in CODECS:
        _recusar(
            "Formato de vídeo não aceito. Use H.264, H.265, VP9 ou AV1 dentro de MP4."
        )
    largura, altura = _numero(entrada.dados, 24, 2), _numero(entrada.dados, 26, 2)
    if not largura or not altura:
        _recusar()
    if largura > LARGURA_MAXIMA:
        _recusar("O vídeo pode ter no máximo 8192 pixels de largura.")
    # 78 bytes fixos, e depois vêm as caixas da descrição (nível 7 do arquivo).
    entrada.filhas = leitor.filhas(entrada.dados[78:], 8)
    _conferir_360(trak, entrada)
    return {
        "largura": largura,
        "altura": altura,
        "codec": _codec(entrada),
        "duracao": _duracao(raiz),
        "tem_local": tem_local,
    }


def _conferir_360(trak, entrada):
    """Os dois formatos de metadata do Google: V2 (`sv3d`) e V1 (XML)."""
    for st3d in entrada.todas(b"st3d"):
        if _numero(st3d.dados, 4, 1):
            _recusar(_3D)

    v2 = False
    for sv3d in entrada.todas(b"sv3d"):
        proj = sv3d.uma(b"proj")
        if proj is None or proj.uma(b"cbmp") or proj.uma(b"mshp"):
            _recusar(_PROJECAO)
        equi = proj.uma(b"equi")
        # Depois da versão e das marcas, os cortes dos quatro lados.
        if equi is None or len(equi.dados) < 20 or any(equi.dados[4:20]):
            _recusar(_PROJECAO)
        v2 = True

    v1 = False
    for uuid in trak.todas(b"uuid"):
        if bytes(uuid.dados[:16]) != _UUID_V1:
            continue
        # Lido como texto: nenhuma entidade é aberta.
        xml = bytes(uuid.dados[16 : 16 + _XML_MAXIMO]).decode("utf-8", "replace")
        if _valor(xml, "StereoMode") not in (None, "mono"):
            _recusar(_3D)
        if _valor(xml, "Spherical") == "true":
            if _valor(xml, "ProjectionType") != "equirectangular":
                _recusar(_PROJECAO)
            v1 = True
    if not (v1 or v2):
        _recusar(_SEM_360)


def _valor(xml, nome):
    achado = re.search(rf"<GSpherical:{nome}>([^<]*)<", xml)
    return achado[1].strip() if achado else None


def _duracao(raiz):
    mvhd = raiz.uma(b"mvhd")
    if mvhd is None:
        _recusar()
    largo = _numero(mvhd.dados, 0, 1) == 1
    escala = _numero(mvhd.dados, 20 if largo else 12)
    tempo = _numero(mvhd.dados, 24 if largo else 16, 8 if largo else 4)
    if not escala:
        _recusar()
    return tempo / escala


def _codec(entrada):
    """O nome que o navegador entende, como `avc1.640034` (RFC 6381)."""
    nome = entrada.tipo.decode()
    configuracao = {b"avc1": b"avcC", b"avc3": b"avcC", b"vp09": b"vpcC"}
    configuracao |= {b"hvc1": b"hvcC", b"hev1": b"hvcC", b"av01": b"av1C"}
    caixa = entrada.uma(configuracao[entrada.tipo])
    d = bytes(caixa.dados[:16]) if caixa else b""
    if nome.startswith("avc") and len(d) >= 4:
        return f"{nome}.{d[1:4].hex().upper()}"
    if nome in ("hvc1", "hev1") and len(d) >= 13:
        espaco = ("", "A", "B", "C")[d[1] >> 6]
        # As marcas de compatibilidade vão com os bits ao contrário.
        marcas = int(f"{int.from_bytes(d[2:6], 'big'):032b}"[::-1], 2)
        nivel = f"{'H' if d[1] & 0x20 else 'L'}{d[12]}"
        partes = [nome, f"{espaco}{d[1] & 0x1F}", f"{marcas:X}", nivel]
        partes += [f"{b:02X}" for b in d[6:12].rstrip(b"\0")]
        return ".".join(partes)[:40]
    if nome == "vp09" and len(d) >= 7:
        return f"{nome}.{d[4]:02d}.{d[5]:02d}.{d[6] >> 4:02d}"
    # A primeira posição do av1C é sempre 0x81.
    if nome == "av01" and len(d) >= 3 and d[0] == 0x81:
        bits = 12 if d[2] & 0x20 else 10 if d[2] & 0x40 else 8
        camada = "H" if d[2] & 0x80 else "M"
        return f"{nome}.{d[1] >> 5}.{d[1] & 0x1F:02d}{camada}.{bits:02d}"
    return nome
