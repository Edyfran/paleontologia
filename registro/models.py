from django.conf import settings
from django.db import models


class Registro(models.Model):
    """Quem fez o quê. Só o painel grava, e ninguém altera depois."""

    class Acao(models.TextChoices):
        CRIOU = "criou", "criou"
        ALTEROU = "alterou", "alterou"
        EXCLUIU = "excluiu", "excluiu"
        PUBLICOU = "publicou", "publicou"
        ENVIOU = "enviou", "enviou"
        APROVOU = "aprovou", "aprovou"
        RECUSOU = "recusou", "recusou"

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="registros",
        verbose_name="pessoa",
    )
    acao = models.CharField("ação", max_length=10, choices=Acao.choices)
    # Texto, e não ligação: o registro continua legível depois da exclusão.
    item = models.CharField("item", max_length=255)
    detalhe = models.CharField("detalhe", max_length=255, blank=True)
    secao = models.ForeignKey(
        "contas.Secao",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        # O índice composto abaixo já começa pela seção.
        db_index=False,
        verbose_name="seção",
    )
    quando = models.DateTimeField("quando", auto_now_add=True)

    class Meta:
        ordering = ["-quando", "-pk"]
        verbose_name = "registro"
        indexes = [
            models.Index(fields=["-quando", "-id"], name="registro_quando"),
            models.Index(
                fields=["secao", "-quando", "-id"], name="registro_secao_quando"
            ),
        ]

    def __str__(self):
        return f"{self.acao}: {self.item}"
