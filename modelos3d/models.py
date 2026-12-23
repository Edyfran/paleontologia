"""Os modelos da biblioteca 3D: o STL original e a versão leve."""

import uuid

from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver

DESCRICAO_MAXIMA = 3000


def _nome_no_disco(instancia, nome_original):
    return f"modelos/{uuid.uuid4().hex}.stl"


class Modelo(models.Model):
    class Licenca(models.TextChoices):
        CC0 = "cc0", "CC0 1.0 (domínio público)"
        BY = "cc-by", "CC BY 4.0"
        BY_SA = "cc-by-sa", "CC BY-SA 4.0"
        BY_NC = "cc-by-nc", "CC BY-NC 4.0"
        BY_NC_SA = "cc-by-nc-sa", "CC BY-NC-SA 4.0"

    nome = models.CharField("nome", max_length=120)
    slug = models.SlugField("identificador", max_length=70, unique=True)
    descricao = models.TextField("descrição", max_length=DESCRICAO_MAXIMA, blank=True)
    autor = models.CharField("autor", max_length=200)
    licenca = models.CharField("licença", max_length=12, choices=Licenca.choices)
    original = models.FileField("arquivo original", upload_to=_nome_no_disco)
    leve = models.FileField("versão leve", upload_to=_nome_no_disco)
    triangulos = models.PositiveIntegerField("triângulos")
    criado_em = models.DateTimeField("enviado em", auto_now_add=True)

    class Meta:
        ordering = [Lower("nome"), "pk"]
        verbose_name = "modelo 3D"
        verbose_name_plural = "modelos 3D"

    def __str__(self):
        return self.nome

    @property
    def endereco_da_licenca(self):
        if self.licenca == self.Licenca.CC0:
            caminho = "publicdomain/zero/1.0"
        else:
            caminho = f"licenses/{self.licenca.removeprefix('cc-')}/4.0"
        return f"https://creativecommons.org/{caminho}/deed.pt-br"

    @property
    def versao_da_leve(self):
        """Muda quando o arquivo é trocado: serve para o cache do navegador."""
        return self.leve.name.rsplit("/", 1)[-1].removesuffix(".stl")


@receiver(post_delete, sender=Modelo)
def _apagar_do_disco(sender, instance, **kwargs):
    """Só depois que a transação termina."""
    for arquivo in (instance.original, instance.leve):
        armazenamento, nome = arquivo.storage, arquivo.name
        transaction.on_commit(lambda a=armazenamento, n=nome: a.delete(n), robust=True)
