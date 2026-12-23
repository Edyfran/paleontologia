from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from exemplos import acoes, artesaos, contas, dinotour, equipe, modelos3d, turismo
from exemplos.comum import Arquivos, travar_execucao


class Command(BaseCommand):
    help = (
        "Cria dados inventados em todas as áreas e as contas de teste. "
        "Exige PORTAL_EXEMPLOS=1."
    )

    def handle(self, *args, **options):
        if not settings.EXEMPLOS:
            raise CommandError(
                "Os exemplos estão desligados. Só em um portal de teste, ponha "
                "PORTAL_EXEMPLOS=1 no ambiente. Nada foi gravado."
            )
        arquivos = Arquivos()
        try:
            with transaction.atomic():
                travar_execucao()
                criados = self._criar(arquivos)
                # Por último: a senha e o destravamento da entrada são rápidos.
                senha = contas.carregar(self.stderr.write)
                self._enviar_para_aprovacao()
        except BaseException:
            arquivos.apagar()
            raise
        for rotulo, total in criados.items():
            self.stdout.write(f"{rotulo}: {total}")
        nomes = ", ".join(contas.de_teste())
        self.stdout.write(f"Contas de teste: {nomes}")
        self.stdout.write(f"Senha das contas de teste (só aparece agora): {senha}")

    def _criar(self, arquivos):
        avisar = self.stderr.write
        return {
            "Artesãos de exemplo criados": artesaos.carregar(arquivos, avisar),
            "Pessoas da equipe do catálogo criadas": equipe.carregar(arquivos),
            "Guias criados": turismo.carregar_guias(arquivos, avisar),
            "Sítios do Dinotour criados": dinotour.carregar(arquivos),
            "Locais criados": turismo.carregar_locais(),
            "Roteiros criados": turismo.carregar_roteiros(),
            "Ações criadas": acoes.carregar(arquivos),
            "Números do infográfico criados": acoes.carregar_numeros(),
            "Modelos 3D criados": modelos3d.carregar(arquivos),
        }

    def _enviar_para_aprovacao(self):
        for nome, enviar in (
            ("teste-artesao", artesaos.enviar_perfil_de_teste),
            ("teste-guia", turismo.enviar_roteiro_de_teste),
        ):
            conta = (
                get_user_model()
                .objects.filter(username=nome, email=contas.email(nome), is_active=True)
                .first()
            )
            if conta:
                enviar(conta)
