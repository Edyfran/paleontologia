"""Sítios, mídias e o envio de vídeo. Quem chama confere a permissão antes.

Ordem das travas: sítio, mídia, pessoa e, por último, o envio. Sítio e mídia são
travados com `no_key`, para não barrar quem só grava uma ligação com eles (o fim
de um envio, que já está com a linha do envio presa).
"""

import io
import logging
import os
import shutil
import uuid
from contextlib import contextmanager, suppress
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import connection, transaction
from django.db.models import F, Sum
from django.utils import timezone
from PIL import Image

from catalogo import imagens
from config.comum import gravar_com_slug, mudancas_para_o_log
from contas.models import Secao
from contas.permissoes import SECAO_DINOTOUR, SECAO_TURISMO
from registro.servicos import registrar
from turismo.models import Local

from . import coordenadas, mp4
from .models import (
    ENVIOS,
    MIDIAS_MAXIMAS,
    PRONTOS,
    TITULO_MAXIMO,
    Envio,
    Midia,
    Sitio,
    Versao,
)

log = logging.getLogger(__name__)

PARTE = 8 * 1024 * 1024
BYTES_DO_VIDEO = 2 * 1024**3
DISCO_LIVRE = 10 * 10**9
ENVIOS_POR_PESSOA = 3
# Um número qualquer, só deste uso.
TRAVA_DO_DISCO = 7_310_010
# Enquanto o envio de outra pessoa anda, ninguém o derruba.
ENVIO_ANDANDO = timedelta(minutes=10)
ENVIO_PARADO = timedelta(hours=24)
_PEDACO = 256 * 1024

DEMAIS = f"Cada sítio tem no máximo {MIDIAS_MAXIMAS} mídias, entre fotos e vídeos."


class SitioMudou(Exception):
    """Outra pessoa mudou o sítio depois que o formulário foi aberto."""


class Recusa(Exception):
    """Uma recusa do envio, com o status da resposta e o que mais ela leva."""

    def __init__(self, mensagem, status=400, **extra):
        super().__init__(mensagem)
        self.status = status
        self.corpo = {"erro": mensagem, **extra}


def _registrar(quem, acao, sitio, detalhe=""):
    secao = Secao.objects.get(slug=SECAO_DINOTOUR)
    registrar(quem, acao, f"Sítio {sitio.nome}", secao=secao, detalhe=detalhe)


# Sítios.


def detalhe_da_exclusao(slug):
    """`importar_dinotour` o procura no log, para não trazer o sítio de volta."""
    return f"identificador: {slug}"


def _travar_sitio(pk):
    """Levanta `Sitio.DoesNotExist`."""
    return Sitio.objects.select_for_update(no_key=True).get(pk=pk)


def criar_sitio(quem, dados, fotos=()):
    """Cria o sítio e as fotos dele: ou tudo é gravado, ou nada.

    `fotos` são trios (campo do formulário, tipo, arquivo). Levanta
    `ValidationError` com os motivos separados por campo.
    """
    prontas, erros = [], {}
    # Fora da transação: é demorado.
    for campo, tipo, arquivo in fotos:
        try:
            prontas.append((tipo, preparar_foto(tipo, arquivo)))
        except ValidationError as erro:
            erros[campo] = erro.messages
    if erros:
        raise ValidationError(erros)
    with arquivos_de_fotos() as gravar, transaction.atomic():
        sitio = gravar_com_slug(Sitio(**dados), dados["nome"], "sitio")
        _registrar(quem, "criou", sitio)
        for tipo, pronta in prontas:
            titulo = titulo_da_foto(tipo, sitio.nome)
            gravar(sitio, tipo, titulo, pronta)
            _registrar_foto(quem, sitio, tipo, titulo)
    return sitio


@transaction.atomic
def alterar_sitio(pk, quem, dados, versao=None):
    """`versao` é a que o formulário leu.

    Uma aba antiga mostraria de novo as coordenadas que alguém acabou de ocultar.
    """
    sitio = _travar_sitio(pk)
    if versao is not None and versao != sitio.versao:
        raise SitioMudou
    campos = [c for c, valor in dados.items() if getattr(sitio, c) != valor]
    if not campos:
        return
    for campo in campos:
        setattr(sitio, campo, dados[campo])
    sitio.versao += 1
    sitio.save(update_fields=[*campos, "versao"])
    _registrar(quem, "alterou", sitio, mudancas_para_o_log(sitio, campos))


def _ocultar(item):
    item.ocultar_coordenadas = True
    item.versao += 1
    item.save(update_fields=["ocultar_coordenadas", "versao"])
    return mudancas_para_o_log(item, ["ocultar_coordenadas"])


def manter_sitio_escondido(pk, quem):
    """Antes de um local deixar o sítio: a opção do sítio passa a escondê-lo.

    Sem isso, desfazer a ligação mostraria o que só o local escondia. Devolve o
    nome do sítio se a opção dele precisou ser ligada, ou vazio.
    """
    sitio = _travar_sitio(pk)
    if sitio.ocultar_coordenadas or not coordenadas.sitio_oculto(pk):
        return ""
    _registrar(quem, "alterou", sitio, _ocultar(sitio))
    return sitio.nome


def _manter_locais_escondidos(sitio, quem):
    """O mesmo para os locais, antes de o sítio ser excluído. Devolve os nomes."""
    if not coordenadas.sitio_oculto(sitio.pk):
        return []
    nomes = []
    turismo = Secao.objects.get(slug=SECAO_TURISMO)
    locais = Local.objects.select_for_update().order_by("pk")
    for local in locais.filter(sitio=sitio, ocultar_coordenadas=False):
        detalhe = _ocultar(local)
        registrar(
            quem, "alterou", f"Local {local.nome}", secao=turismo, detalhe=detalhe
        )
        nomes.append(local.nome)
    return nomes


def _travar_envios(**filtro):
    """Espera a parte que estiver sendo gravada."""
    return list(Envio.objects.select_for_update().filter(**filtro))


@transaction.atomic
def excluir_sitio(pk, quem):
    """Devolve o nome e os locais em que a opção de ocultar foi ligada.

    Os arquivos são apagados pelos sinais em `models.py`, depois do commit.
    """
    sitio = _travar_sitio(pk)
    midias = list(sitio.midias.select_for_update(no_key=True).values_list("pk"))
    _travar_envios(midia__in=[pk for (pk,) in midias])
    escondidos = _manter_locais_escondidos(sitio, quem)
    _registrar(quem, "excluiu", sitio, detalhe_da_exclusao(sitio.slug))
    nome = sitio.nome
    sitio.delete()
    return nome, escondidos


# Mídias.


def _conferir_quantidade(sitio_pk):
    if Midia.objects.filter(sitio_id=sitio_pk).count() >= MIDIAS_MAXIMAS:
        raise ValidationError(DEMAIS)


@transaction.atomic
def criar_video(sitio_pk, quem, titulo):
    sitio = _travar_sitio(sitio_pk)
    _conferir_quantidade(sitio_pk)
    midia = Midia.objects.create(sitio=sitio, tipo=Midia.Tipo.VIDEO, titulo=titulo)
    _registrar(quem, "alterou", sitio, f"vídeo criado: {titulo}")
    return midia


# Fotos.


def titulo_da_foto(tipo, nome):
    """O título de quem não digitou um, como no cadastro em uma tela."""
    inicio = "Vista em 360 graus de" if tipo == Midia.Tipo.FOTO_360 else "Foto de"
    return f"{inicio} {nome}"[:TITULO_MAXIMO]


def medir(jpeg):
    """O JPEG já regravado, com a largura e a altura dele."""
    with Image.open(io.BytesIO(jpeg)) as imagem:
        return jpeg, *imagem.size


def preparar_foto(tipo, arquivo):
    """Levanta `ValidationError`. Demorado: chame fora de transação."""
    e_360 = tipo == Midia.Tipo.FOTO_360
    return medir((imagens.processar_360 if e_360 else imagens.processar)(arquivo))


@contextmanager
def arquivos_de_fotos():
    """Dá a função que grava uma foto preparada. Na falha, apaga os arquivos.

    A transação precisa ficar dentro deste bloco.
    """
    armazenamento = Midia._meta.get_field("arquivo").storage
    nomes = []

    def gravar(sitio, tipo, titulo, pronta):
        jpeg, largura, altura = pronta
        nomes.append(f"{PRONTOS}/{uuid.uuid4().hex}.jpg")
        Midia.objects.create(
            sitio=sitio,
            tipo=tipo,
            titulo=titulo,
            arquivo=armazenamento.save(nomes[-1], ContentFile(jpeg)),
            largura=largura,
            altura=altura,
        )

    try:
        yield gravar
    except BaseException:
        for nome in nomes:
            if not Midia.objects.filter(arquivo=nome).exists():
                armazenamento.delete(nome)
        raise


def _registrar_foto(quem, sitio, tipo, titulo):
    rotulo = "foto 360" if tipo == Midia.Tipo.FOTO_360 else "foto"
    _registrar(quem, "alterou", sitio, f"{rotulo} enviada: {titulo}")


def enviar_foto(sitio_pk, quem, titulo, tipo, arquivo):
    """Levanta `ValidationError` ou `Sitio.DoesNotExist`."""
    _conferir_quantidade(sitio_pk)
    # Fora da transação: é demorado.
    pronta = preparar_foto(tipo, arquivo)
    with arquivos_de_fotos() as gravar, transaction.atomic():
        sitio = _travar_sitio(sitio_pk)
        _conferir_quantidade(sitio_pk)
        gravar(sitio, tipo, titulo, pronta)
        _registrar_foto(quem, sitio, tipo, titulo)


def _travar_midia(pk):
    """Levanta `Midia.DoesNotExist`."""
    return Midia.objects.select_for_update(no_key=True).get(pk=pk)


@transaction.atomic
def alterar_titulo(pk, quem, titulo):
    midia = _travar_midia(pk)
    if midia.titulo == titulo:
        return
    midia.titulo = titulo
    midia.save(update_fields=["titulo"])
    _registrar(quem, "alterou", midia.sitio, f"título alterado: {titulo}")


@transaction.atomic
def excluir_midia(pk, quem):
    midia = _travar_midia(pk)
    _travar_envios(midia=midia)
    _registrar(quem, "alterou", midia.sitio, f"mídia excluída: {midia.titulo}")
    sitio_pk, titulo = midia.sitio_id, midia.titulo
    midia.delete()
    return sitio_pk, titulo


@transaction.atomic
def excluir_versao(pk, quem):
    versao = Versao.objects.select_for_update().get(pk=pk)
    midia = versao.midia
    detalhe = f"versão excluída: {midia.titulo} ({versao.get_classe_display()})"
    _registrar(quem, "alterou", midia.sitio, detalhe)
    versao.delete()
    return midia


# O envio do vídeo, em partes.


def apagar_parados():
    """Apaga, linha e arquivo, o envio sem parte nova há um dia."""
    limite = timezone.now() - ENVIO_PARADO
    with transaction.atomic():
        parados = Envio.objects.select_for_update(skip_locked=True).filter(
            atualizado_em__lt=limite
        )
        for envio in parados:
            envio.delete()


def _no_disco(envio):
    try:
        return envio.caminho.stat().st_size
    except FileNotFoundError:
        return 0


def _acertar(envio):
    """O banco nunca conta mais do que o disco tem. O que sobra é cortado depois."""
    tem = _no_disco(envio)
    if tem >= envio.recebido:
        return False
    envio.recebido = tem
    envio.save(update_fields=["recebido", "atualizado_em"])
    return True


def _conferir_disco(falta, menos=None):
    """`falta` é o que este envio ainda vai gravar. `menos` é o próprio envio."""
    # Um envio por vez faz esta conta, senão dois contariam com o mesmo espaço.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [TRAVA_DO_DISCO])
    outros = Envio.objects.exclude(pk=menos).aggregate(
        falta=Sum(F("tamanho") - F("recebido"))
    )
    falta += outros["falta"] or 0
    pasta = Path(settings.MEDIA_ROOT) / ENVIOS
    pasta.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(pasta).free - falta < DISCO_LIVRE:
        raise Recusa(
            "O servidor não tem espaço em disco para este vídeo. Avise quem cuida "
            "do servidor."
        )


def comecar(midia_pk, quem, tamanho, marca=""):
    """Começa ou retoma. Levanta `Recusa` ou `Midia.DoesNotExist`."""
    if tamanho > BYTES_DO_VIDEO:
        raise Recusa("O vídeo passa de 2 GB, que é o limite de cada arquivo.")
    apagar_parados()
    with transaction.atomic():
        midia = _travar_midia(midia_pk)
        if midia.tipo != Midia.Tipo.VIDEO:
            raise Recusa("Esta mídia não é um vídeo.")
        # Uma pessoa começa um envio de cada vez, para o limite valer.
        get_user_model().objects.select_for_update(no_key=True).get(pk=quem.pk)
        envio = Envio.objects.select_for_update().filter(midia=midia).first()
        if envio and (envio.quem_id, envio.tamanho, envio.marca) == (
            quem.pk,
            tamanho,
            marca,
        ):
            _acertar(envio)
            _conferir_disco(tamanho - envio.recebido, menos=envio.pk)
            envio.save(update_fields=["atualizado_em"])
            return envio
        if envio:
            andando = timezone.now() - envio.atualizado_em < ENVIO_ANDANDO
            if envio.quem_id != quem.pk and andando:
                raise Recusa(
                    "Outra pessoa está enviando este vídeo. Espere terminar ou "
                    "cancele o envio dela.",
                    409,
                )
            envio.delete()
        if Envio.objects.filter(quem=quem).count() >= ENVIOS_POR_PESSOA:
            raise Recusa(
                f"Você já tem {ENVIOS_POR_PESSOA} envios abertos. Termine ou cancele "
                "um deles."
            )
        _conferir_disco(tamanho)
        return Envio.objects.create(
            midia=midia, quem=quem, tamanho=tamanho, marca=marca
        )


def _escrever(caminho, inicio, fluxo, quantos):
    """Grava `quantos` bytes a partir de `inicio`, ou deixa o arquivo como estava."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    descritor = os.open(caminho, os.O_WRONLY | os.O_CREAT, 0o644)
    with os.fdopen(descritor, "wb") as arquivo:
        # Corta o que uma queda possa ter deixado além do que o banco conta.
        arquivo.truncate(inicio)
        arquivo.seek(inicio)
        falta = quantos
        try:
            while falta:
                pedaco = fluxo.read(min(falta, _PEDACO))
                if not pedaco:
                    raise Recusa("A parte chegou incompleta.", recebido=inicio)
                arquivo.write(pedaco)
                falta -= len(pedaco)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        except BaseException:
            with suppress(OSError):
                arquivo.truncate(inicio)
            raise


def _sincronizar_pasta(pasta):
    """Para o nome novo do arquivo sobreviver a uma queda de energia."""
    with suppress(OSError):
        descritor = os.open(pasta, os.O_RDONLY)
        try:
            os.fsync(descritor)
        finally:
            os.close(descritor)


def receber(envio_pk, quem, inicio, fluxo, quantos):
    """Grava uma parte e, na última, publica o vídeo.

    Devolve (recebido, classe), com `classe` só quando o vídeo ficou pronto.
    Levanta `Recusa` ou `Envio.DoesNotExist`.
    """
    final = nome = parte = None
    try:
        # A recusa é levantada depois do bloco, para o que ela grava valer.
        with transaction.atomic():
            envio = (
                Envio.objects.select_for_update(skip_locked=True)
                .filter(pk=envio_pk)
                .first()
            )
            if envio is None:
                outro = Envio.objects.get(pk=envio_pk)
                raise Recusa(
                    "Outra parte deste envio ainda está sendo gravada.",
                    409,
                    recebido=outro.recebido,
                )
            if envio.quem_id != quem.pk:
                raise Recusa("Só quem começou o envio manda as partes.", 403)
            acertado = _acertar(envio)
            if acertado or inicio != envio.recebido:
                recusa = Recusa(
                    "O envio está em outro ponto.", 409, recebido=envio.recebido
                )
            elif quantos > PARTE:
                recusa = Recusa("A parte passa de 8 MB.", 413)
            elif not 0 < quantos <= envio.tamanho - envio.recebido:
                recusa = Recusa("A parte passa do tamanho combinado para o arquivo.")
            else:
                recusa = None
                parte = envio.caminho
                _escrever(parte, inicio, fluxo, quantos)
                envio.recebido += quantos
                envio.save(update_fields=["recebido", "atualizado_em"])
            if recusa is None and envio.recebido == envio.tamanho:
                total = envio.tamanho
                try:
                    lido, classe = _conferir_video(envio)
                except ValidationError as erro:
                    envio.delete()
                    recusa = Recusa(" ".join(erro.messages))
                else:
                    nome = f"{PRONTOS}/{uuid.uuid4().hex}.mp4"
                    final = Path(settings.MEDIA_ROOT) / nome
                    final.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(parte, final)
                    _sincronizar_pasta(final.parent)
                    midia = envio.midia
                    Versao.objects.create(
                        midia=midia,
                        classe=classe,
                        arquivo=nome,
                        bytes=total,
                        **lido,
                    )
                    detalhe = f"vídeo enviado: {midia.titulo} ({classe.label})"
                    _registrar(quem, "alterou", midia.sitio, detalhe)
                    envio.delete()
                    return total, classe
        if recusa:
            raise recusa
        return envio.recebido, None
    except BaseException:
        # O banco voltou atrás: o arquivo volta a ser o envio em andamento.
        if (
            final
            and final.exists()
            and not Versao.objects.filter(arquivo=nome).exists()
        ):
            try:
                os.replace(final, parte)
            except OSError:
                log.exception("Não deu para devolver o envio ao lugar.")
                final.unlink(missing_ok=True)
        raise


def _conferir_video(envio):
    lido = mp4.conferir(envio.caminho)
    classe = Versao.classe_da_largura(lido["largura"])
    if Versao.objects.filter(midia_id=envio.midia_id, classe=classe).exists():
        raise ValidationError(
            f"Este vídeo já tem a versão {classe.label}. Exclua a anterior antes de "
            "enviar outra."
        )
    return lido, classe


@transaction.atomic
def cancelar(envio_pk):
    """Levanta `Envio.DoesNotExist`."""
    Envio.objects.select_for_update().get(pk=envio_pk).delete()
