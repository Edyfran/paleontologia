"""Ações das áreas, as fotos delas e os números do infográfico."""

from datetime import date

from django.core.files.base import ContentFile

from acoes.areas import AREAS, secoes
from acoes.models import PRONTAS, Acao, Foto, Numero, nome_no_disco
from catalogo import imagens

from . import desenhos

# Área -> (o que aparece nas fotos, os três títulos).
TEXTOS = {
    "reflorestamento": (
        "mudas",
        (
            "Exemplo: mutirão de mudas no Vale do Calango",
            "Exemplo: viveiro da Escola Faveleira",
            "Exemplo: plantio planejado na Serra Inventada",
        ),
    ),
    "educacao": (
        "livros",
        (
            "Exemplo: oficina de réplicas de fósseis",
            "Exemplo: roda de leitura sobre dinossauros",
            "Exemplo: visita planejada ao museu inventado",
        ),
    ),
}
# Vale para uma área nova, sem textos próprios.
GENERICO = ("pedras", tuple(f"Exemplo: atividade {n}" for n in (1, 2, 3)))
DATAS = (date(2026, 3, 14), date(2026, 5, 9), date(2026, 8, 22))
NUMEROS = (
    ("1200", "mudas plantadas (exemplo)"),
    ("35", "mutirões (exemplo)"),
    ("8", "escolas participantes (exemplo)"),
    ("4", "hectares cuidados (exemplo)"),
)


def _slug(area, numero):
    return f"exemplo--acao-{area}-{numero:02}"


def _criar_fotos(acao, elemento, semente, arquivos):
    """Sem detecção de rostos: os desenhos não têm nenhum."""
    for n in range(2):
        jpeg = imagens.processar(desenhos.paisagem(semente + n, elemento))
        nome = arquivos.gravar(
            Foto._meta.get_field("arquivo"),
            nome_no_disco(PRONTAS),
            ContentFile(jpeg),
        )
        Foto.objects.create(
            acao=acao,
            arquivo=nome,
            descricao=f"Desenho de exemplo {n + 1}",
            pronta=True,
        )


def carregar(arquivos):
    criadas = 0
    for ordem, secao in enumerate(secoes()):
        elemento, titulos = TEXTOS.get(secao.slug, GENERICO)
        for numero, (titulo, data) in enumerate(zip(titulos, DATAS, strict=True), 1):
            slug = _slug(secao.slug, numero)
            if Acao.objects.filter(slug=slug).exists():
                continue
            # A terceira é o rascunho.
            publicada = numero < 3
            acao = Acao.objects.create(
                secao=secao,
                titulo=titulo,
                slug=slug,
                relato="Relato inventado para testar o portal. Nada disto aconteceu.",
                local="Lugar de exemplo (inventado)",
                data=data,
                publicada=publicada,
            )
            if publicada:
                semente = 20 + ordem * 4 + (numero - 1) * 2
                _criar_fotos(acao, elemento, semente, arquivos)
            criadas += 1
    return criadas


def carregar_numeros():
    """Só em um infográfico vazio, para não misturar com números de verdade."""
    if Numero.objects.exists():
        return 0
    for ordem, (valor, rotulo) in enumerate(NUMEROS, 1):
        Numero.objects.create(valor=valor, rotulo=rotulo, ordem=ordem)
    return len(NUMEROS)


def apagar():
    """Devolve (ações, números) apagados."""
    slugs = [_slug(area, n) for area in AREAS for n in (1, 2, 3)]
    acoes = list(Acao.objects.select_for_update().filter(slug__in=slugs).order_by("pk"))
    for acao in acoes:
        # Os arquivos das fotos saem pelos sinais, depois do commit.
        acao.delete()
    rotulos = [rotulo for _, rotulo in NUMEROS]
    numeros, _ = Numero.objects.filter(rotulo__in=rotulos).delete()
    return len(acoes), numeros
