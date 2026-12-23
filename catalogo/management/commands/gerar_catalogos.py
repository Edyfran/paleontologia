import signal

from django.core.management.base import BaseCommand

from catalogo import pdf

LIMITE = 10 * 60


class Command(BaseCommand):
    help = "Refaz os PDFs do catálogo que não correspondem ao que está no site."

    def add_arguments(self, parser):
        parser.add_argument(
            "--espera",
            type=int,
            default=0,
            help="Segundos de espera antes de ler o catálogo.",
        )

    def handle(self, *args, **options):
        # Sem tratador, o sinal do alarme encerra o processo, e a trava se solta.
        alarme = getattr(signal, "alarm", lambda segundos: None)
        alarme(LIMITE)
        try:
            pdf.atualizar(options["espera"])
        finally:
            alarme(0)
