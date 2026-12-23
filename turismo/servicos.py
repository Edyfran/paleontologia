"""Ações do turismo. Quem chama confere a permissão antes.

Ordem das travas: vínculo do guia, roteiro, envio e, por último, os locais na
ordem de `pk`.
"""

from django.db import transaction

from aprovacao import servicos as aprovacao
from aprovacao.models import Envio
from config.comum import gravar_com_slug, mudancas_para_o_log
from contas.models import Secao, Vinculo
from contas.permissoes import SECAO_TURISMO
from dinotour.coordenadas import sitio_oculto_sem
from dinotour.models import Sitio
from dinotour.servicos import manter_sitio_escondido
from registro.servicos import registrar

from .models import GuiaDoRoteiro, Local, Roteiro


class LocalEmUso(Exception):
    def __init__(self, roteiros):
        """`roteiros` são os nomes dos publicados que passam pelo local."""
        super().__init__(roteiros)
        self.roteiros = roteiros


class LocalMudou(Exception):
    """Outra pessoa mudou o local depois que o formulário foi aberto."""


class SitioExcluido(Exception):
    """O sítio escolhido foi excluído depois que o formulário foi conferido."""


class PapelRetirado(Exception):
    pass


def _secao():
    return Secao.objects.get(slug=SECAO_TURISMO)


def _registrar(quem, acao, item, detalhe=""):
    registrar(quem, acao, item, secao=_secao(), detalhe=detalhe)


def _travar_sitios(escolhido, atual_pk=None):
    """Antes do local, a mesma ordem da exclusão de um sítio."""
    pks = {escolhido.pk if escolhido else None, atual_pk} - {None}
    sitios = Sitio.objects.select_for_update(no_key=True).order_by("pk")
    travados = {sitio.pk for sitio in sitios.filter(pk__in=pks)}
    if escolhido and escolhido.pk not in travados:
        raise SitioExcluido


@transaction.atomic
def criar_local(quem, dados):
    _travar_sitios(dados.get("sitio"))
    local = gravar_com_slug(Local(**dados), dados["nome"], "local")
    _registrar(quem, "criou", f"Local {local.nome}")
    return local


@transaction.atomic
def alterar_local(pk, quem, dados, versao=None):
    """`versao` é a que o formulário leu.

    Levanta `Local.DoesNotExist` se o local foi excluído nesse meio-tempo, e
    `LocalMudou` se foi alterado: uma aba antiga mostraria de novo as coordenadas
    que alguém acabou de ocultar.

    Devolve os nomes dos cadastros que continuam ocultos porque a ligação com o
    sítio, ao ser desfeita, mostraria as coordenadas.
    """
    sitio_pk = Local.objects.values_list("sitio", flat=True).get(pk=pk)
    _travar_sitios(dados.get("sitio"), sitio_pk)
    local = Local.objects.select_for_update().get(pk=pk)
    if (versao is not None and versao != local.versao) or local.sitio_id != sitio_pk:
        raise LocalMudou
    escondidos = []
    if sitio_pk and "sitio" in dados and dados["sitio"] != local.sitio:
        # Se só este local as escondia, vale para ele o que a pessoa escolheu.
        if sitio_oculto_sem(local) and not dados.get("ocultar_coordenadas"):
            dados = dados | {"ocultar_coordenadas": True}
            escondidos.append(dados.get("nome", local.nome))
        if nome := manter_sitio_escondido(sitio_pk, quem):
            escondidos.append(nome)
    campos = [c for c, valor in dados.items() if getattr(local, c) != valor]
    if not campos:
        return escondidos
    for campo in campos:
        setattr(local, campo, dados[campo])
    local.versao += 1
    local.save(update_fields=[*campos, "versao"])
    detalhe = mudancas_para_o_log(local, campos)
    _registrar(quem, "alterou", f"Local {local.nome}", detalhe)
    return escondidos


def _envios_de_roteiros():
    return Envio.objects.filter(tipo__app_label="turismo", tipo__model="roteiro")


@transaction.atomic
def excluir_local(pk, quem):
    """Devolve o nome e os sítios em que a opção de ocultar foi ligada."""
    sitio_pk = Local.objects.values_list("sitio", flat=True).get(pk=pk)
    _travar_sitios(None, sitio_pk)
    # A trava vem antes da consulta: quem está pondo o local em um roteiro termina
    # primeiro, e a consulta já enxerga o que ele gravou.
    local = Local.objects.select_for_update().only("nome", "sitio").get(pk=pk)
    usa = [{"local": local.pk}]
    publicados = list(
        Roteiro.objects.filter(pontos__contains=usa).values_list("nome", flat=True)
    )
    pendente = _envios_de_roteiros().filter(
        situacao=Envio.Situacao.PENDENTE, dados__pontos__contains=usa
    )
    if publicados or pendente.exists():
        raise LocalEmUso(publicados)
    escondido = manter_sitio_escondido(sitio_pk, quem) if sitio_pk else ""
    _registrar(quem, "excluiu", f"Local {local.nome}")
    nome = local.nome
    local.delete()
    return nome, [escondido] if escondido else []


def _travar_guia(vinculo):
    """Antes do roteiro, como na retirada do papel."""
    travado = (
        Vinculo.objects.select_for_update(of=("self",), no_key=True)
        .filter(pk=vinculo.pk)
        .first()
    )
    if travado is None:
        raise PapelRetirado


@transaction.atomic
def criar_roteiro(vinculo, autor, conteudo):
    """O roteiro vazio, a marcação de quem criou e o envio, tudo junto."""
    _travar_guia(vinculo)
    roteiro = gravar_com_slug(
        Roteiro(criador_id=vinculo.pk), conteudo["nome"], "roteiro"
    )
    GuiaDoRoteiro.objects.create(roteiro=roteiro, vinculo=vinculo)
    aprovacao.enviar(autor, roteiro, _secao(), conteudo)
    return roteiro


@transaction.atomic
def editar_roteiro(roteiro, autor, conteudo):
    atual = Roteiro.objects.select_for_update().filter(pk=roteiro.pk).first()
    if atual is None:
        raise aprovacao.AlvoInexistente
    if not atual.nome:
        # Ainda não tem endereço no site: um nome recusado não fica nele.
        gravar_com_slug(atual, conteudo["nome"], "roteiro")
    aprovacao.enviar(autor, atual, _secao(), conteudo)


def conteudo_em_edicao(roteiro, autor):
    """(conteúdo, envio pendente): o pendente ou, sem ele, o aprovado.

    O nunca publicado volta com o último recusado, para o guia corrigir.
    """
    pendente = Envio.pendentes.do_alvo(roteiro).filter(autor=autor).first()
    if pendente:
        return pendente.dados, pendente
    if not roteiro.nome:
        recusado = (
            _envios_de_roteiros()
            .filter(alvo_id=roteiro.pk, autor=autor)
            .order_by("pk")
            .last()
        )
        if recusado:
            return recusado.dados, None
    return {c: getattr(roteiro, c) for c in Roteiro.CAMPOS_ENVIO}, None


@transaction.atomic
def marcar(pk, vinculo, quem, faz):
    """Levanta `Roteiro.DoesNotExist` se não há roteiro publicado com este `pk`."""
    _travar_guia(vinculo)
    roteiro = Roteiro.objects.select_for_update().exclude(nome="").get(pk=pk)
    marcas = GuiaDoRoteiro.objects.filter(roteiro=roteiro, vinculo=vinculo)
    if marcas.exists() == faz:
        return
    if faz:
        GuiaDoRoteiro.objects.create(roteiro=roteiro, vinculo=vinculo)
    else:
        marcas.delete()
    detalhe = "passou a fazer" if faz else "deixou de fazer"
    _registrar(quem, "alterou", f"Roteiro {roteiro}", detalhe)


@transaction.atomic
def excluir_roteiro(pk, quem):
    """Recusa o que esperava aprovação e apaga."""
    roteiro = Roteiro.objects.select_for_update().get(pk=pk)
    for envio in Envio.pendentes.do_alvo(roteiro):
        aprovacao.recusar(envio, quem)
    nome = str(roteiro)
    _registrar(quem, "excluiu", f"Roteiro {nome}")
    roteiro.delete()
    return nome


def com_situacao(roteiros):
    """Põe `rotulo` e `situacao` em cada um, com uma consulta só."""
    ultimos = {}
    for envio in (
        _envios_de_roteiros()
        .filter(alvo_id__in=[r.pk for r in roteiros])
        .order_by("pk")
    ):
        ultimos[envio.alvo_id] = envio
    for roteiro in roteiros:
        envio = ultimos.get(roteiro.pk)
        situacao = envio.situacao if envio else None
        proposto = envio.dados.get("nome") if envio else None
        roteiro.rotulo = roteiro.nome or proposto or roteiro.slug
        if situacao == Envio.Situacao.PENDENTE:
            roteiro.situacao = (
                "Publicado, com mudança esperando aprovação"
                if roteiro.nome
                else "Esperando aprovação"
            )
        elif situacao == Envio.Situacao.RECUSADO:
            roteiro.situacao = (
                "Publicado. A última mudança foi recusada"
                if roteiro.nome
                else "Recusado, ainda não publicado"
            )
        else:
            roteiro.situacao = "Publicado" if roteiro.nome else "Não publicado"
    return roteiros
