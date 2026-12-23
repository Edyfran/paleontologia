import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from catalogo.models import Arquivo

UM_DIA = 24 * 60 * 60


class Command(BaseCommand):
    help = "Apaga o que sobrou de envios de imagem interrompidos há mais de um dia."

    def handle(self, *args, **options):
        raiz = Path(settings.MEDIA_ROOT)
        limite = time.time() - UM_DIA
        antigos = [
            caminho
            for pasta in ("portfolios", "temporarios")
            for caminho in raiz.glob(f"{pasta}/*")
            if caminho.is_file() and caminho.stat().st_mtime < limite
        ]
        # O banco é lido depois da pasta: um envio recente já tem a sua linha.
        em_uso = set(Arquivo.objects.values_list("arquivo", flat=True))
        apagados = 0
        for caminho in antigos:
            if caminho.relative_to(raiz).as_posix() not in em_uso:
                caminho.unlink(missing_ok=True)
                apagados += 1
        self.stdout.write(f"Arquivos apagados: {apagados}")
