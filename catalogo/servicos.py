"""Ações do catálogo. Quem chama confere a permissão antes."""

import re
import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from aprovacao import servicos as aprovacao
from aprovacao.models import Envio
from registro.servicos import registrar

from .models import IMAGENS_MAXIMAS, Arquivo, Categoria, Portfolio

SECAO = "artesaos"

MUDOU = (
    "Este portfólio mudou em outra aba ou aparelho. "
    "Recarregue a página e tente de novo. Nada foi gravado."
)


class NomeRepetido(Exception):
    pass


def _secao():
    from contas.models import Secao

    return Secao.objects.get(slug=SECAO)


def _slug_livre(nome):
    base = slugify(nome)[:60] or "categoria"
    slug, n = base, 1
    while Categoria.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug


def criar_categoria(nome, quem):
    # Outro pedido pode pegar o mesmo slug com um nome diferente: tenta de novo.
    for _ in range(3):
        try:
            with transaction.atomic():
                categoria = Categoria.objects.create(nome=nome, slug=_slug_livre(nome))
                registrar(quem, "criou", f"Categoria {nome}", secao=_secao())
            return categoria
        except IntegrityError:
            if Categoria.objects.filter(nome__iexact=nome).exists():
                break
    raise NomeRepetido


def renomear_categoria(categoria, nome, quem):
    try:
        with transaction.atomic():
            atual = Categoria.objects.select_for_update().get(pk=categoria.pk)
            antigo = atual.nome
            if antigo == nome:
                return
            atual.nome = nome
            atual.save(update_fields=["nome"])
            registrar(
                quem,
                "alterou",
                f"Categoria {nome}",
                secao=_secao(),
                detalhe=f"antes: {antigo}",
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
    if pendente:
        return pendente.dados, pendente
    return {c: getattr(portfolio, c) for c in Portfolio.CAMPOS_ENVIO}, None


def _montar_imagens(atuais, campos, novas):
    """A lista nova, a partir da atual e do que veio no formulário.

    `campos` é o POST. Cada nova é (lugar, bytes, legenda).
    """
    mencionadas = {
        achado[1]
        for nome in campos
        if (achado := re.fullmatch(r"imagem-(.+)-(descricao|remover)", nome))
    }
    if mencionadas - {item["id"] for item in atuais}:
        raise ValidationError(MUDOU)
    lista, principal_atual = [], None
    for item in atuais:
        prefixo = f"imagem-{item['id']}"
        if campos.get(f"{prefixo}-remover"):
            continue
        legenda = campos.get(f"{prefixo}-descricao", item["descricao"]).strip()
        lista.append({"id": item["id"], "descricao": legenda, "principal": False})
        if item["principal"]:
            principal_atual = item["id"]
    lugares = {}
    for lugar, conteudo, legenda in novas:
        lugares[lugar] = (str(uuid.uuid4()), conteudo)
        lista.append(
            {"id": lugares[lugar][0], "descricao": legenda, "principal": False}
        )
    if len(lista) > IMAGENS_MAXIMAS:
        raise ValidationError(
            f"São no máximo {IMAGENS_MAXIMAS} imagens. "
            "Marque alguma para remover ou envie menos arquivos."
        )
    if lista:
        escolhida = campos.get("principal", "")
        if escolhida in lugares:
            escolhida = lugares[escolhida][0]
        ids = [item["id"] for item in lista]
        if escolhida not in ids:
            escolhida = principal_atual or ids[0]
        lista[ids.index(escolhida)]["principal"] = True
    return lista, list(lugares.values())


def enviar_portfolio(portfolio, autor, *, descricao, links, novas, campos):
    """Grava os arquivos novos e põe o portfólio inteiro na fila."""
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
            imagens, arquivos = _montar_imagens(conteudo["imagens"], campos, novas)
            for pk, dados in arquivos:
                arquivo = Arquivo(pk=pk, portfolio=atual)
                nome = arquivo.arquivo.field.generate_filename(arquivo, "")
                gravados.append((pk, nome))
                arquivo.arquivo = armazenamento.save(nome, ContentFile(dados))
                arquivo.save(force_insert=True)
            aprovacao.enviar(
                autor,
                atual,
                _secao(),
                {"descricao": descricao, "links": links, "imagens": imagens},
            )
    except BaseException:
        # A transação desfez as linhas. Apaga só o arquivo que ficou sem linha.
        for pk, nome in gravados:
            if not Arquivo.objects.filter(pk=pk).exists():
                armazenamento.delete(nome)
        raise
