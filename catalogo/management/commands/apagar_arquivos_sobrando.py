import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from acoes import servicos as acoes
from acoes.models import PRONTAS, RASCUNHO, Foto
from catalogo.models import Arquivo, Credito, PdfGuardado
from contas.models import FotoDePerfil
from dinotour import servicos as dinotour
from dinotour.models import ENVIOS, PRONTOS, Envio, Midia, Versao
from modelos3d.models import Modelo

UM_DIA = 24 * 60 * 60


def _modificado_em(caminho):
    try:
        return caminho.lstat().st_mtime
    except FileNotFoundError:
        # Um envio terminou e apagou o seu temporário.
        return float("inf")


class Command(BaseCommand):
    help = (
        "Apaga o que sobrou de envios interrompidos há mais de um dia "
        "e as fotos de ações não confirmadas nesse prazo."
    )

    def handle(self, *args, **options):
        acoes.apagar_expiradas()
        dinotour.apagar_parados()
        raiz = Path(settings.MEDIA_ROOT)
        pastas = ("portfolios", "guias", "modelos", "temporarios", PRONTAS, RASCUNHO)
        pastas += (PRONTOS, ENVIOS, "catalogo", "catalogo-creditos")
        limite = time.time() - UM_DIA
        antigos = [
            caminho
            for pasta in (raiz / nome for nome in pastas)
            # Por um link, o mesmo arquivo teria outro nome e pareceria sobra.
            if not pasta.is_symlink()
            for caminho in pasta.glob("*")
            if not caminho.is_dir() and _modificado_em(caminho) < limite
        ]
        # O banco é lido depois da pasta: um envio recente já tem a sua linha.
        em_uso = set()
        for nomes in Arquivo.objects.values_list("arquivo", "miniatura"):
            em_uso.update(nomes)
        em_uso.update(FotoDePerfil.objects.values_list("arquivo", flat=True))
        em_uso.update(Credito.objects.values_list("imagem", flat=True))
        em_uso.update(PdfGuardado.objects.values_list("arquivo", flat=True))
        for nomes in Modelo.objects.values_list("original", "leve"):
            em_uso.update(nomes)
        em_uso.update(Foto.objects.values_list("arquivo", flat=True))
        em_uso.update(Midia.objects.values_list("arquivo", flat=True))
        em_uso.update(Versao.objects.values_list("arquivo", flat=True))
        em_uso.update(envio.nome_no_disco for envio in Envio.objects.all())
        apagados = 0
        for caminho in antigos:
            if caminho.relative_to(raiz).as_posix() not in em_uso:
                caminho.unlink(missing_ok=True)
                apagados += 1
        self.stdout.write(f"Arquivos apagados: {apagados}")
