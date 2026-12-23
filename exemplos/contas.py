"""As contas de teste, uma por papel, e o fim de todas as contas dos exemplos."""

import secrets

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import ProtectedError, Q

from catalogo.models import Portfolio
from contas import bloqueio
from contas.models import Perfil, Secao, Vinculo
from registro.models import Registro

from . import artesaos, turismo
from .comum import desativada_pelo_apagar, e_de_exemplo

PERMISSOES = ("is_superuser", "pode_modelos_3d", "pode_infografico")


def email(nome):
    """Nenhuma tela do portal grava este domínio: é a marca da conta de teste."""
    return f"{nome}@exemplos.invalid"


def de_teste():
    """Nome -> (papel e seção, ou None; permissão avulsa, ou None)."""
    secoes = Secao.objects.order_by("slug").values_list("slug", flat=True)
    return {
        "teste-administrador": (None, "is_superuser"),
        **{f"teste-admin-{s}": (("administrador", s), None) for s in secoes},
        "teste-artesao": (("artesao", "artesaos"), None),
        "teste-guia": (("guia", "turismo"), None),
        "teste-modelos-3d": (None, "pode_modelos_3d"),
        "teste-infografico": (None, "pode_infografico"),
    }


def carregar(avisar):
    """Cria ou repõe as contas. Devolve a senha nova, igual para todas."""
    senha = secrets.token_urlsafe(12)
    usuarios = get_user_model().objects
    for nome, (papel, permissao) in de_teste().items():
        conta = usuarios.select_for_update(no_key=True).filter(username=nome).first()
        if conta and conta.email != email(nome):
            avisar(f"A conta {nome} é de alguém e ficou como está.")
            continue
        if conta is None:
            conta = get_user_model()(username=nome, email=email(nome))
        elif desativada_pelo_apagar(conta):
            conta.is_active = True
        if conta.is_active and permissao:
            setattr(conta, permissao, True)
        conta.set_password(senha)
        conta.deve_trocar_senha = False
        conta.save()
        bloqueio.destrancar(nome)
        if conta.is_active and papel:
            _dar_papel(conta, *papel)
    return senha


def _dar_papel(conta, papel, secao):
    vinculo, _ = Vinculo.objects.get_or_create(
        usuario=conta, papel=papel, secao=Secao.objects.get(slug=secao)
    )
    if not vinculo.tem_perfil:
        return
    Perfil.objects.get_or_create(vinculo=vinculo)
    if papel == Vinculo.Papel.ARTESAO:
        Portfolio.objects.get_or_create(
            vinculo=vinculo, categoria=artesaos.primeira_categoria()
        )


def travar():
    """As contas dos exemplos e o que é delas.

    A ordem é a da retirada de um papel: conta, vínculo, perfil e portfólio.
    """
    usuarios = get_user_model().objects
    teste = Q()
    for nome in de_teste():
        teste |= Q(username=nome, email=email(nome))
    exemplo = Q(username__in=[*artesaos.usuarios(), *turismo.GUIAS])
    contas = [
        conta
        for conta in usuarios.select_for_update(no_key=True)
        .filter(teste | exemplo)
        .order_by("pk")
        if conta.email == email(conta.username) or e_de_exemplo(conta)
    ]
    vinculos = list(
        Vinculo.objects.select_for_update(of=("self",))
        .filter(usuario__in=contas)
        .order_by("pk")
    )
    for modelo in (Perfil, Portfolio):
        list(
            modelo.objects.select_for_update(of=("self",))
            .filter(vinculo__in=vinculos)
            .order_by("pk")
        )
    return contas, vinculos


def pessoas_a_conferir(contas):
    """Quem não é exemplo e teve o acesso mudado por uma destas contas.

    Sai do log, que cita `nome` ou `nome (papel)`.
    """
    papeis = tuple(f" ({rotulo})" for rotulo in Vinculo.Papel.labels)
    citados = set()
    itens = Registro.objects.filter(autor__in=contas).values_list("item", flat=True)
    for item in itens.distinct():
        for papel in papeis:
            item = item.removesuffix(papel)
        citados.add(item)
    return list(
        get_user_model()
        .objects.filter(username__in=citados)
        .exclude(pk__in=[conta.pk for conta in contas])
        .order_by("username")
        .values_list("username", flat=True)
    )


def apagar(contas):
    """Devolve (apagadas, desativadas)."""
    apagadas = desativadas = 0
    for conta in contas:
        # Os arquivos dos portfólios saem do disco quando a transação termina.
        Vinculo.objects.filter(usuario=conta).delete()
        try:
            with transaction.atomic():
                conta.delete()
            apagadas += 1
        except ProtectedError:
            # O log, a foto confirmada e o envio decidido continuam citando a conta.
            _tirar_o_acesso(conta)
            desativadas += 1
    return apagadas, desativadas


def _tirar_o_acesso(conta):
    for campo in (*PERMISSOES, "is_staff", "is_active"):
        setattr(conta, campo, False)
    conta.set_unusable_password()
    conta.versao_sessao += 1
    conta.save()
    conta.user_permissions.clear()
    conta.groups.clear()
