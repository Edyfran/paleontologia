"""Ações das áreas, as fotos delas e os números do infográfico."""

import uuid

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

RELATO_MAXIMO = 10_000
DESCRICAO_MAXIMA = 300
FOTOS_MAXIMAS = 20
FOTOS_POR_ENVIO = 3
NUMEROS_MAXIMOS = 8

# A foto sem borrão espera aqui. O Nginx não alcança esta pasta.
RASCUNHO = "acoes-rascunho"
PRONTAS = "acoes"


class Acao(models.Model):
    secao = models.ForeignKey(
        "contas.Secao",
        on_delete=models.PROTECT,
        related_name="acoes",
        verbose_name="área",
    )
    titulo = models.CharField("título", max_length=150)
    slug = models.SlugField("identificador", max_length=70, unique=True)
    relato = models.TextField("relato", max_length=RELATO_MAXIMO)
    local = models.CharField("local", max_length=200)
    data = models.DateField("data")
    publicada = models.BooleanField("publicada", default=False)
    criado_em = models.DateTimeField("criada em", auto_now_add=True)

    class Meta:
        ordering = ["-data", "-pk"]
        verbose_name = "ação"
        verbose_name_plural = "ações"
        indexes = [models.Index(fields=["secao", "-data"], name="acao_da_area")]

    def __str__(self):
        return self.titulo


def nome_no_disco(pasta):
    return f"{pasta}/{uuid.uuid4().hex}.jpg"


def _nome_de_rascunho(instancia, nome_original):
    return nome_no_disco(RASCUNHO)


class Foto(models.Model):
    """Só vai ao site quando está `pronta`. O nome enviado não é guardado."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    acao = models.ForeignKey(Acao, on_delete=models.CASCADE, related_name="fotos")
    arquivo = models.FileField("arquivo", upload_to=_nome_de_rascunho)
    descricao = models.CharField("descrição", max_length=DESCRICAO_MAXIMA, blank=True)
    pronta = models.BooleanField("pronta", default=False)
    rostos = models.JSONField("rostos achados", default=list, blank=True)
    criado_em = models.DateTimeField("enviada em", auto_now_add=True)
    confirmada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="confirmada por",
    )
    confirmada_em = models.DateTimeField("confirmada em", null=True, blank=True)

    class Meta:
        ordering = ["criado_em", "pk"]
        verbose_name = "foto"

    def __str__(self):
        return str(self.pk)


@receiver(post_delete, sender=Foto)
def _apagar_do_disco(sender, instance, **kwargs):
    """Vale também para a exclusão em cascata. Só depois que a transação termina."""
    armazenamento, nome = instance.arquivo.storage, instance.arquivo.name
    transaction.on_commit(lambda: armazenamento.delete(nome), robust=True)


class Numero(models.Model):
    """Um número do infográfico do reflorestamento."""

    valor = models.CharField("valor", max_length=20)
    rotulo = models.CharField("rótulo", max_length=80)
    ordem = models.PositiveSmallIntegerField("ordem")

    class Meta:
        ordering = ["ordem", "pk"]
        verbose_name = "número"

    def __str__(self):
        return f"{self.valor} {self.rotulo}"
