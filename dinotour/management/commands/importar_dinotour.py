"""Traz os sítios e as fotos de uma cópia do Dinotour original.

A pasta é só lida: o banco é aberto para leitura, e nenhum atalho é seguido.
Os vídeos, que lá eram endereços do YouTube, entram depois pelo painel.
"""

import math
import os
import sqlite3
import stat
from contextlib import closing
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify
from PIL import Image

from catalogo import regravar
from config.comum import gravar_com_slug
from contas.permissoes import SECAO_DINOTOUR
from dinotour import servicos
from dinotour.models import DESCRICAO_MAXIMA, Midia, Sitio
from registro.models import Registro

COLUNAS = (
    "name",
    "description",
    "latitude",
    "longitude",
    "youtube_url",
    "photo_filename",
    "image_vr_filename",
)
# Coluna, pasta e tipo de cada foto.
FOTOS = (
    ("photo_filename", "static/uploads", Midia.Tipo.FOTO),
    ("image_vr_filename", "static/vr_uploads", Midia.Tipo.FOTO_360),
)
CORRIGIDOS = {"Vale dos Dionssauros": "Vale dos Dinossauros"}


def _ler(pasta):
    """As linhas da tabela `site`, como dicionários."""
    banco = pasta / "app.db"
    if not banco.is_file():
        raise CommandError(f"Não achei o arquivo app.db em {pasta}.")
    endereco = f"{banco.resolve().as_uri()}?mode=ro"
    # Um banco em modo WAL criaria arquivos ao lado mesmo aberto só para leitura.
    # Sem WAL pendente, `immutable` impede.
    if not Path(f"{banco}-wal").exists():
        endereco += "&immutable=1"
    try:
        with closing(sqlite3.connect(endereco, uri=True)) as conexao:
            conexao.row_factory = sqlite3.Row
            tem = {c["name"] for c in conexao.execute("PRAGMA table_info(site)")}
            if not tem:
                raise CommandError("O app.db não tem a tabela site.")
            faltam = [c for c in COLUNAS if c not in tem]
            if faltam:
                raise CommandError(
                    f"A tabela site não tem a coluna: {', '.join(faltam)}."
                )
            consulta = f"SELECT {', '.join(COLUNAS)} FROM site ORDER BY rowid"
            return [dict(linha) for linha in conexao.execute(consulta)]
    except sqlite3.Error as erro:
        raise CommandError(f"Não deu para ler o app.db: {erro}") from None


def _texto(valor):
    return valor.strip() if isinstance(valor, str) else ""


def _coordenada(valor, limite):
    """Com 6 casas, ou None se for impossível."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numero) or abs(numero) > limite:
        return None
    return Decimal(str(numero)).quantize(Decimal("0.000001"), ROUND_HALF_UP)


def _abrir(pasta, subpasta, nome):
    """O arquivo da foto, ou None se o nome sair da pasta ou for um atalho."""
    if not isinstance(nome, str) or nome != os.path.basename(nome) or "\0" in nome:
        return None
    dentro = (pasta / subpasta).resolve()
    if not dentro.is_relative_to(pasta.resolve()):
        return None
    try:
        # O_NONBLOCK: abrir um "pipe" não trava o comando.
        descritor = os.open(dentro / nome, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    if not stat.S_ISREG(os.fstat(descritor).st_mode):
        os.close(descritor)
        return None
    return os.fdopen(descritor, "rb")


def _preparar(arquivo, tipo):
    """Regrava em JPEG, sem metadados, ou levanta `ValueError` com o motivo.

    O tamanho do arquivo e a metadata 360 não são conferidos: são as fotos que o
    original já publicava. O limite de pixels vale.
    """
    e_360 = tipo == Midia.Tipo.FOTO_360
    try:
        with Image.open(arquivo, formats=regravar.FORMATOS) as imagem:
            largura, altura = imagem.size
            if imagem.format not in ("JPEG", "MPO"):
                maximo = regravar.PIXELS_OUTROS
            else:
                maximo = regravar.PIXELS_360 if e_360 else regravar.PIXELS_JPEG
            if largura * altura > maximo:
                raise ValueError("a imagem tem pixels demais")
            # A mesma folga de 1% do envio pelo painel.
            if e_360 and abs(largura / altura - 2) > 0.02:
                raise ValueError("a foto 360 não tem a proporção de 2 para 1")
            lado = regravar.LADO_MAXIMO_360 if e_360 else regravar.LADO_MAXIMO
            jpeg = regravar.regravar(imagem, lado)
    except ValueError:
        raise
    except Exception:
        # O Pillow levanta erros de vários tipos para arquivo corrompido.
        raise ValueError("não deu para abrir a imagem") from None
    return servicos.medir(jpeg)


class Command(BaseCommand):
    help = "Importa os sítios e as fotos de uma cópia do Dinotour original."

    def add_arguments(self, parser):
        parser.add_argument("pasta", help="Cópia do repositório original.")

    def handle(self, pasta, **opcoes):
        pasta = Path(pasta)
        linhas = _ler(pasta)
        criados = existiam = 0
        vistos, youtube = set(), []
        with servicos.arquivos_de_fotos() as gravar, transaction.atomic():
            for numero, linha in enumerate(linhas, 1):
                sitio = self._sitio(numero, linha)
                if sitio is None:
                    continue
                base = slugify(sitio.nome)[:60] or "sitio"
                if base in vistos:
                    self._avisar(f"{sitio.nome}: linha repetida, pulada.")
                    continue
                vistos.add(base)
                if _texto(linha["youtube_url"]) not in ("", "#"):
                    youtube.append(sitio.nome)
                if Sitio.objects.filter(slug=base).exists():
                    existiam += 1
                    continue
                if Registro.objects.filter(
                    acao=Registro.Acao.EXCLUIU,
                    item=f"Sítio {sitio.nome}",
                    secao__slug=SECAO_DINOTOUR,
                ).exists():
                    self._avisar(
                        f"{sitio.nome}: tinha sido excluído no painel e voltou."
                    )
                gravar_com_slug(sitio, sitio.nome, "sitio")
                criados += 1
                self._fotos(pasta, linha, sitio, gravar)

        self.stdout.write(f"Sítios criados: {criados}. Já existiam: {existiam}.")
        if youtube:
            self.stdout.write(
                "Tinham vídeo no YouTube (envie o arquivo pelo painel): "
                f"{'; '.join(youtube)}."
            )
        self.stdout.write(
            "Antes de publicar, reveja as fotos (rostos, sobretudo de crianças, e "
            "imagens que não são do lugar) e os nomes sem acento."
        )

    def _avisar(self, texto):
        self.stderr.write(texto)

    def _sitio(self, numero, linha):
        """O sítio ainda sem gravar, ou None se a linha não serve."""
        nome = _texto(linha["name"])
        nome = CORRIGIDOS.get(nome, nome)
        descricao = _texto(linha["description"]).replace("\r\n", "\n")
        latitude = _coordenada(linha["latitude"], 90)
        longitude = _coordenada(linha["longitude"], 180)
        if not nome or len(nome) > Sitio._meta.get_field("nome").max_length:
            motivo = "nome vazio ou com mais de 120 caracteres"
        elif len(descricao) > DESCRICAO_MAXIMA:
            motivo = "descrição com mais de 5.000 caracteres"
        elif latitude is None or longitude is None:
            motivo = "coordenada impossível"
        else:
            return Sitio(
                nome=nome,
                descricao=descricao,
                latitude=latitude,
                longitude=longitude,
            )
        self._avisar(f"Linha {numero} ({nome[:120]}) pulada: {motivo}.")
        return None

    def _fotos(self, pasta, linha, sitio, gravar):
        for coluna, subpasta, tipo in FOTOS:
            nome = linha[coluna]
            if not nome:
                continue
            arquivo = _abrir(pasta, subpasta, nome)
            try:
                if arquivo is None:
                    raise ValueError("arquivo inexistente ou nome não aceito")
                with arquivo:
                    pronta = _preparar(arquivo, tipo)
            except ValueError as erro:
                self._avisar(f"{sitio.nome}: entrou sem a foto de {coluna}: {erro}.")
                continue
            gravar(sitio, tipo, servicos.titulo_da_foto(tipo, sitio.nome), pronta)
