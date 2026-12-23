from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from registro.models import Registro


class Command(BaseCommand):
    help = "Apaga os registros do painel com mais de um ano."

    def handle(self, *args, **options):
        # 366, para um ano bissexto não perder um dia da guarda.
        limite = timezone.now() - timedelta(days=366)
        apagados, _ = Registro.objects.filter(quando__lt=limite).delete()
        self.stdout.write(f"Registros apagados: {apagados}")
