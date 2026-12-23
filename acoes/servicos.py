"""Ações das áreas, fotos e infográfico. Quem chama confere a permissão antes.

Ordem das travas: a ação e, depois, as fotos dela. Quem grava, confirma, publica
ou exclui trava a ação primeiro, e por isso essas coisas acontecem uma por vez.
"""

import time
from collections import Counter
from contextlib import suppress
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import DatabaseError, transaction
from django.utils import timezone

from catalogo import imagens
from config.comum import gravar_com_slug
from contas.models import Secao
from registro.models import Registro
from registro.servicos import registrar

from . import borrao, rostos
from .models import (
    FOTOS_MAXIMAS,
    FOTOS_POR_ENVIO,
    PRONTAS,
    RASCUNHO,
    Acao,
    Foto,
    Numero,
    nome_no_disco,
)

VALIDADE_DO_RASCUNHO = timedelta(hours=24)
VALIDADE_DA_SOBRA = timedelta(hours=1)
SECAO_DO_INFOGRAFICO = "reflorestamento"

DEMAIS_POR_ENVIO = f"Envie no máximo {FOTOS_POR_ENVIO} fotos de cada vez."
DEMAIS_NA_ACAO = f"Cada ação tem no máximo {FOTOS_MAXIMAS} fotos."
MUDOU = (
    "Esta foto já tinha sido confirmada em outra aba ou aparelho, e as escolhas "
    "de rosto deste formulário não valem mais. Confira a foto e, se preciso, use "
    "o pincel. Nada foi gravado."
)
SEM_ARQUIVO = "O arquivo desta foto não existe mais. Exclua a foto e envie de novo."


class ComFotoPorConferir(Exception):
    pass


def _registrar(quem, acao, o_que, detalhe=""):
    registrar(quem, o_que, f"Ação {acao.titulo}", secao=acao.secao, detalhe=detalhe)


def _travar(pk):
    """Levanta `Acao.DoesNotExist`."""
    return Acao.objects.select_for_update().get(pk=pk)


def _travar_foto(pk):
    """(ação, foto), travadas nesta ordem. Levanta `DoesNotExist`."""
    acao_pk = Foto.objects.values_list("acao_id", flat=True).get(pk=pk)
    acao = _travar(acao_pk)
    return acao, Foto.objects.select_for_update().get(pk=pk)


@transaction.atomic
def criar(quem, secao, dados):
    acao = gravar_com_slug(Acao(secao=secao, **dados), dados["titulo"], "acao")
    _registrar(quem, acao, "criou")
    return acao


@transaction.atomic
def alterar(pk, quem, dados):
    acao = _travar(pk)
    campos = [c for c, valor in dados.items() if getattr(acao, c) != valor]
    if not campos:
        return
    for campo in campos:
        setattr(acao, campo, dados[campo])
    acao.save(update_fields=campos)
    nomes = ", ".join(str(Acao._meta.get_field(c).verbose_name) for c in campos)
    _registrar(quem, acao, "alterou", nomes)


@transaction.atomic
def publicar(pk, quem):
    acao = _travar(pk)
    if acao.fotos.filter(pronta=False).exists():
        raise ComFotoPorConferir
    if not acao.publicada:
        acao.publicada = True
        acao.save(update_fields=["publicada"])
        _registrar(quem, acao, "publicou")
    return acao


@transaction.atomic
def retirar(pk, quem):
    acao = _travar(pk)
    if acao.publicada:
        acao.publicada = False
        acao.save(update_fields=["publicada"])
        _registrar(quem, acao, "alterou", "retirada do site")
    return acao


@transaction.atomic
def excluir(pk, quem):
    """Os arquivos são apagados pelo sinal em `models.py`, depois do commit."""
    acao = _travar(pk)
    _registrar(quem, acao, "excluiu")
    acao.delete()
    return acao


@transaction.atomic
def excluir_foto(pk, quem):
    acao, foto = _travar_foto(pk)
    _registrar(quem, acao, "alterou", "foto excluída")
    foto.delete()
    return acao


def _apagar_rascunhos_sem_linha():
    """Uma falha entre o banco e o disco pode deixar para trás uma foto sem borrão."""
    pasta = Path(Foto._meta.get_field("arquivo").storage.path(RASCUNHO))
    limite = time.time() - VALIDADE_DA_SOBRA.total_seconds()
    velhos = []
    for caminho in pasta.glob("*.jpg"):
        # Outro pedido pode apagar o arquivo nesse meio-tempo.
        with suppress(FileNotFoundError):
            if caminho.lstat().st_mtime < limite:
                velhos.append(caminho)
    nomes = [f"{RASCUNHO}/{caminho.name}" for caminho in velhos]
    em_uso = set(
        Foto.objects.filter(arquivo__in=nomes).values_list("arquivo", flat=True)
    )
    for caminho, nome in zip(velhos, nomes, strict=True):
        if nome not in em_uso:
            caminho.unlink(missing_ok=True)


def apagar_expiradas():
    """Apaga, linha e arquivo, o que passou de um dia sem confirmação."""
    _apagar_rascunhos_sem_linha()
    vencidas = Foto.objects.filter(
        pronta=False, criado_em__lt=timezone.now() - VALIDADE_DO_RASCUNHO
    )
    for acao_pk in set(vencidas.values_list("acao_id", flat=True)):
        with transaction.atomic():
            if Acao.objects.select_for_update().filter(pk=acao_pk).first():
                # A consulta é refeita com a trava: uma confirmação pode ter
                # terminado nesse meio-tempo.
                vencidas.filter(acao_id=acao_pk).delete()


def _conferir_quantidade(acao_pk, novas):
    if Foto.objects.filter(acao_id=acao_pk).count() + novas > FOTOS_MAXIMAS:
        raise ValidationError(DEMAIS_NA_ACAO)


def _preparar(arquivo):
    """(JPEG sem metadados, rostos achados)."""
    try:
        jpeg = imagens.processar(arquivo)
        return jpeg, rostos.procurar(jpeg)
    except ValidationError as erro:
        nome = arquivo.name[:80]
        raise ValidationError(f"{nome}: {' '.join(erro.messages)}") from None


def _apagar_sem_linha(armazenamento, nomes):
    """Depois de uma falha: apaga o arquivo novo que ficou sem linha no banco."""
    for nome in nomes:
        if not Foto.objects.filter(arquivo=nome).exists():
            armazenamento.delete(nome)


def enviar_fotos(acao_pk, quem, arquivos):
    """Entram todas ou nenhuma. Levanta `ValidationError` ou `Acao.DoesNotExist`."""
    if not arquivos:
        raise ValidationError("Escolha pelo menos uma foto.")
    if len(arquivos) > FOTOS_POR_ENVIO:
        raise ValidationError(DEMAIS_POR_ENVIO)
    _conferir_quantidade(acao_pk, len(arquivos))
    # Fora da transação: é demorado.
    preparadas = [_preparar(arquivo) for arquivo in arquivos]
    armazenamento = Foto._meta.get_field("arquivo").storage
    gravados = []
    try:
        with transaction.atomic():
            acao = _travar(acao_pk)
            _conferir_quantidade(acao_pk, len(arquivos))
            for jpeg, achados in preparadas:
                foto = Foto(acao=acao, rostos=achados)
                nome = foto.arquivo.field.generate_filename(foto, "")
                gravados.append(nome)
                foto.arquivo = armazenamento.save(nome, ContentFile(jpeg))
                foto.save(force_insert=True)
            _registrar(quem, acao, "alterou", f"fotos enviadas: {len(arquivos)}")
    except BaseException:
        try:
            _apagar_sem_linha(armazenamento, gravados)
        except DatabaseError:
            # Sem resposta do banco, é melhor pedir a foto de novo do que deixar
            # no disco uma foto sem borrão.
            for nome in gravados:
                armazenamento.delete(nome)
        raise


def confirmar(pk, quem, *, marcados, tracos, descricao):
    """Borra, grava com nome novo e apaga o arquivo anterior depois do commit.

    `marcados` são os números dos rostos a borrar, a partir de 1. O borrão é
    somado ao que já está no arquivo.
    """
    armazenamento = Foto._meta.get_field("arquivo").storage
    gravados = []
    try:
        with transaction.atomic():
            acao, foto = _travar_foto(pk)
            # Um rosto marcado que não está mais na foto seria ignorado em
            # silêncio, e a pessoa acharia que ele foi borrado.
            if any(not 1 <= n <= len(foto.rostos) for n in marcados):
                raise ValidationError(MUDOU)
            escolhidos = [foto.rostos[n - 1] for n in sorted(set(marcados))]
            detalhe = (
                "foto confirmada sem rosto de criança; "
                f"rostos achados: {len(foto.rostos)}, "
                f"borrados: {len(escolhidos)}, traços: {len(tracos)}"
            )
            antigo = foto.arquivo.name
            # Foto pronta sem borrão novo fica como está, sem perder qualidade.
            if not foto.pronta or escolhidos or tracos:
                try:
                    with foto.arquivo.open("rb") as arquivo:
                        original = arquivo.read()
                except FileNotFoundError:
                    raise ValidationError(SEM_ARQUIVO) from None
                nome = nome_no_disco(PRONTAS)
                gravados.append(nome)
                conteudo = borrao.aplicar(original, escolhidos, tracos)
                foto.arquivo = armazenamento.save(nome, ContentFile(conteudo))
                transaction.on_commit(lambda: armazenamento.delete(antigo), robust=True)
            foto.descricao = descricao
            foto.pronta = True
            foto.rostos = []
            foto.confirmada_por = quem
            foto.confirmada_em = timezone.now()
            foto.save()
            _registrar(quem, acao, "alterou", detalhe)
    except BaseException:
        _apagar_sem_linha(armazenamento, gravados)
        raise
    return acao


def _numeros_que_mudaram(antes, depois):
    """Os rótulos, sem os valores: é o rótulo que diz qual número é."""
    novos, velhos = Counter(depois), Counter(antes)
    mudaram = [*(novos - velhos), *(velhos - novos)]
    if not mudaram:
        return "ordem"
    # `dict` tira o rótulo repetido (valor antigo e novo) e guarda a ordem.
    rotulos = list(dict.fromkeys(rotulo for _, rotulo in mudaram))
    # O log corta o que passa do limite: encurta cada um para nenhum sumir.
    maximo = Registro._meta.get_field("detalhe").max_length
    if len("; ".join(rotulos)) > maximo:
        cabem = (maximo + 2) // len(rotulos) - 2
        rotulos = [r if len(r) <= cabem else r[: cabem - 1] + "…" for r in rotulos]
    return "; ".join(rotulos)


@transaction.atomic
def gravar_numeros(quem, numeros):
    """`numeros` são pares (valor, rótulo), na ordem. Só registra se mudaram."""
    # A trava da seção põe duas gravações em fila.
    secao = Secao.objects.select_for_update(no_key=True).get(slug=SECAO_DO_INFOGRAFICO)
    antes = list(Numero.objects.values_list("valor", "rotulo"))
    if antes == numeros:
        return
    Numero.objects.all().delete()
    Numero.objects.bulk_create(
        Numero(valor=valor, rotulo=rotulo, ordem=ordem)
        for ordem, (valor, rotulo) in enumerate(numeros, 1)
    )
    registrar(
        quem,
        "alterou",
        "Números do infográfico",
        secao=secao,
        detalhe=_numeros_que_mudaram(antes, numeros),
    )
