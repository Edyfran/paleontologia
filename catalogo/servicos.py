"""Ações do catálogo. Quem chama confere a permissão antes."""

import re
import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from aprovacao import servicos as aprovacao
from aprovacao.models import Envio
from config.comum import apagar_depois
from contas.models import Secao
from registro.servicos import registrar

from .models import (
    IMAGENS_DEMAIS,
    IMAGENS_MAXIMAS,
    Arquivo,
    Categoria,
    Credito,
    Portfolio,
)

SECAO = "artesaos"

MUDOU = (
    "Este portfólio mudou em outra aba ou aparelho. "
    "Recarregue a página e tente de novo. Nada foi gravado."
)


class NomeRepetido(Exception):
    pass


def _secao():
    return Secao.objects.get(slug=SECAO)


def slug_livre(nome):
    base = slugify(nome)[:60] or "categoria"
    slug, n = base, 1
    while Categoria.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug


def criar_categoria(nome, cor, tecnicas, quem):
    # Outro pedido pode pegar o mesmo slug com um nome diferente: tenta de novo.
    for _ in range(3):
        try:
            with transaction.atomic():
                categoria = Categoria.objects.create(
                    nome=nome, cor=cor, tecnicas=tecnicas, slug=slug_livre(nome)
                )
                registrar(quem, "criou", f"Categoria {nome}", secao=_secao())
            return categoria
        except IntegrityError:
            if Categoria.objects.filter(nome__iexact=nome).exists():
                break
    raise NomeRepetido


def renomear_categoria(categoria, nome, cor, tecnicas, quem):
    """Grava o nome, a cor e as técnicas, e registra o que mudou."""
    try:
        with transaction.atomic():
            atual = Categoria.objects.select_for_update().get(pk=categoria.pk)
            detalhes = []
            if atual.nome != nome:
                detalhes.append(f"antes: {atual.nome}")
            if atual.cor != cor:
                detalhes.append(f"cor: {cor}")
            if atual.tecnicas != tecnicas:
                detalhes.append("técnicas")
            if not detalhes:
                return
            atual.nome, atual.cor, atual.tecnicas = nome, cor, tecnicas
            atual.save(update_fields=["nome", "cor", "tecnicas"])
            registrar(
                quem,
                "alterou",
                f"Categoria {nome}",
                secao=_secao(),
                detalhe="; ".join(detalhes),
            )
    except IntegrityError:
        raise NomeRepetido from None


@transaction.atomic
def criar_portfolio(vinculo, categoria, quem):
    portfolio = Portfolio.objects.create(vinculo=vinculo, categoria=categoria)
    registrar(quem, "criou", portfolio.nome_no_log(vinculo.usuario), secao=_secao())
    return portfolio


def conteudo_em_edicao(portfolio, autor):
    """(conteúdo, envio pendente): o pendente ou, sem ele, o aprovado."""
    pendente = Envio.pendentes.do_alvo(portfolio).filter(autor=autor).first()
    conteudo = {c: getattr(portfolio, c) for c in Portfolio.CAMPOS_ENVIO}
    # Um envio antigo pode não ter todos os campos: aí vale o aprovado.
    if pendente:
        conteudo |= pendente.dados
    return conteudo, pendente


def _montar_imagens(atuais, campos, novas):
    """A lista nova, a partir da atual e do que veio no formulário.

    `campos` é o POST. Cada nova é (id, legenda).
    """
    mencionadas = {
        achado[1]
        for nome in campos
        if (achado := re.fullmatch(r"imagem-(.+)-(descricao|remover)", nome))
    }
    if mencionadas - {item["id"] for item in atuais}:
        raise ValidationError(MUDOU)
    lista = []
    for item in atuais:
        prefixo = f"imagem-{item['id']}"
        if campos.get(f"{prefixo}-remover"):
            continue
        legenda = campos.get(f"{prefixo}-descricao", item["descricao"]).strip()
        lista.append({"id": item["id"], "descricao": legenda})
    lista += [{"id": pk, "descricao": legenda} for pk, legenda in novas]
    if len(lista) > IMAGENS_MAXIMAS:
        raise ValidationError(IMAGENS_DEMAIS)
    return lista


def gravar_arquivo(portfolio, pk, imagem, miniatura, gravados):
    """Grava a imagem já regravada e a miniatura.

    Cada nome vai para `gravados` antes, para quem chama apagar se algo falhar.
    """
    arquivo = Arquivo(pk=pk, portfolio=portfolio)
    armazenamento = arquivo.arquivo.storage
    for campo, dados in (("arquivo", imagem), ("miniatura", miniatura)):
        nome = arquivo.arquivo.field.generate_filename(arquivo, "")
        gravados.append((pk, nome))
        setattr(arquivo, campo, armazenamento.save(nome, ContentFile(dados)))
    arquivo.save(force_insert=True)
    return arquivo


def enviar_portfolio(portfolio, autor, *, descricao, links, foto, novas, campos):
    """Grava os arquivos novos e põe o portfólio inteiro na fila.

    `foto` é o par (imagem, miniatura) ou None. Cada nova é (par, legenda).
    """
    gravados = []
    armazenamento = Arquivo._meta.get_field("arquivo").storage
    try:
        with transaction.atomic():
            # Trava antes de ler o que há: outra aba espera esta terminar.
            atual = (
                Portfolio.objects.select_for_update().filter(pk=portfolio.pk).first()
            )
            if atual is None:
                raise aprovacao.AlvoInexistente
            conteudo, _ = conteudo_em_edicao(atual, autor)
            ids = [str(uuid.uuid4()) for _ in novas]
            legendas = [
                (pk, legenda) for pk, (_, legenda) in zip(ids, novas, strict=True)
            ]
            imagens = _montar_imagens(conteudo["imagens"], campos, legendas)
            for pk, (par, _) in zip(ids, novas, strict=True):
                gravar_arquivo(atual, pk, *par, gravados)
            nova_foto = conteudo["foto"]
            if campos.get("foto-remover"):
                nova_foto = ""
            if foto:
                nova_foto = str(uuid.uuid4())
                gravar_arquivo(atual, nova_foto, *foto, gravados)
            dados = {"descricao": descricao, "links": links}
            dados |= {"foto": nova_foto, "imagens": imagens}
            aprovacao.enviar(autor, atual, _secao(), dados)
    except BaseException:
        # A transação desfez as linhas. Apaga só o arquivo que ficou sem linha.
        for pk, nome in gravados:
            if not Arquivo.objects.filter(pk=pk).exists():
                armazenamento.delete(nome)
        raise


class GrupoCheio(Exception):
    pass


def salvar_credito(pk, *, grupo, nome, ordem, imagem, remover_imagem, quem):
    """Cria (sem `pk`) ou altera. `imagem` são os bytes já regravados, ou None."""
    gravado = None
    armazenamento = Credito._meta.get_field("imagem").storage
    try:
        with transaction.atomic():
            # Uma gravação por vez, senão duas passariam juntas do limite.
            secao = Secao.objects.select_for_update(no_key=True).get(slug=SECAO)
            credito = Credito.objects.get(pk=pk) if pk else Credito()
            outros = Credito.objects.filter(grupo=grupo).exclude(pk=pk)
            if credito.grupo != grupo and outros.count() >= Credito.MAXIMO_POR_GRUPO:
                raise GrupoCheio
            mudam = [
                campo
                for campo, valor in (("grupo", grupo), ("nome", nome), ("ordem", ordem))
                if getattr(credito, campo) != valor
            ]
            credito.grupo, credito.nome, credito.ordem = grupo, nome, ordem
            if imagem or (remover_imagem and credito.imagem):
                apagar_depois(credito.imagem)
                credito.imagem = ""
                mudam.append("imagem")
            if imagem:
                nome_no_disco = credito.imagem.field.generate_filename(credito, "")
                gravado = armazenamento.save(nome_no_disco, ContentFile(imagem))
                credito.imagem = gravado
            if pk and not mudam:
                return
            credito.save()
            registrar(
                quem,
                "alterou" if pk else "criou",
                credito.nome_no_log(),
                secao=secao,
                detalhe=", ".join(mudam) if pk else "",
            )
    except BaseException:
        if gravado:
            armazenamento.delete(gravado)
        raise


@transaction.atomic
def excluir_credito(pk, quem):
    credito = Credito.objects.select_for_update().filter(pk=pk).first()
    if credito is None:
        return
    registrar(quem, "excluiu", credito.nome_no_log(), secao=_secao())
    credito.delete()
