"""Guias, locais e roteiros inventados, e o roteiro que espera aprovação."""

from decimal import Decimal

from django.db.models import Q

from aprovacao.models import Envio
from catalogo import imagens
from contas.models import Perfil, Secao, Vinculo
from contas.permissoes import SECAO_TURISMO
from contas.servicos import gravar_foto
from dinotour import coordenadas
from dinotour.models import Sitio
from turismo.models import GuiaDoRoteiro, Local, Roteiro

from . import desenhos, dinotour
from .comum import conta_de_exemplo, contato, e_de_exemplo

GUIAS = ["exemplo-guia-01", "exemplo-guia-02"]
NOMES_DOS_GUIAS = ("Lia Exemplo Faveleira", "Raul Exemplo Marmeleiro")
CORES = ("verde", "azul")

PONTO, RESTAURANTE, SITIO = Local.Tipo.PONTO, Local.Tipo.RESTAURANTE, Local.Tipo.SITIO
# (nome, tipo, latitude, longitude). O quinto aponta para o sítio com foto 360.
LOCAIS = (
    ("Mirante Exemplo do Sol Poente", PONTO, "-6.720000", "-38.140000"),
    ("Praça Exemplo das Três Pedras", PONTO, "-6.740000", "-38.200000"),
    ("Restaurante Exemplo Panela de Barro", RESTAURANTE, "-6.760000", "-38.220000"),
    ("Lanchonete Exemplo do Umbu", RESTAURANTE, "-6.780000", "-38.260000"),
    ("Sítio Exemplo Lajedo do Calango", SITIO, "-6.710000", "-38.120000"),
    ("Sítio Exemplo Baixio do Mocó", SITIO, "-6.790000", "-38.360000"),
)
SLUGS_DOS_LOCAIS = [f"exemplo--local-{n:02}" for n in range(1, len(LOCAIS) + 1)]
LOCAL_LIGADO = SLUGS_DOS_LOCAIS[4]

# (nome, números dos locais; o primeiro guia da lista é quem criou)
ROTEIROS = (
    ("Roteiro Exemplo das Pegadas", (1, 5, 3), (0, 1)),
    ("Roteiro Exemplo do Sertão Inventado", (2, 6, 4, 1), (1,)),
)
SLUGS_DOS_ROTEIROS = [f"exemplo--roteiro-{n:02}" for n in range(1, len(ROTEIROS) + 1)]
ROTEIRO_PENDENTE = "exemplo--roteiro-pendente"


def carregar_guias(arquivos, avisar):
    criados = 0
    for n, (usuario, nome) in enumerate(zip(GUIAS, NOMES_DOS_GUIAS, strict=True)):
        conta, preencher = conta_de_exemplo(usuario, avisar)
        if not preencher:
            continue
        vinculo = Vinculo.objects.create(
            usuario=conta,
            papel=Vinculo.Papel.GUIA,
            secao=Secao.objects.get(slug=SECAO_TURISMO),
        )
        perfil = Perfil.objects.create(
            vinculo=vinculo,
            nome_publico=nome,
            apresentacao="Guia inventado para testar o portal.",
            **contato(101 + n),
        )
        # O mesmo caminho das fotos enviadas.
        _, foto = imagens.processar(desenhos.avatar(CORES[n]), miniatura=True)
        perfil.foto = gravar_foto(perfil, foto, arquivos.gravar)
        perfil.save(update_fields=["foto"])
        criados += 1
    return criados


def carregar_locais():
    criados = 0
    sitio = Sitio.objects.filter(slug=dinotour.SLUGS[0]).first()
    for slug, (nome, tipo, latitude, longitude) in zip(
        SLUGS_DOS_LOCAIS, LOCAIS, strict=True
    ):
        if Local.objects.filter(slug=slug).exists():
            continue
        Local.objects.create(
            nome=nome,
            slug=slug,
            tipo=tipo,
            descricao="Local inventado para testar o portal. Não existe.",
            latitude=Decimal(latitude),
            longitude=Decimal(longitude),
            sitio=sitio if slug == LOCAL_LIGADO else None,
        )
        criados += 1
    return criados


def _pontos(numeros):
    """Os pontos, só com os locais de exemplo que existem."""
    por_slug = dict(Local.objects.values_list("slug", "pk"))
    pks = [por_slug.get(SLUGS_DOS_LOCAIS[n - 1]) for n in numeros]
    return [
        {
            "local": pk,
            "km": f"{ordem * 4}.5" if ordem else "0.0",
            "fazer": "Parada inventada: olhar a paisagem de exemplo.",
        }
        for ordem, pk in enumerate(pk for pk in pks if pk)
    ]


def _vinculo_de_guia(usuario):
    return Vinculo.objects.filter(
        usuario__username=usuario,
        papel=Vinculo.Papel.GUIA,
        secao__slug=SECAO_TURISMO,
    ).first()


def carregar_roteiros():
    criados = 0
    guias = [
        v if v and e_de_exemplo(v.usuario) else None
        for v in map(_vinculo_de_guia, GUIAS)
    ]
    for slug, (nome, locais, quem) in zip(SLUGS_DOS_ROTEIROS, ROTEIROS, strict=True):
        criador = guias[quem[0]]
        if criador is None or Roteiro.objects.filter(slug=slug).exists():
            continue
        roteiro = Roteiro.objects.create(
            criador=criador,
            slug=slug,
            nome=nome,
            descricao="Passeio inventado para testar o portal.",
            pontos=_pontos(locais),
        )
        for n in quem:
            if guias[n]:
                GuiaDoRoteiro.objects.create(roteiro=roteiro, vinculo=guias[n])
        criados += 1
    return criados


def enviar_roteiro_de_teste(conta):
    """O roteiro da conta `teste-guia`, esperando aprovação."""
    vinculo = _vinculo_de_guia(conta.username)
    pontos = _pontos((1, 2, 3))
    if (
        vinculo is None
        or len(pontos) < 2
        or vinculo.roteiros.exists()
        or Roteiro.objects.filter(slug=ROTEIRO_PENDENTE).exists()
    ):
        return
    roteiro = Roteiro.objects.create(criador=vinculo, slug=ROTEIRO_PENDENTE)
    GuiaDoRoteiro.objects.create(roteiro=roteiro, vinculo=vinculo)
    dados = {
        "nome": "Roteiro Exemplo Esperando Aprovação",
        "descricao": "Passeio inventado para testar a fila de aprovação.",
        "pontos": pontos,
    }
    Envio.objects.create(autor=conta, secao=vinculo.secao, alvo=roteiro, dados=dados)


def travar_roteiros(vinculos):
    """Os de exemplo e os criados por uma conta dos exemplos."""
    return list(
        Roteiro.objects.select_for_update()
        .filter(
            Q(slug__in=[*SLUGS_DOS_ROTEIROS, ROTEIRO_PENDENTE])
            | Q(criador_id__in=[v.pk for v in vinculos])
        )
        .order_by("pk")
    )


def _motivo_para_ficar(local):
    usa = [{"local": local.pk}]
    if Roteiro.objects.filter(pontos__contains=usa).exists():
        return "um roteiro publicado passa por ele"
    pendentes = Envio.pendentes.filter(
        tipo__app_label="turismo", tipo__model="roteiro", dados__pontos__contains=usa
    )
    if pendentes.exists():
        return "um roteiro esperando aprovação passa por ele"
    return ""


def apagar_locais(avisar):
    """Os que nenhum roteiro usa. Devolve quantos saíram e os sítios ocultos deles.

    A trava vem antes da consulta, como na exclusão pelo painel.
    """
    apagados, ocultos = 0, set()
    locais = Local.objects.select_for_update().filter(slug__in=SLUGS_DOS_LOCAIS)
    for local in locais.order_by("pk"):
        if motivo := _motivo_para_ficar(local):
            avisar(f"O local {local.nome} ficou: {motivo}.")
            continue
        if local.sitio_id and coordenadas.sitio_oculto(local.sitio_id):
            ocultos.add(local.sitio_id)
        local.delete()
        apagados += 1
    return apagados, ocultos


def manter_ocultos(sitios):
    """Se só um local apagado escondia o sítio, a opção passa para o sítio."""
    for sitio in Sitio.objects.select_for_update(no_key=True).filter(pk__in=sitios):
        if not coordenadas.sitio_oculto(sitio.pk):
            sitio.ocultar_coordenadas = True
            sitio.versao += 1
            sitio.save(update_fields=["ocultar_coordenadas", "versao"])
