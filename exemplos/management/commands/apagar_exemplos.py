from django.core.management.base import BaseCommand
from django.db import transaction

from aprovacao.models import Envio
from exemplos import acoes, contas, dinotour, equipe, modelos3d, turismo
from exemplos.comum import travar_execucao


class Command(BaseCommand):
    help = "Apaga os dados inventados e as contas de teste. As categorias ficam."

    def handle(self, *args, **options):
        with transaction.atomic():
            apagados = self._apagar()
        for rotulo, total in apagados.items():
            self.stdout.write(f"{rotulo}: {total}")

    def _apagar(self):
        avisar = self.stderr.write
        travar_execucao()
        # As travas seguem a ordem do painel; a exclusão, a das ligações.
        pessoas, vinculos = contas.travar()
        roteiros = turismo.travar_roteiros(vinculos)
        _, envios = Envio.objects.filter(autor__in=pessoas).delete()
        for roteiro in roteiros:
            roteiro.delete()
        sitios = dinotour.travar()
        locais, ocultos = turismo.apagar_locais(avisar)
        total_de_sitios = dinotour.apagar(sitios, avisar)
        turismo.manter_ocultos(ocultos)
        total_de_acoes, numeros = acoes.apagar()
        modelos = modelos3d.apagar()
        pessoas_da_equipe = equipe.apagar()
        if conferir := contas.pessoas_a_conferir(pessoas):
            avisar(
                "Contas de teste cadastraram estas pessoas ou mudaram o acesso delas. "
                f"Confira se devem continuar: {', '.join(conferir)}."
            )
        apagadas, desativadas = contas.apagar(pessoas)
        return {
            "Envios apagados": envios.get("aprovacao.Envio", 0),
            "Roteiros apagados": len(roteiros),
            "Locais apagados": locais,
            "Sítios do Dinotour apagados": total_de_sitios,
            "Ações apagadas": total_de_acoes,
            "Números do infográfico apagados": numeros,
            "Modelos 3D apagados": modelos,
            "Pessoas da equipe do catálogo apagadas": pessoas_da_equipe,
            "Contas apagadas": apagadas,
            "Contas desativadas, por estarem em um registro": desativadas,
        }
