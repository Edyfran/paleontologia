"""Ações da biblioteca 3D. Quem chama confere a permissão antes."""

from contextlib import contextmanager

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.text import slugify

from contas.models import Secao
from contas.permissoes import SECAO_BIBLIOTECA_3D
from registro.servicos import registrar

from .models import Modelo


def _registrar(quem, acao, modelo, detalhe=""):
    secao = Secao.objects.get(slug=SECAO_BIBLIOTECA_3D)
    registrar(quem, acao, f"Modelo 3D {modelo.nome}", secao=secao, detalhe=detalhe)


@contextmanager
def _transacao():
    """Transação que, se falhar, apaga os arquivos gravados dentro dela."""
    gravados = []
    try:
        with transaction.atomic():
            yield gravados
    except BaseException:
        for campo, nome in gravados:
            if not Modelo.objects.filter(Q(original=nome) | Q(leve=nome)).exists():
                campo.storage.delete(nome)
        raise


def _guardar(modelo, arquivo, leve, gravados):
    """Grava os dois arquivos. O original grande é movido, não copiado."""
    for nome_do_campo, conteudo in (("original", arquivo), ("leve", ContentFile(leve))):
        campo = Modelo._meta.get_field(nome_do_campo)
        nome = campo.generate_filename(modelo, "")
        gravados.append((campo, nome))
        setattr(modelo, nome_do_campo, campo.storage.save(nome, conteudo))


def _slug_livre(nome):
    base = slugify(nome)[:60] or "modelo"
    slug, n = base, 1
    while Modelo.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug


def criar(quem, dados, arquivo, leve, triangulos):
    with _transacao() as gravados:
        modelo = Modelo(**dados, triangulos=triangulos)
        _guardar(modelo, arquivo, leve, gravados)
        # Outro pedido pode pegar o mesmo slug: tenta de novo.
        for restam in reversed(range(5)):
            modelo.slug = _slug_livre(modelo.nome)
            try:
                with transaction.atomic():
                    modelo.save(force_insert=True)
                break
            except IntegrityError:
                if not restam:
                    raise
        _registrar(quem, "criou", modelo)
    return modelo


def alterar(pk, quem, dados, arquivo=None, leve=None, triangulos=None):
    """Levanta `Modelo.DoesNotExist` se o modelo foi excluído nesse meio-tempo."""
    with _transacao() as gravados:
        # A linha fica travada: edição e exclusão ao mesmo tempo esperam a vez.
        modelo = Modelo.objects.select_for_update().get(pk=pk)
        campos = [c for c, valor in dados.items() if getattr(modelo, c) != valor]
        mudancas = [str(Modelo._meta.get_field(c).verbose_name) for c in campos]
        for campo in campos:
            setattr(modelo, campo, dados[campo])
        if arquivo:
            antigos = [modelo.original.name, modelo.leve.name]
            armazenamento = modelo.original.storage
            _guardar(modelo, arquivo, leve, gravados)
            modelo.triangulos = triangulos
            campos += ["original", "leve", "triangulos"]
            mudancas.append("arquivo")
            for nome in antigos:
                transaction.on_commit(
                    lambda n=nome: armazenamento.delete(n), robust=True
                )
        if campos:
            modelo.save(update_fields=campos)
            _registrar(quem, "alterou", modelo, ", ".join(mudancas))


@transaction.atomic
def excluir(pk, quem):
    """Os arquivos são apagados pelo sinal em `models.py`, depois do commit."""
    modelo = Modelo.objects.select_for_update().get(pk=pk)
    _registrar(quem, "excluiu", modelo)
    modelo.delete()
    return modelo
