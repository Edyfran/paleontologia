"""O que mais de um assunto dos exemplos usa."""

from django.contrib.auth import get_user_model
from django.db import connection

from catalogo.models import Arquivo
from catalogo.servicos import gravar_arquivo

# Número da trava no banco. Só os dois comandos dos exemplos usam.
TRAVA = 0x6578656D706C6F


def travar_execucao():
    """Uma execução por vez. A trava é solta quando a transação termina."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [TRAVA])


class Arquivos:
    """Os arquivos gravados na execução, para apagar se ela falhar."""

    def __init__(self):
        self._gravados = []

    def gravar(self, campo, nome, conteudo):
        """`campo` é o `FileField` do modelo. Devolve o nome no disco."""
        self._gravados.append((campo.storage, nome))
        return campo.storage.save(nome, conteudo)

    def gravar_no_portfolio(self, portfolio, pk, par):
        """A imagem e a miniatura de um portfólio, pelo serviço do catálogo."""
        armazenamento = Arquivo._meta.get_field("arquivo").storage
        nomes = []
        try:
            gravar_arquivo(portfolio, pk, *par, nomes)
        finally:
            self._gravados += [(armazenamento, nome) for _, nome in nomes]

    def apagar(self):
        for armazenamento, nome in self._gravados:
            armazenamento.delete(nome)


def email_de_exemplo(nome):
    """A marca das contas inventadas. Nenhuma tela do portal grava este campo."""
    return f"{nome}@example.com"


def e_de_exemplo(conta):
    """Com a marca, continua sendo de exemplo mesmo que ganhe uma senha.

    As criadas antes da marca se reconhecem por não ter senha utilizável.
    """
    return (
        conta.email == email_de_exemplo(conta.username)
        or not conta.has_usable_password()
    )


def contato(numero):
    """Telefone que não é de ninguém e rede em um endereço reservado."""
    return {
        "telefone": f"(83) 90000-{numero:04}",
        "redes": [f"https://example.com/exemplo{numero:02}"],
    }


def desativada_pelo_apagar(conta):
    """Quem uma pessoa desativou ainda tem papel, permissão ou senha; esta, não."""
    return not (
        conta.is_active
        or conta.has_usable_password()
        or conta.is_superuser
        or conta.pode_modelos_3d
        or conta.pode_infografico
        or conta.vinculos.exists()
        or conta.user_permissions.exists()
        or conta.groups.exists()
    )


def conta_de_exemplo(nome, avisar):
    """A conta sem senha de um artesão ou guia inventado.

    Devolve (conta, preencher): `preencher` diz se ela é nova ou voltou agora. A
    conta é None se o nome já é de alguém.
    """
    usuarios = get_user_model().objects
    conta = usuarios.select_for_update(no_key=True).filter(username=nome).first()
    if conta is None:
        return usuarios.create_user(nome, email_de_exemplo(nome), None), True
    if not e_de_exemplo(conta):
        avisar(f"A conta {nome} é de alguém e ficou como está.")
        return None, False
    if not desativada_pelo_apagar(conta):
        return conta, False
    conta.is_active = True
    conta.save(update_fields=["is_active"])
    return conta, True
