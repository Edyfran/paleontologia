from pathlib import Path

from django.core.files import File
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from catalogo import imagens
from catalogo.models import Credito
from contas.models import Secao

LOGOS = Path(__file__).resolve().parents[2] / "static" / "catalogo" / "realizadores"

# Na ordem do catálogo.
REALIZADORES = (
    (
        "governo-da-paraiba",
        "Governo da Paraíba - Secretaria de Estado da Ciência, Tecnologia, "
        "Inovação e Ensino Superior",
    ),
    ("fapesq", "FapesQ-PB"),
    ("if-sertao", "Instituto Federal do Sertão Paraibano - Campus Sousa"),
    ("ufpb", "UFPB - Universidade Federal da Paraíba"),
    ("uepb", "UEPB - Universidade Estadual da Paraíba"),
    ("ufcg", "UFCG - Universidade Federal de Campina Grande"),
)


class Command(BaseCommand):
    help = "Cadastra as instituições realizadoras do catálogo, se não houver nenhuma."

    def handle(self, *args, **options):
        armazenamento = Credito._meta.get_field("imagem").storage
        gravados = []
        try:
            with transaction.atomic():
                # A mesma trava do painel: dois comandos juntos não duplicam.
                Secao.objects.select_for_update(no_key=True).get(slug="artesaos")
                if Credito.objects.filter(grupo=Credito.Grupo.REALIZADOR).exists():
                    self.stdout.write("Já há realizadores. Nada foi gravado.")
                    return
                for ordem, (arquivo, nome) in enumerate(REALIZADORES, start=1):
                    with (LOGOS / f"{arquivo}.png").open("rb") as logo:
                        imagem = imagens.processar(File(logo))
                    credito = Credito(
                        grupo=Credito.Grupo.REALIZADOR, nome=nome, ordem=ordem
                    )
                    no_disco = credito.imagem.field.generate_filename(credito, "")
                    gravados.append(armazenamento.save(no_disco, ContentFile(imagem)))
                    credito.imagem = gravados[-1]
                    credito.save()
        except BaseException:
            for nome in gravados:
                armazenamento.delete(nome)
            raise
        self.stdout.write(f"Realizadores cadastrados: {len(REALIZADORES)}")
