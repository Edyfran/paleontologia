from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from aprovacao.models import Envio
from catalogo import exemplos
from catalogo.models import Portfolio
from registro.models import Registro

TOTAL = sum(len(artesaos) for *_, artesaos in exemplos.CATEGORIAS)


class Command(BaseCommand):
    help = "Apaga os artesãos de exemplo. As categorias ficam."

    def handle(self, *args, **options):
        nomes = [exemplos.usuario(n) for n in range(1, TOTAL + 1)]
        with transaction.atomic():
            contas = [
                pessoa
                for pessoa in get_user_model().objects.filter(username__in=nomes)
                # Com senha, a conta passou a ser de alguém: fica.
                if not pessoa.has_usable_password()
            ]
            Envio.objects.filter(autor__in=contas).delete()
            # Os arquivos saem do disco junto, quando a transação termina.
            Portfolio.objects.filter(vinculo__usuario__in=contas).delete()
            # O log não se apaga: a conta que já fez algo fica, sem acesso.
            com_registro = Registro.objects.filter(autor__in=contas)
            manter = set(com_registro.values_list("autor", flat=True))
            for pessoa in contas:
                if pessoa.pk in manter:
                    pessoa.is_active = False
                    pessoa.save(update_fields=["is_active"])
                else:
                    pessoa.delete()
        self.stdout.write(f"Artesãos de exemplo apagados: {len(contas)}")
        if manter:
            self.stdout.write(f"Contas desativadas, por estarem no log: {len(manter)}")
