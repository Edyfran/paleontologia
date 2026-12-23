import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalogo import exemplos, imagens, servicos
from catalogo.models import Arquivo, Categoria, Portfolio
from contas.models import Perfil, Secao, Vinculo


def _categoria(nome, cor, tecnicas):
    """A que já existe fica como está."""
    existente = Categoria.objects.filter(nome__iexact=nome).first()
    return existente or Categoria.objects.create(
        nome=nome, cor=cor, tecnicas=tecnicas, slug=servicos.slug_livre(nome)
    )


def _criar(numero, nome, categoria, tecnicas, secao, gravados):
    pessoa = get_user_model().objects.create_user(
        username=exemplos.usuario(numero), password=None
    )
    vinculo = Vinculo.objects.create(
        usuario=pessoa, papel=Vinculo.Papel.ARTESAO, secao=secao
    )
    Perfil.objects.create(
        vinculo=vinculo, nome_publico=nome, **exemplos.contato(numero)
    )
    portfolio = Portfolio.objects.create(
        vinculo=vinculo,
        categoria=categoria,
        descricao=exemplos.DESCRICAO.format(tecnicas=tecnicas.lower()),
    )

    def gravar(desenho):
        # O mesmo caminho das imagens enviadas, com a miniatura.
        par = imagens.processar(desenho, miniatura=True)
        pk = str(uuid.uuid4())
        servicos.gravar_arquivo(portfolio, pk, *par, gravados)
        return pk

    portfolio.foto = gravar(exemplos.avatar(categoria.cor))
    portfolio.imagens = [
        {
            "id": gravar(exemplos.produto(numero * 3 + n)),
            "descricao": f"Peça de exemplo {n + 1}",
        }
        for n in range(3)
    ]
    portfolio.save(update_fields=["foto", "imagens"])


class Command(BaseCommand):
    help = "Cria dez artesãos inventados, para testar. Exige PORTAL_EXEMPLOS=1."

    def handle(self, *args, **options):
        if not settings.EXEMPLOS:
            raise CommandError(
                "Os exemplos estão desligados. Só em um portal de teste, ponha "
                "PORTAL_EXEMPLOS=1 no ambiente. Nada foi gravado."
            )
        gravados, criados, numero = [], 0, 0
        try:
            with transaction.atomic():
                secao = Secao.objects.select_for_update(no_key=True).get(
                    slug="artesaos"
                )
                for nome, cor, tecnicas, artesaos in exemplos.CATEGORIAS:
                    categoria = _categoria(nome, cor, tecnicas)
                    for artesao in artesaos:
                        numero += 1
                        usuarios = get_user_model().objects
                        existente = usuarios.filter(
                            username=exemplos.usuario(numero)
                        ).first()
                        if existente:
                            if existente.has_usable_password():
                                self.stderr.write(
                                    f"A conta {existente.username} é de alguém e "
                                    "ficou como está."
                                )
                            continue
                        _criar(numero, artesao, categoria, tecnicas, secao, gravados)
                        criados += 1
        except BaseException:
            armazenamento = Arquivo._meta.get_field("arquivo").storage
            for _, nome in gravados:
                armazenamento.delete(nome)
            raise
        self.stdout.write(f"Artesãos de exemplo criados: {criados}")
