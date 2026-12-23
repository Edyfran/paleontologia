"""Os sítios do Dinotour, as mídias deles e o envio de vídeo em andamento."""

import uuid
from pathlib import Path

from django.conf import settings
from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver

DESCRICAO_MAXIMA = 5000
TITULO_MAXIMO = 120
MIDIAS_MAXIMAS = 40

# O Nginx entrega a primeira pasta. A segunda ele não alcança.
PRONTOS = "dinotour"
ENVIOS = "dinotour-envios"


class Sitio(models.Model):
    nome = models.CharField("nome", max_length=120)
    slug = models.SlugField("identificador", max_length=70, unique=True)
    descricao = models.TextField("descrição", max_length=DESCRICAO_MAXIMA, blank=True)
    latitude = models.DecimalField("latitude", max_digits=8, decimal_places=6)
    longitude = models.DecimalField("longitude", max_digits=9, decimal_places=6)
    ocultar_coordenadas = models.BooleanField("ocultar coordenadas", default=False)
    # Sobe a cada mudança: um formulário aberto antes dela não é aceito.
    versao = models.PositiveIntegerField("versão", default=1, editable=False)

    class Meta:
        ordering = [Lower("nome"), "pk"]
        verbose_name = "sítio"

    def __str__(self):
        return self.nome


class Midia(models.Model):
    class Tipo(models.TextChoices):
        VIDEO = "video360", "Vídeo 360"
        FOTO_360 = "foto360", "Foto 360"
        FOTO = "foto", "Foto normal"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sitio = models.ForeignKey(Sitio, on_delete=models.CASCADE, related_name="midias")
    tipo = models.CharField("tipo", max_length=8, choices=Tipo.choices)
    titulo = models.CharField("título", max_length=TITULO_MAXIMO)
    # Só nas fotos. O vídeo tem os arquivos nas versões.
    arquivo = models.FileField("arquivo", blank=True)
    largura = models.PositiveIntegerField("largura", null=True, blank=True)
    altura = models.PositiveIntegerField("altura", null=True, blank=True)
    criado_em = models.DateTimeField("enviada em", auto_now_add=True)

    class Meta:
        ordering = ["criado_em", "pk"]
        verbose_name = "mídia"

    def __str__(self):
        return self.titulo


class Versao(models.Model):
    """Um arquivo de um vídeo. A classe sai da largura."""

    class Classe(models.TextChoices):
        K8 = "8k", "8K"
        K4 = "4k", "4K"
        LEVE = "leve", "Leve"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    midia = models.ForeignKey(Midia, on_delete=models.CASCADE, related_name="versoes")
    classe = models.CharField("classe", max_length=4, choices=Classe.choices)
    arquivo = models.FileField("arquivo")
    largura = models.PositiveIntegerField("largura")
    altura = models.PositiveIntegerField("altura")
    codec = models.CharField("codec", max_length=40)
    bytes = models.PositiveBigIntegerField("tamanho")
    duracao = models.FloatField("duração em segundos")
    tem_local = models.BooleanField("traz localização", default=False)

    class Meta:
        verbose_name = "versão"
        verbose_name_plural = "versões"
        constraints = [
            models.UniqueConstraint(
                fields=["midia", "classe"], name="uma_versao_por_classe"
            )
        ]

    def __str__(self):
        return f"{self.midia_id} ({self.classe})"

    @staticmethod
    def classe_da_largura(largura):
        if largura >= 7000:
            return Versao.Classe.K8
        return Versao.Classe.K4 if largura >= 3000 else Versao.Classe.LEVE


class Envio(models.Model):
    """Um vídeo que está chegando em partes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    midia = models.OneToOneField(Midia, on_delete=models.CASCADE, related_name="envio")
    quem = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
        verbose_name="pessoa",
    )
    tamanho = models.PositiveBigIntegerField("tamanho")
    # Distingue dois arquivos do mesmo tamanho. Vem do navegador.
    marca = models.CharField("marca", max_length=100, blank=True)
    recebido = models.PositiveBigIntegerField("recebido", default=0)
    criado_em = models.DateTimeField("começado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("última parte em", auto_now=True)

    class Meta:
        verbose_name = "envio"

    def __str__(self):
        return str(self.pk)

    @property
    def nome_no_disco(self):
        return f"{ENVIOS}/{self.pk}.parte"

    @property
    def caminho(self):
        return Path(settings.MEDIA_ROOT) / self.nome_no_disco

    @property
    def porcentagem(self):
        return self.recebido * 100 // self.tamanho


# Os arquivos saem do disco só depois que a transação termina, também quando a
# exclusão vem em cascata.


@receiver(post_delete, sender=Midia)
@receiver(post_delete, sender=Versao)
def _apagar_arquivo(sender, instance, **kwargs):
    if instance.arquivo:
        armazenamento, nome = instance.arquivo.storage, instance.arquivo.name
        transaction.on_commit(lambda: armazenamento.delete(nome), robust=True)


@receiver(post_delete, sender=Envio)
def _apagar_parte(sender, instance, **kwargs):
    caminho = instance.caminho
    transaction.on_commit(lambda: caminho.unlink(missing_ok=True), robust=True)
