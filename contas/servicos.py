"""Cadastro de pessoas e papéis. Quem chama confere a permissão antes."""

from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.views.decorators.debug import sensitive_variables

from aprovacao import servicos as aprovacao
from aprovacao.models import Envio
from registro.servicos import registrar

from . import bloqueio, permissoes
from .models import FotoDePerfil, Perfil, Secao, Usuario, Vinculo


class SenhaProvisoria(Exception):
    """Com senha provisória, a pessoa não recebe poder novo.

    Quem definiu a senha ainda a conhece e herdaria o poder dado.
    """


def _travar(pessoa):
    # `no_key`: gravar um registro trava o autor pela chave estrangeira, e as
    # duas travas precisam conviver.
    return Usuario.objects.select_for_update(no_key=True).get(pk=pessoa.pk)


@sensitive_variables("senha", "password")
def cadastrar(*, quem, username, first_name, last_name, senha, papel, secao):
    """Pessoa nova, com senha provisória e um papel."""
    # Sem o decorador do `atomic`: ele deixaria a senha à vista no relatório de erro.
    with transaction.atomic():
        usuario = Usuario.objects.create_user(
            username=username,
            password=senha,
            first_name=first_name,
            last_name=last_name,
            deve_trocar_senha=True,
        )
        # Um registro só para a pessoa e o papel. É o único caminho que cria um
        # administrador já com senha provisória.
        _criar_vinculo(usuario, papel, secao, quem)
    return usuario


def _registrar_papel(quem, acao, vinculo):
    item = f"{vinculo.usuario.get_username()} ({vinculo.get_papel_display()})"
    registrar(quem, acao, item, secao=vinculo.secao)


@transaction.atomic
def dar_papel(usuario, papel, secao, quem):
    # Confere na linha travada: a senha pode ter sido redefinida agora há pouco.
    if _travar(usuario).deve_trocar_senha and papel == Vinculo.Papel.ADMINISTRADOR:
        raise SenhaProvisoria
    return _criar_vinculo(usuario, papel, secao, quem)


def _criar_vinculo(usuario, papel, secao, quem):
    vinculo = Vinculo.objects.create(
        usuario=usuario, papel=papel, secao=Secao.objects.get(slug=secao)
    )
    _registrar_papel(quem, "criou", vinculo)
    return vinculo


@transaction.atomic
def remover_papel(vinculo, quem):
    """Tira o papel e recusa o que ainda esperava aprovação por causa dele."""
    # Trava antes de listar os pendentes: um envio feito ao mesmo tempo ou já
    # aparece na lista, ou encontra o perfil apagado e falha.
    # `of`: a ordenação junta a seção, que não pode ser travada aqui.
    travado = (
        Vinculo.objects.select_for_update(of=("self",)).filter(pk=vinculo.pk).first()
    )
    Perfil.objects.select_for_update().filter(vinculo_id=vinculo.pk).first()
    # Depois do perfil, os portfólios, sempre na ordem de `pk`.
    list(vinculo.portfolios.select_for_update().order_by("pk"))
    # Depois, os roteiros que criou, também na ordem de `pk`.
    list(vinculo.roteiros.select_for_update().order_by("pk"))
    if travado is None:
        # Outro pedido já tirou: não há o que fazer nem o que registrar.
        return
    if vinculo.tem_perfil:
        aprovacao.recusar_pendentes(vinculo.usuario, vinculo.secao, quem)
    # O roteiro nunca publicado some. O publicado fica no ar, sem criador.
    vinculo.roteiros.filter(nome="").delete()
    _registrar_papel(quem, "excluiu", vinculo)
    vinculo.delete()


def gravar_foto(perfil, imagem, gravar):
    """Cria a foto com os bytes já regravados e devolve o id, em texto.

    `gravar` recebe o campo, o nome e o conteúdo, e devolve o nome no disco.
    """
    foto = FotoDePerfil(perfil=perfil)
    campo = foto.arquivo.field
    nome = campo.generate_filename(foto, "")
    foto.arquivo = gravar(campo, nome, ContentFile(imagem))
    foto.save(force_insert=True)
    return str(foto.pk)


def enviar_perfil(vinculo, autor, dados, *, foto=None, remover_foto=False):
    """Põe o perfil na fila. Tirar o endereço do site não espera a aprovação.

    `foto` são os bytes já regravados, ou None. Só o guia tem foto.
    """
    gravados = []

    def gravar(campo, nome, conteudo):
        # Antes de gravar, para sair também o que ficar pela metade.
        gravados.append((campo.storage, nome))
        return campo.storage.save(nome, conteudo)

    try:
        with transaction.atomic():
            Perfil.objects.get_or_create(vinculo=vinculo)
            # Trava antes de ler o que há: outra aba espera esta terminar.
            perfil = (
                Perfil.objects.select_for_update().filter(vinculo_id=vinculo.pk).first()
            )
            if perfil is None:
                raise aprovacao.AlvoInexistente
            if dados.get("publicar_endereco") is False and perfil.publicar_endereco:
                _tirar_endereco_do_site(perfil, vinculo, autor)
            if vinculo.papel == Vinculo.Papel.GUIA:
                atual = "" if remover_foto else _foto_em_edicao(perfil, autor)
                nova = gravar_foto(perfil, foto, gravar) if foto else atual
                # Quem não tem foto nem mandou uma não a vê na fila.
                if nova or perfil.foto:
                    dados = dados | {"foto": nova}
            aprovacao.enviar(autor, perfil, vinculo.secao, dados)
    except BaseException:
        # A transação desfez a linha. Apaga só o arquivo que ficou sem ela.
        for armazenamento, nome in gravados:
            if not FotoDePerfil.objects.filter(arquivo=nome).exists():
                armazenamento.delete(nome)
        raise


def _tirar_endereco_do_site(perfil, vinculo, autor):
    # Com `save`, e não `update`: o sinal dele pede os PDFs de novo.
    perfil.publicar_endereco = False
    perfil.save(update_fields=["publicar_endereco"])
    registrar(
        autor,
        "alterou",
        autor.get_username(),
        secao=vinculo.secao,
        detalhe="endereço fora do site",
    )


def _foto_em_edicao(perfil, autor):
    """A do envio pendente ou, sem ele, a aprovada."""
    pendente = Envio.pendentes.do_alvo(perfil).filter(autor=autor).first()
    return pendente.dados.get("foto", perfil.foto) if pendente else perfil.foto


@transaction.atomic
def salvar_permissoes(autor, pessoa, *, pode_modelos_3d, pode_infografico, is_active):
    """Grava as permissões avulsas e se a conta está ativa.

    Trava os administradores do portal e confere o autor de novo: sem isso, dois
    deles poderiam se desativar ao mesmo tempo e o portal ficaria sem nenhum.
    """
    travados = {
        u.pk: u
        # `no_key`: gravar um registro trava o autor pela chave estrangeira, e as
        # duas travas precisam conviver.
        for u in Usuario.objects.select_for_update(no_key=True)
        .filter(Q(is_superuser=True) | Q(pk=pessoa.pk))
        .order_by("pk")
    }
    atual = travados.get(autor.pk)
    if atual is None or not permissoes.administra_portal(atual):
        raise PermissionDenied
    alvo = travados[pessoa.pk]
    if alvo.deve_trocar_senha and (
        (pode_modelos_3d and not alvo.pode_modelos_3d)
        or (pode_infografico and not alvo.pode_infografico)
    ):
        raise SenhaProvisoria
    if alvo.is_active and not is_active:
        alvo.versao_sessao += 1
    # Compara com a linha travada, e não com a que o formulário leu antes.
    mudancas = []
    for campo, rotulo, valor in (
        ("pode_modelos_3d", "modelos na biblioteca 3D", pode_modelos_3d),
        ("pode_infografico", "números do infográfico", pode_infografico),
        ("is_active", "conta ativa", is_active),
    ):
        if getattr(alvo, campo) != valor:
            mudancas.append(f"{rotulo}: {'sim' if valor else 'não'}")
            setattr(alvo, campo, valor)
    alvo.save(
        update_fields=[
            "pode_modelos_3d",
            "pode_infografico",
            "is_active",
            "versao_sessao",
        ]
    )
    if mudancas:
        registrar(autor, "alterou", alvo.get_username(), detalhe="; ".join(mudancas))


@sensitive_variables("senha", "password")
def redefinir_senha(autor, pessoa, senha):
    """Senha provisória nova: encerra as sessões e destranca a conta."""
    # Sem o decorador do `atomic`: ele deixaria a senha à vista no relatório de erro.
    with transaction.atomic():
        alvo = _travar(pessoa)
        if not permissoes.pode_redefinir_senha(Usuario.objects.get(pk=autor.pk), alvo):
            raise PermissionDenied
        alvo.set_password(senha)
        alvo.deve_trocar_senha = True
        alvo.versao_sessao += 1
        alvo.save(update_fields=["password", "deve_trocar_senha", "versao_sessao"])
        bloqueio.destrancar(alvo.get_username())
        registrar(autor, "alterou", alvo.get_username(), detalhe="senha redefinida")
