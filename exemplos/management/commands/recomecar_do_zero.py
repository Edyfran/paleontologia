from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


class Command(BaseCommand):
    help = (
        "Apaga o banco INTEIRO, inclusive o que é de verdade. Só para o portal de "
        "teste do Render, que recomeça a cada subida. Exige PORTAL_DESCARTAVEL=1."
    )
    # O banco pode ter parado no meio de uma migração.
    requires_migrations_checks = False

    def handle(self, *args, **options):
        if not settings.DESCARTAVEL:
            raise CommandError(
                "Este portal não é descartável: falta PORTAL_DESCARTAVEL=1 no "
                "ambiente. Nada foi apagado."
            )
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA public CASCADE")
            cursor.execute("CREATE SCHEMA public")
        self.stdout.write("O banco foi apagado.")
