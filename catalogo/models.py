"""Categorias, portfólios, imagens, créditos e os PDFs guardados."""

import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator
from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver

from aprovacao.models import Envio
from contas.contato import para_mostrar, validar_links
from contas.models import Vinculo

DESCRICAO_MAXIMA = 2000
IMAGENS_MAXIMAS = 3
LEGENDA_MAXIMA = 300
IMAGENS_DEMAIS = (
    f"São no máximo {IMAGENS_MAXIMAS} fotos de produtos. "
    "Marque alguma para remover ou envie menos arquivos."
)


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


def _ids_de(foto, imagens):
    ids = {item["id"] for item in _itens(imagens)}
    if _e_id(foto):
        ids.add(foto)
    return ids


class Categoria(models.Model):
    class Cor(models.TextChoices):
        """Os nomes. O tom de cada uma está no CSS, nas artes e no estilo do PDF."""

        TERRACOTA = "terracota", "Terracota"
        OCRE = "ocre", "Ocre"
        VERDE = "verde", "Verde"
        AZUL = "azul", "Azul"
        ROXO = "roxo", "Roxo"

    nome = models.CharField("nome", max_length=60)
    slug = models.SlugField("identificador", max_length=70, unique=True)
    cor = models.CharField("cor", max_length=20, choices=Cor, default=Cor.TERRACOTA)
    # Texto livre, com vírgulas.
    tecnicas = models.CharField("técnicas", max_length=200, blank=True)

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

    CAMPOS_ENVIO = ("descricao", "links", "foto", "imagens")

    vinculo = models.ForeignKey(
        Vinculo, on_delete=models.CASCADE, related_name="portfolios"
    )
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, verbose_name="categoria"
    )
    descricao = models.TextField("descrição", max_length=DESCRICAO_MAXIMA, blank=True)
    links = models.JSONField("links", default=list, blank=True)
    # O `id` do `Arquivo` com a foto do artesão, ou vazio.
    foto = models.CharField("foto do artesão", max_length=36, blank=True)
    # As fotos de produtos, na ordem de exibição.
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

    def itens(self):
        """As imagens aprovadas."""
        return _itens(self.imagens)

    # Pontos de extensão que o app `aprovacao` usa.

    def nome_no_log(self, autor):
        return f"{autor.get_username()} (portfólio de {self.categoria.nome})"

    def titulo_na_fila(self):
        return f"Portfólio de {self.categoria.nome}"

    def conferir_envio(self, dados):
        """Confere o conjunto. Chame com o portfólio travado."""
        conjunto = {c: dados.get(c, getattr(self, c)) for c in self.CAMPOS_ENVIO}
        descricao, links, foto, imagens = (conjunto[c] for c in self.CAMPOS_ENVIO)
        if not isinstance(descricao, str) or not descricao.strip():
            raise ValidationError("A descrição é obrigatória.")
        if len(descricao) > DESCRICAO_MAXIMA:
            raise ValidationError("A descrição está longa demais.")
        validar_links(links)
        self._conferir_imagens(foto, imagens)

    def _conferir_imagens(self, foto, imagens):
        if not isinstance(imagens, list) or len(imagens) > IMAGENS_MAXIMAS:
            raise ValidationError(IMAGENS_DEMAIS)
        if foto != "" and not _e_id(foto):
            raise ValidationError("A foto do artesão tem dados inválidos.")
        for item in imagens:
            if not (
                isinstance(item, dict)
                and set(item) == {"id", "descricao"}
                and _e_id(item["id"])
                and isinstance(item["descricao"], str)
                and len(item["descricao"]) <= LEGENDA_MAXIMA
            ):
                raise ValidationError("Há uma imagem com dados inválidos.")
        ids = [item["id"] for item in imagens] + ([foto] if foto else [])
        unicos = set(ids)
        if len(unicos) != len(ids) or self.arquivos.filter(
            pk__in=unicos
        ).count() != len(unicos):
            raise ValidationError("Há uma imagem que não é deste portfólio.")

    def limpar_apos_envio(self):
        """Apaga o arquivo que não está no aprovado nem no envio pendente."""
        em_uso = _ids_de(self.foto, self.imagens)
        for envio in Envio.pendentes.do_alvo(self):
            em_uso |= _ids_de(envio.dados.get("foto"), envio.dados.get("imagens"))
        self.arquivos.exclude(pk__in=em_uso).delete()

    def mostrar_na_fila(self, campo, valor):
        """(template, valor) para os campos que não são texto corrido."""
        if campo == "links":
            return "catalogo/_fila_links.html", para_mostrar(valor)
        if campo == "foto":
            fotos = [{"id": valor, "descricao": "Foto do artesão"}]
            return "catalogo/_fila_imagens.html", fotos if _e_id(valor) else []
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
    # Vazia nas imagens de antes dela: aí vale a imagem inteira.
    miniatura = models.FileField("miniatura", upload_to=_nome_no_disco, blank=True)
    criado_em = models.DateTimeField("enviado em", auto_now_add=True)

    class Meta:
        verbose_name = "arquivo"

    def __str__(self):
        return str(self.pk)


def apagar_depois(*campos):
    """Tira os arquivos do disco quando a transação terminar."""
    for campo in campos:
        if campo:
            armazenamento, nome = campo.storage, campo.name
            transaction.on_commit(
                lambda a=armazenamento, n=nome: a.delete(n), robust=True
            )


def _nome_de_credito(instancia, nome_original):
    return f"catalogo-creditos/{uuid.uuid4().hex}.jpg"


class Credito(models.Model):
    """Quem aparece nas duas últimas páginas do PDF."""

    class Grupo(models.TextChoices):
        EQUIPE = "equipe", "Equipe"
        REALIZADOR = "realizador", "Realizador"

    MAXIMO_POR_GRUPO = 30

    grupo = models.CharField("grupo", max_length=20, choices=Grupo)
    nome = models.CharField("nome", max_length=120)
    imagem = models.FileField("imagem", upload_to=_nome_de_credito, blank=True)
    ordem = models.PositiveSmallIntegerField(
        "ordem", default=0, validators=[MaxValueValidator(999)]
    )

    class Meta:
        ordering = ["grupo", "ordem", "nome", "pk"]
        verbose_name = "crédito"

    def __str__(self):
        return self.nome

    def nome_no_log(self):
        return f"{self.get_grupo_display()} do catálogo: {self.nome}"


def _nome_de_pdf(instancia, nome_original):
    return f"catalogo/{uuid.uuid4().hex}.pdf"


class PdfGuardado(models.Model):
    """O PDF pronto de uma categoria, ou o completo (sem categoria)."""

    categoria = models.ForeignKey(
        Categoria, on_delete=models.CASCADE, null=True, blank=True
    )
    # SHA-256 do que o PDF mostra: se não bate com o de agora, está velho.
    impressao = models.CharField("impressão", max_length=64)
    arquivo = models.FileField("arquivo", upload_to=_nome_de_pdf)
    criado_em = models.DateTimeField("gerado em", auto_now=True)

    class Meta:
        verbose_name = "PDF guardado"
        verbose_name_plural = "PDFs guardados"
        constraints = [
            models.UniqueConstraint(
                fields=["categoria"], nulls_distinct=False, name="um_pdf_por_categoria"
            )
        ]

    def __str__(self):
        return str(self.categoria or "Catálogo completo")


@receiver(post_delete, sender=Arquivo)
@receiver(post_delete, sender=Credito)
@receiver(post_delete, sender=PdfGuardado)
def _apagar_do_disco(sender, instance, **kwargs):
    """Vale também para a exclusão em cascata."""
    nomes = ("arquivo", "miniatura", "imagem")
    apagar_depois(*(getattr(instance, n, None) for n in nomes))
