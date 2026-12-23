"""Locais, roteiros e quem faz cada roteiro."""

import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from contas.models import Vinculo

LOCAL_DESCRICAO_MAXIMA = 3000
ROTEIRO_DESCRICAO_MAXIMA = 2000
FAZER_MAXIMO = 500
PONTOS_MINIMOS = 2
PONTOS_MAXIMOS = 20

# Como a quilometragem é gravada: de "0.0" a "999.9".
_KM_GRAVADA = re.compile(r"(0|[1-9][0-9]{0,2})\.[0-9]")
_MAIOR_ID = 2**63 - 1


def e_id(valor):
    """Um número que pode ser chave no banco. `True` não vale."""
    return type(valor) is int and 0 < valor <= _MAIOR_ID


class Local(models.Model):
    class Tipo(models.TextChoices):
        PONTO = "ponto", "Ponto turístico"
        RESTAURANTE = "restaurante", "Restaurante"
        SITIO = "sitio", "Sítio"

    nome = models.CharField("nome", max_length=120)
    slug = models.SlugField("identificador", max_length=70, unique=True)
    tipo = models.CharField("tipo", max_length=12, choices=Tipo.choices)
    descricao = models.TextField(
        "descrição", max_length=LOCAL_DESCRICAO_MAXIMA, blank=True
    )
    latitude = models.DecimalField("latitude", max_digits=8, decimal_places=6)
    longitude = models.DecimalField("longitude", max_digits=9, decimal_places=6)
    ocultar_coordenadas = models.BooleanField("ocultar coordenadas", default=False)
    sitio = models.ForeignKey(
        "dinotour.Sitio",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="locais",
        verbose_name="sítio do Dinotour",
    )
    # Sobe a cada mudança: um formulário aberto antes dela não é aceito.
    versao = models.PositiveIntegerField("versão", default=1, editable=False)

    class Meta:
        ordering = [Lower("nome"), "pk"]
        verbose_name = "local"
        verbose_name_plural = "locais"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(sitio__isnull=True) | models.Q(tipo="sitio"),
                name="so_sitio_liga_ao_dinotour",
            )
        ]

    def __str__(self):
        return self.nome


class Roteiro(models.Model):
    """Só guarda o que foi aprovado. Está publicado quando tem nome."""

    CAMPOS_ENVIO = ("nome", "descricao", "pontos")

    criador = models.ForeignKey(
        Vinculo,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="roteiros",
        verbose_name="criado por",
    )
    slug = models.SlugField("identificador", max_length=70, unique=True)
    nome = models.CharField("nome", max_length=120, blank=True)
    descricao = models.TextField(
        "descrição", max_length=ROTEIRO_DESCRICAO_MAXIMA, blank=True
    )
    pontos = models.JSONField("pontos", default=list, blank=True)

    class Meta:
        ordering = [Lower("nome"), "pk"]
        verbose_name = "roteiro"

    def __str__(self):
        return self.nome or self.slug

    @property
    def total_km(self):
        return sum((Decimal(p["km"]) for p in self.pontos), Decimal(0))

    # Pontos de extensão que o app `aprovacao` usa.

    def nome_no_log(self, autor):
        return f"{autor.get_username()} (roteiro {self})"

    def titulo_na_fila(self):
        return f"Roteiro: {self}"

    def conferir_envio(self, dados):
        """Confere o conjunto e trava os locais. Chame com o roteiro travado."""
        if self.criador_id is None:
            raise ValidationError("Este roteiro ficou sem criador.")
        conjunto = {c: dados.get(c, getattr(self, c)) for c in self.CAMPOS_ENVIO}
        nome, descricao, pontos = (conjunto[c] for c in self.CAMPOS_ENVIO)
        if not isinstance(nome, str) or not nome.strip() or len(nome) > 120:
            raise ValidationError("O nome é obrigatório, com até 120 caracteres.")
        if not isinstance(descricao, str) or len(descricao) > ROTEIRO_DESCRICAO_MAXIMA:
            raise ValidationError("A descrição está longa demais.")
        if not isinstance(pontos, list) or not (
            PONTOS_MINIMOS <= len(pontos) <= PONTOS_MAXIMOS
        ):
            raise ValidationError(
                f"O roteiro tem de {PONTOS_MINIMOS} a {PONTOS_MAXIMOS} pontos."
            )
        for n, ponto in enumerate(pontos):
            if not (
                isinstance(ponto, dict)
                and set(ponto) == {"local", "km", "fazer"}
                and e_id(ponto["local"])
                and isinstance(ponto["km"], str)
                and _KM_GRAVADA.fullmatch(ponto["km"])
                and (n or ponto["km"] == "0.0")
                and isinstance(ponto["fazer"], str)
                and ponto["fazer"].strip()
                and len(ponto["fazer"]) <= FAZER_MAXIMO
            ):
                raise ValidationError("Há um ponto com dados inválidos.")
        ids = {ponto["local"] for ponto in pontos}
        # Travados, na ordem de `pk`: a exclusão de um deles espera esta terminar.
        travados = list(
            Local.objects.select_for_update()
            .filter(pk__in=ids)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        if len(travados) != len(ids):
            raise ValidationError("Um dos locais do roteiro não existe mais.")

    def mostrar_na_fila(self, campo, valor):
        """(template, valor) para os pontos. Aguenta qualquer conteúdo."""
        if campo != "pontos":
            return None
        itens = valor if isinstance(valor, list) else []
        pontos = [item if isinstance(item, dict) else {} for item in itens]
        ids = [p.get("local") for p in pontos]
        nomes = dict(
            Local.objects.filter(pk__in=[i for i in ids if e_id(i)]).values_list(
                "pk", "nome"
            )
        )
        return "turismo/_fila_pontos.html", [
            {
                "local": nomes.get(i) if e_id(i) else None,
                "km": str(p.get("km", "")).replace(".", ","),
                "fazer": str(p.get("fazer", "")),
            }
            for p, i in zip(pontos, ids, strict=True)
        ]


class GuiaDoRoteiro(models.Model):
    """Quem faz o roteiro."""

    roteiro = models.ForeignKey(Roteiro, on_delete=models.CASCADE, related_name="guias")
    vinculo = models.ForeignKey(
        Vinculo, on_delete=models.CASCADE, related_name="roteiros_feitos"
    )

    class Meta:
        verbose_name = "guia do roteiro"
        verbose_name_plural = "guias dos roteiros"
        constraints = [
            models.UniqueConstraint(
                fields=["roteiro", "vinculo"], name="um_guia_por_roteiro"
            )
        ]

    def __str__(self):
        return f"Guia {self.vinculo_id} no roteiro {self.roteiro_id}"
