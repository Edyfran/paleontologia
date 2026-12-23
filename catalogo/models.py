"""Categorias, portfólios e os arquivos das imagens."""

import uuid

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver

from aprovacao.models import Envio
from contas.models import Vinculo

DESCRICAO_MAXIMA = 2000
LINKS_MAXIMOS = 5
LINK_MAXIMO = 300
IMAGENS_MAXIMAS = 12
LEGENDA_MAXIMA = 300
IMAGENS_DEMAIS = (
    f"São no máximo {IMAGENS_MAXIMAS} imagens. "
    "Marque alguma para remover ou envie menos arquivos."
)

validar_endereco = URLValidator(schemes=["http", "https"])


def validar_link(link):
    if not isinstance(link, str) or len(link) > LINK_MAXIMO:
        raise ValidationError(f"Cada link pode ter até {LINK_MAXIMO} caracteres.")
    try:
        validar_endereco(link)
    except ValidationError:
        raise ValidationError(
            "Use endereços completos, que comecem com http:// ou https://."
        ) from None


def _e_id(valor):
    """Um UUID escrito do jeito que o portal grava."""
    try:
        return isinstance(valor, str) and str(uuid.UUID(valor)) == valor
    except ValueError:
        return False


def _itens(imagens):
    """Só os itens que dá para mostrar ou contar, venha o que vier no envio."""
    if not isinstance(imagens, list):
        return []
    return [i for i in imagens if isinstance(i, dict) and _e_id(i.get("id"))]


class Categoria(models.Model):
    nome = models.CharField("nome", max_length=60)
    slug = models.SlugField("identificador", max_length=70, unique=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "categoria"
        constraints = [
            models.UniqueConstraint(Lower("nome"), name="categoria_nome_unico")
        ]

    def __str__(self):
        return self.nome


class Portfolio(models.Model):
    """O trabalho do artesão em uma categoria. Só guarda o que foi aprovado."""

    CAMPOS_ENVIO = ("descricao", "links", "imagens")

    vinculo = models.ForeignKey(
        Vinculo, on_delete=models.CASCADE, related_name="portfolios"
    )
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, verbose_name="categoria"
    )
    descricao = models.TextField("descrição", max_length=DESCRICAO_MAXIMA, blank=True)
    links = models.JSONField("links", default=list, blank=True)
    imagens = models.JSONField("imagens", default=list, blank=True)

    class Meta:
        verbose_name = "portfólio"
        constraints = [
            models.UniqueConstraint(
                fields=["vinculo", "categoria"], name="um_portfolio_por_categoria"
            )
        ]

    def __str__(self):
        return self.nome_no_log(self.vinculo.usuario)

    # Pontos de extensão que o app `aprovacao` usa.

    def nome_no_log(self, autor):
        return f"{autor.get_username()} (portfólio de {self.categoria.nome})"

    def titulo_na_fila(self):
        return f"Portfólio de {self.categoria.nome}"

    def conferir_envio(self, dados):
        """Confere o conjunto. Chame com o portfólio travado."""
        conjunto = {c: dados.get(c, getattr(self, c)) for c in self.CAMPOS_ENVIO}
        descricao, links, imagens = (conjunto[c] for c in self.CAMPOS_ENVIO)
        if not isinstance(descricao, str) or not descricao.strip():
            raise ValidationError("A descrição é obrigatória.")
        if len(descricao) > DESCRICAO_MAXIMA:
            raise ValidationError("A descrição está longa demais.")
        if not isinstance(links, list) or len(links) > LINKS_MAXIMOS:
            raise ValidationError(f"São no máximo {LINKS_MAXIMOS} links.")
        for link in links:
            validar_link(link)
        self._conferir_imagens(imagens)

    def _conferir_imagens(self, imagens):
        if not isinstance(imagens, list) or len(imagens) > IMAGENS_MAXIMAS:
            raise ValidationError(f"São no máximo {IMAGENS_MAXIMAS} imagens.")
        for item in imagens:
            if not (
                isinstance(item, dict)
                and set(item) == {"id", "descricao", "principal"}
                and _e_id(item["id"])
                and isinstance(item["descricao"], str)
                and len(item["descricao"]) <= LEGENDA_MAXIMA
                and isinstance(item["principal"], bool)
            ):
                raise ValidationError("Há uma imagem com dados inválidos.")
        ids = {item["id"] for item in imagens}
        if imagens and sum(item["principal"] for item in imagens) != 1:
            raise ValidationError("Escolha uma única imagem principal.")
        if len(ids) != len(imagens) or self.arquivos.filter(pk__in=ids).count() != len(
            ids
        ):
            raise ValidationError("Há uma imagem que não é deste portfólio.")

    def limpar_apos_envio(self):
        """Apaga o arquivo que não está no aprovado nem no envio pendente."""
        em_uso = {item["id"] for item in _itens(self.imagens)}
        for envio in Envio.pendentes.do_alvo(self):
            em_uso.update(item["id"] for item in _itens(envio.dados.get("imagens")))
        self.arquivos.exclude(pk__in=em_uso).delete()

    def mostrar_na_fila(self, campo, valor):
        """(template, valor) para os campos que não são texto corrido."""
        if campo == "links":
            links = valor if isinstance(valor, list) else []
            # Só vira ligação o que é da web.
            return "catalogo/_fila_links.html", [
                (str(u), str(u).startswith(("http://", "https://"))) for u in links
            ]
        if campo == "imagens":
            return "catalogo/_fila_imagens.html", _itens(valor)
        return None


def _nome_no_disco(instancia, nome_original):
    return f"portfolios/{uuid.uuid4().hex}.jpg"


class Arquivo(models.Model):
    """O arquivo de uma imagem. O nome enviado não é guardado."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, related_name="arquivos"
    )
    arquivo = models.FileField("arquivo", upload_to=_nome_no_disco)
    criado_em = models.DateTimeField("enviado em", auto_now_add=True)

    class Meta:
        verbose_name = "arquivo"

    def __str__(self):
        return str(self.pk)


@receiver(post_delete, sender=Arquivo)
def _apagar_do_disco(sender, instance, **kwargs):
    """Vale também para a exclusão em cascata. Só depois que a transação termina."""
    armazenamento, nome = instance.arquivo.storage, instance.arquivo.name
    transaction.on_commit(lambda: armazenamento.delete(nome), robust=True)
