from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from registro.models import Registro


class Command(BaseCommand):
    help = "Apaga os registros do painel com mais de 365 dias."

    def handle(self, *args, **options):
        limite = timezone.now() - timedelta(days=365)
        apagados, _ = Registro.objects.filter(quando__lt=limite).delete()
        self.stdout.write(f"Registros apagados: {apagados}")
