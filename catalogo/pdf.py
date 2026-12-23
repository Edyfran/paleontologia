"""Os PDFs do catálogo: o que mostram, quando são refeitos e o download.

O desenho é montado em `montagem.py`. As categorias são guardadas pelo `pk`, e o
PDF completo, com a chave `None`.
"""

import hashlib
import json
import logging
import os
import subprocess
import sys
import threading
import time

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import connection, transaction

from . import publico
from .models import Arquivo, Credito, PdfGuardado

log = logging.getLogger(__name__)

# Quando este processo do portal iniciou a última geração.
_ultimo = None

# Mude quando o desenho mudar (template, estilo, artes ou fontes).
VERSAO = "2"
TRAVA = 0x636174616C6F67  # "catalog"
ESPERA = 10  # Segundos, para juntar mudanças seguidas em uma geração.
PRIORIDADE = 15  # A do `nice`: quanto maior, menos o processo atrapalha o portal.


def _artesao(portfolio, arquivos):
    perfil = portfolio.vinculo.perfil
    contato = [
        ("WhatsApp", perfil.whatsapp),
        ("Telefone", perfil.telefone),
        ("E-mail", perfil.email_publico),
        *(("Redes e site", rede) for rede in perfil.redes),
        ("Cidade", perfil.cidade),
        ("Endereço", perfil.endereco_publico),
    ]

    def imagem(item):
        if item and item["id"] in arquivos:
            return {"arquivo": arquivos[item["id"]], "alt": item["alt"]}

    produtos = [imagem(item) for item in publico.imagens_de(portfolio)]
    return {
        "nome": perfil.nome_publico,
        "descricao": portfolio.descricao,
        "contato": [[rotulo, valor] for rotulo, valor in contato if valor],
        "foto": imagem(publico.foto_de(portfolio)),
        "produtos": [p for p in produtos if p],
    }


def _catalogos(categoria=None):
    """{chave: dados} de cada PDF que tem alguém, com o completo."""
    portfolios = publico.publicados()
    if categoria:
        portfolios = portfolios.filter(categoria=categoria)
    portfolios = list(portfolios)
    arquivos = {
        str(pk): nome
        for pk, nome in Arquivo.objects.filter(portfolio__in=portfolios).values_list(
            "pk", "arquivo"
        )
    }
    categorias = {}
    for portfolio in portfolios:
        cat = portfolio.categoria
        dados_da_categoria = {
            "id": cat.pk,
            "nome": cat.nome,
            "cor": cat.cor,
            "tecnicas": cat.tecnicas,
            "artesaos": [],
        }
        categorias.setdefault(cat.pk, dados_da_categoria)["artesaos"].append(
            _artesao(portfolio, arquivos)
        )
    if not categorias:
        return {}
    creditos = {grupo: [] for grupo in Credito.Grupo.values}
    for credito in Credito.objects.all():
        creditos[credito.grupo].append(
            {"nome": credito.nome, "imagem": credito.imagem.name or ""}
        )
    comum = {"equipe": creditos["equipe"], "realizadores": creditos["realizador"]}
    ordem = sorted(categorias.values(), key=lambda c: (c["nome"].casefold(), c["id"]))
    catalogos = {c["id"]: {"completo": False, "categorias": [c]} | comum for c in ordem}
    catalogos[None] = {"completo": True, "categorias": ordem} | comum
    return catalogos


def dados(categoria=None):
    """Tudo o que o PDF mostra, em listas e textos simples. `None` se não há ninguém."""
    catalogos = _catalogos(categoria)
    return catalogos.get(categoria.pk if categoria else None)


def impressao(conteudo):
    texto = json.dumps([VERSAO, conteudo], sort_keys=True)
    return hashlib.sha256(texto.encode()).hexdigest()


def impressao_atual(categoria=None):
    """A impressão do PDF de agora, ou None se não há quem mostrar."""
    conteudo = dados(categoria)
    return conteudo and impressao(conteudo)


def _situacao():
    """({chave: (dados, impressão)} de agora, {chave: impressão} do que há)."""
    agora = {
        chave: (conteudo, impressao(conteudo))
        for chave, conteudo in _catalogos().items()
    }
    guardados = dict(PdfGuardado.objects.values_list("categoria_id", "impressao"))
    return agora, guardados


def desatualizados():
    agora, guardados = _situacao()
    return {chave: marca for chave, (_, marca) in agora.items()} != guardados


def _trava(funcao):
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {funcao}(%s)", [TRAVA])
        return cursor.fetchone()[0]


def _guardar(chave, marca, conteudo):
    """Troca o PDF guardado. O arquivo antigo só sai depois do novo estar pronto."""
    armazenamento = PdfGuardado._meta.get_field("arquivo").storage
    nome = None
    try:
        with transaction.atomic():
            guardado = PdfGuardado.objects.filter(categoria_id=chave).first()
            guardado = guardado or PdfGuardado(categoria_id=chave)
            antigo = guardado.arquivo.name
            nome = guardado.arquivo.field.generate_filename(guardado, "")
            nome = armazenamento.save(nome, ContentFile(conteudo))
            guardado.arquivo, guardado.impressao = nome, marca
            guardado.save()
            if antigo:
                transaction.on_commit(lambda: armazenamento.delete(antigo), robust=True)
    except BaseException:
        if nome:
            armazenamento.delete(nome)
        raise


class FalhaNaGeracao(RuntimeError):
    """Algum PDF não foi montado. O motivo está no log."""


def _refazer():
    """Uma passada: apaga os PDFs sem ninguém e refaz os que não batem.

    A falha de um não impede os outros: `FalhaNaGeracao` só sai no fim.
    """
    from . import montagem

    agora, guardados = _situacao()
    for guardado in PdfGuardado.objects.all():
        if guardado.categoria_id not in agora:
            guardado.delete()
    falhas = 0
    for chave, (conteudo, marca) in agora.items():
        if guardados.get(chave) == marca:
            continue
        try:
            _guardar(chave, marca, montagem.pdf(conteudo))
        except Exception:
            falhas += 1
            log.exception("O PDF da categoria %s não foi gerado.", chave or "completa")
    if falhas:
        raise FalhaNaGeracao(f"PDFs que falharam: {falhas}")


def atualizar(espera=0):
    """Deixa os PDFs em dia. Um processo por vez: quem não pega a trava sai.

    Depois de soltar a trava, confere de novo: quem tentou pegá-la enquanto
    terminávamos já desistiu, e a mudança dele ficaria para trás.
    """
    while True:
        if not _trava("pg_try_advisory_lock"):
            return
        try:
            time.sleep(espera)
            espera = 0
            while desatualizados():
                _refazer()
        finally:
            _trava("pg_advisory_unlock")
        if not desatualizados():
            return


def pedir():
    """Depois que a transação terminar, inicia a geração se algum PDF está velho."""
    # Uma vez por bloco da transação: o que o bloco desfaz leva o pedido junto.
    conexao = transaction.get_connection()
    bloco = set(conexao.savepoint_ids)
    if any(i[0] == bloco and i[1] is _pedir_agora for i in conexao.run_on_commit):
        return
    transaction.on_commit(_pedir_agora, robust=True)


def _pedir_agora():
    if desatualizados():
        iniciar_processo()


def iniciar_processo():
    """Roda `gerar_catalogos` em outro processo, sem segurar o pedido."""
    global _ultimo
    agora = time.monotonic()
    # O que começou há pouco ainda está na espera: vai ler também esta mudança.
    if _ultimo is not None and agora - _ultimo < ESPERA / 2:
        return
    _ultimo = agora
    comando = [sys.executable, str(settings.BASE_DIR / "manage.py")]
    try:
        processo = subprocess.Popen(
            [*comando, "gerar_catalogos", "--espera", str(ESPERA)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            # A saída de erro é a do portal, que vai para o log do contêiner.
            start_new_session=True,
        )
    except OSError:
        log.exception("Não deu para iniciar a geração dos PDFs.")
        return
    try:
        os.setpriority(os.PRIO_PROCESS, processo.pid, PRIORIDADE)
    except (AttributeError, OSError):  # Windows, ou o processo já terminou.
        pass
    # Recolhe o processo quando ele terminar.
    threading.Thread(target=processo.wait, daemon=True).start()
