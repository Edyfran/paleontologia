from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class Pendentes(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(situacao=Envio.Situacao.PENDENTE)

    def do_alvo(self, alvo):
        return self.filter(
            tipo=ContentType.objects.get_for_model(alvo), alvo_id=alvo.pk
        )


class Envio(models.Model):
    """Conteúdo proposto. Só vai para o alvo quando é aprovado."""

    class Situacao(models.TextChoices):
        PENDENTE = "pendente", "Esperando aprovação"
        APROVADO = "aprovado", "Aprovado"
        RECUSADO = "recusado", "Recusado"

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="envios",
        verbose_name="autor",
    )
    secao = models.ForeignKey(
        "contas.Secao", on_delete=models.PROTECT, verbose_name="seção"
    )
    tipo = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    alvo_id = models.PositiveBigIntegerField()
    alvo = GenericForeignKey("tipo", "alvo_id")
    dados = models.JSONField("conteúdo proposto")
    situacao = models.CharField(
        "situação",
        max_length=10,
        choices=Situacao.choices,
        default=Situacao.PENDENTE,
    )
    criado_em = models.DateTimeField("enviado em", auto_now_add=True)
    decidido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="decisoes",
        verbose_name="decidido por",
    )
    decidido_em = models.DateTimeField("decidido em", null=True, blank=True)

    objects = models.Manager()
    pendentes = Pendentes()

    class Meta:
        ordering = ["criado_em", "pk"]
        verbose_name = "envio"
        constraints = [
            models.UniqueConstraint(
                fields=["autor", "tipo", "alvo_id"],
                condition=models.Q(situacao="pendente"),
                name="um_pendente_por_autor_e_alvo",
            )
        ]

    def __str__(self):
        return f"Envio {self.pk} ({self.get_situacao_display()})"
