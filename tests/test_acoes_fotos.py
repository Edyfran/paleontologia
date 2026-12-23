"""Mudança add-acoes, issue #8: envio de fotos, detecção, borrão e confirmação.

Requisitos "Detecção de rostos", "Confirmação em cada foto", "Pincel para borrar
à mão" e "Original apagada".
"""

import io
import json
import os
import re
import subprocess
import sys
import time
import uuid

import pytest
from conftest import (
    LONGE,
    MIOLO_A,
    MIOLO_B,
    MIOLO_C,
    MIOLO_D,
    PAINEL_ACOES,
    RAIZ,
    ROSTO_A,
    ROSTO_B,
    TRACO_C,
    TRACO_D,
    VARIAS_CONEXOES,
    arquivos_no_disco,
    borrada,
    bytes_de_imagem,
    caminho_do_redirecionamento,
    confirmar,
    consertar_o_log,
    criar_acao,
    efetivando,
    em_paralelo,
    enviar_fotos,
    formulario_com,
    foto_no_banco,
    foto_publica,
    fotos_de,
    intacta,
    itens_do_log,
    personagem,
    quebrar_o_log,
    retrato_das_acoes,
    rosto_desenhado,
    tela_de_borrar,
    tem_erro,
    tons_de,
    xadrez,
)
from django.core.management import call_command
from django.db import OperationalError
from django.test import Client
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]


@pytest.fixture
def quem():
    return personagem("adm_educacao")


@pytest.fixture
def adm(client, quem):
    client.force_login(quem)
    return client


@pytest.fixture
def acao():
    return criar_acao("educacao", "Oficina")


def publicada_no_disco(foto):
    """Bytes da foto pronta, conferindo que é JPEG de `media/acoes/`."""
    foto.refresh_from_db()
    assert foto.pronta
    assert foto.arquivo.name.startswith("acoes/")
    with open(foto.arquivo.path, "rb") as arquivo:
        dados = arquivo.read()
    assert Image.open(io.BytesIO(dados)).format == "JPEG"
    return dados


def caminhos(midia, *fotos):
    for foto in fotos:
        foto.refresh_from_db()
    return {midia / foto.arquivo.name for foto in fotos}


# Borrão (`acoes.borrao.aplicar`).


def aplicar(jpeg, rostos=(), tracos=()):
    from acoes import borrao

    return borrao.aplicar(jpeg, [list(r) for r in rostos], list(tracos))


def test_rosto_vira_elipse_que_cobre_o_retangulo():
    """Original apagada (design: elipse com 1,5 vez a largura e a altura)."""
    antes = xadrez()
    # O retângulo vai de (150, 150) a (300, 360).
    depois = aplicar(antes, rostos=[[0.25, 0.25, 0.25, 0.35]])

    cantos = [(150, 150), (276, 150), (150, 336), (276, 336)]
    for x, y in cantos:
        assert borrada(depois, (x, y, x + 24, y + 24)), (x, y)
    assert borrada(depois, (165, 180, 285, 330))
    # Passa do retângulo para o lado.
    assert borrada(depois, (304, 240, 320, 270))
    for longe in ((450, 450, 580, 580), (450, 30, 580, 160), (0, 500, 100, 600)):
        assert intacta(depois, antes, longe), longe


def test_traco_de_um_ponto_e_um_circulo_pelo_lado_maior():
    """Pincel (design: `raio` é fração do lado maior)."""
    antes = xadrez(800, 400)

    depois = aplicar(antes, tracos=[{"pontos": [[0.5, 0.5]], "raio": 0.1}])

    # Raio de 80 px: pelo lado menor seriam 40 e sobraria xadrez.
    assert borrada(depois, (370, 140, 430, 260))
    for longe in ((520, 0, 640, 80), (150, 140, 270, 260)):
        assert intacta(depois, antes, longe), longe


def test_traco_cobre_o_caminho_entre_os_pontos():
    """Pincel para borrar à mão: o traço é contínuo."""
    antes = xadrez()

    depois = aplicar(antes, tracos=[{"pontos": [[0.1, 0.5], [0.9, 0.5]], "raio": 0.05}])

    assert borrada(depois, (285, 285, 315, 315))
    assert intacta(depois, antes, (270, 100, 330, 160))


def rosto_grande():
    """O rosto desenhado em primeiro plano, numa foto de 2000 x 2000."""
    foto = Image.new("RGB", (2000, 2000), (150, 170, 190))
    rosto = Image.open(io.BytesIO(rosto_desenhado())).resize((1200, 1200))
    foto.paste(rosto, (400, 400))
    return bytes_de_imagem(imagem=foto, quality=95)


# O rosto em `rosto_grande`, do cabelo ao queixo.
ROSTO_GRANDE = (720, 560, 1280, 1300)


def toques(raio, passo=1.3):
    """Toques soltos do pincel que cobrem `ROSTO_GRANDE` inteiro."""
    x0, y0, x1, y1 = (v / 2000 for v in ROSTO_GRANDE)
    colunas = int((x1 - x0) / (raio * passo)) + 2
    linhas = int((y1 - y0) / (raio * passo)) + 2
    return [
        {"pontos": [[x0 + c * raio * passo, y0 + n * raio * passo]], "raio": raio}
        for n in range(linhas)
        for c in range(colunas)
    ]


def assert_irreconhecivel(depois, antes):
    import numpy as np

    from acoes import rostos

    assert rostos.procurar(depois) == []
    a, b = (tons_de(d, ROSTO_GRANDE).ravel() for d in (antes, depois))
    assert np.corrcoef(a, b)[0, 1] < 0.75


@pytest.mark.parametrize("raio", [0.04, 0.06])
def test_muitos_toques_pequenos_borram_o_rosto_inteiro(raio):
    """Pincel (design: traços que se tocam são uma região só)."""
    antes = rosto_grande()

    depois = aplicar(antes, tracos=toques(raio))

    assert_irreconhecivel(depois, antes)
    assert intacta(depois, antes, (0, 0, 300, 2000))


def test_toques_em_varias_confirmacoes_tambem_borram():
    """Pincel (design: tamanho mínimo do bloco nos traços)."""
    antes = depois = rosto_grande()

    for toque in toques(0.04):
        depois = aplicar(depois, tracos=[toque])

    assert_irreconhecivel(depois, antes)


def test_tracos_distantes_sao_regioes_separadas():
    """Pincel: o que está entre dois traços distantes não muda."""
    antes = xadrez()
    tracos = [{"pontos": [[x, 0.5]], "raio": 0.05} for x in (0.1, 0.9)]

    depois = aplicar(antes, tracos=tracos)

    assert borrada(depois, (45, 285, 75, 315))
    assert borrada(depois, (525, 285, 555, 315))
    assert intacta(depois, antes, (120, 100, 480, 500))


def test_borrao_sai_sem_metadados():
    """Original apagada (design: JPEG sem metadados)."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    original = bytes_de_imagem(
        tamanho=(100, 100), exif=exif, comment=b"comentario-secreto"
    )

    depois = aplicar(original, rostos=[ROSTO_A])

    assert Image.open(io.BytesIO(depois)).format == "JPEG"
    assert dict(Image.open(io.BytesIO(depois)).getexif()) == {}
    assert b"Exif" not in depois and b"secret" not in depois


# Detecção.


def test_procurar_acha_o_rosto_desenhado_e_nada_no_fundo():
    """Detecção de rostos (design: frações da imagem, de 0 a 1)."""
    from acoes import rostos

    (achado,) = rostos.procurar(rosto_desenhado())
    x, y, largura, altura = achado
    assert all(0 <= v <= 1 for v in achado)
    assert abs(x + largura / 2 - 0.5) < 0.1 and abs(y + altura / 2 - 0.48) < 0.12
    assert 0.25 < largura < 0.65 and 0.35 < altura < 0.75
    assert rostos.procurar(bytes_de_imagem(tamanho=(600, 600))) == []


def test_rosto_encontrado(adm, acao, midia):
    """Detecção de rostos, "Rosto encontrado": a tela abre com o rosto marcado."""
    resposta = enviar_fotos(adm, acao, rosto_desenhado())

    (foto,) = fotos_de(acao)
    assert caminho_do_redirecionamento(resposta) == tela_de_borrar(foto)
    assert len(foto.rostos) == 1 and not foto.pronta
    tela = adm.get(tela_de_borrar(foto))
    assert "rosto-1" in formulario_com(tela, "rosto-1")["campos"]
    pagina = tela.content.decode()
    assert f"{tela_de_borrar(foto)}imagem.jpg" in pagina
    assert "js/borrao.js" in pagina
    assert "js/borrao.js" not in adm.get(f"{PAINEL_ACOES}{acao.pk}/").content.decode()


class Processos:
    """Observa os processos abertos. `troca` substitui o que não regrava a imagem."""

    def __init__(self, monkeypatch):
        self.abertos, self.tempos = [], []
        self.troca, self.estoura = None, False
        self._trocados = set()
        iniciar, esperar = subprocess.Popen.__init__, subprocess.Popen.communicate
        eu = self

        def abrir(processo, args, *resto, **opcoes):
            eu.abertos.append(opcoes.get("env"))
            if eu.troca and "regravar" not in str(args):
                eu._trocados.add(processo)
                args = [sys.executable, "-c", eu.troca]
            iniciar(processo, args, *resto, **opcoes)

        def comunicar(processo, input=None, timeout=None):
            eu.tempos.append(timeout)
            if eu.estoura and processo in eu._trocados:
                eu._trocados.discard(processo)
                raise subprocess.TimeoutExpired(processo.args, timeout or 0)
            return esperar(processo, input, timeout)

        monkeypatch.setattr(subprocess.Popen, "__init__", abrir)
        monkeypatch.setattr(subprocess.Popen, "communicate", comunicar)


def test_deteccao_em_processo_separado(adm, acao, monkeypatch):
    """Detecção de rostos (design: sem as variáveis do portal e com limite)."""
    processos = Processos(monkeypatch)

    enviar_fotos(adm, acao, xadrez())

    assert len(fotos_de(acao)) == 1
    # Um para regravar a imagem e outro para procurar os rostos.
    assert len(processos.abertos) >= 2
    for ambiente in processos.abertos:
        assert ambiente is not None, "o processo herdou o ambiente do portal"
        assert not [c for c in ambiente if c.startswith(("DJANGO_", "POSTGRES_"))]
    assert all(tempo is not None for tempo in processos.tempos)


@pytest.mark.parametrize(
    "troca, estoura",
    [
        ("raise SystemExit(1)", False),
        ("import os, signal; os.kill(os.getpid(), signal.SIGKILL)", False),
        ("import time; time.sleep(30)", True),
    ],
    ids=["erro", "morto", "tempo esgotado"],
)
def test_falha_da_deteccao_recusa_a_foto(
    acao, midia, quem, monkeypatch, troca, estoura
):
    """Detecção de rostos (design: nunca segue como se não houvesse rosto)."""
    client = Client(raise_request_exception=False)
    client.force_login(quem)
    processos = Processos(monkeypatch)
    processos.troca, processos.estoura = troca, estoura

    resposta = enviar_fotos(client, acao, rosto_desenhado(), follow=True)

    assert resposta.status_code == 200
    assert "alert-" in resposta.content.decode() or tem_erro(resposta)
    assert fotos_de(acao) == []
    assert arquivos_no_disco(midia) == set()


# Envio.


def test_envio_guarda_so_o_rascunho_sem_metadados(adm, acao, midia, achados):
    """Original apagada (design: passa por `processar` e espera em rascunho)."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    original = bytes_de_imagem(tamanho=(3000, 1500), exif=exif)

    enviar_fotos(adm, acao, original)

    (foto,) = fotos_de(acao)
    assert foto.arquivo.name.startswith("acoes-rascunho/")
    assert not foto.pronta and not foto.rostos
    assert arquivos_no_disco(midia) == caminhos(midia, foto)
    with open(foto.arquivo.path, "rb") as arquivo:
        gravado = arquivo.read()
    assert b"secret" not in gravado
    assert Image.open(io.BytesIO(gravado)).size == (2000, 1000)


def test_tres_fotos_e_a_tela_da_primeira_por_conferir(adm, acao, midia, achados):
    """Detecção de rostos (design: a tela abre sempre, também sem rosto achado)."""
    antiga = foto_no_banco(midia, acao, horas=1)

    resposta = enviar_fotos(adm, acao, xadrez(), xadrez(), xadrez())

    assert caminho_do_redirecionamento(resposta) == tela_de_borrar(antiga)
    assert len(fotos_de(acao)) == 4
    # Log do envio, uma linha só.
    assert itens_do_log() == [
        ("alterou", "Ação Oficina", "fotos enviadas: 3", "educacao")
    ]
    tela = adm.get(tela_de_borrar(fotos_de(acao)[1]))
    campos = formulario_com(tela, "descricao")["campos"]
    assert "sem_crianca" not in campos, "a confirmação começa desmarcada"
    assert 'name="sem_crianca"' in tela.content.decode()


def test_quatro_fotos_de_uma_vez(adm, acao, midia, achados):
    """Detecção de rostos (design: até 3 fotos por envio)."""
    resposta = enviar_fotos(adm, acao, *[xadrez()] * 4)

    assert resposta.status_code in (200, 302)
    assert fotos_de(acao) == []
    assert arquivos_no_disco(midia) == set()
    assert itens_do_log() == []


def test_no_maximo_vinte_por_acao(adm, acao, midia, achados):
    """Conteúdo da ação (design: até 20 fotos por ação)."""
    for _ in range(19):
        foto_no_banco(midia, acao, pronta=True, conteudo=bytes_de_imagem())

    enviar_fotos(adm, acao, xadrez())
    assert len(fotos_de(acao)) == 20
    enviar_fotos(adm, acao, xadrez())

    assert len(fotos_de(acao)) == 20
    assert len(arquivos_no_disco(midia)) == 20


@pytest.mark.parametrize(
    "conteudo", [b"<svg/>", bytes_de_imagem("GIF")], ids=["svg", "gif"]
)
def test_arquivo_que_nao_e_foto(adm, acao, midia, achados, conteudo):
    """Detecção de rostos (design: a imagem é conferida antes)."""
    resposta = enviar_fotos(adm, acao, conteudo, follow=True)

    assert resposta.status_code == 200
    assert "alert-" in resposta.content.decode() or tem_erro(resposta)
    assert fotos_de(acao) == []
    assert arquivos_no_disco(midia) == set()


# Tela de borrar e confirmação.


@pytest.fixture
def pendente(acao, midia):
    """Foto em xadrez, com dois rostos achados, na ação já publicada."""
    type(acao).objects.filter(pk=acao.pk).update(publicada=True)
    return foto_no_banco(midia, acao, rostos=[ROSTO_A, ROSTO_B])


def test_todos_os_rostos_comecam_marcados(adm, pendente):
    """Detecção de rostos, "Rosto encontrado" (design: `rosto-<n>` marcados)."""
    campos = formulario_com(adm.get(tela_de_borrar(pendente)), "rosto-1")["campos"]

    assert {"rosto-1", "rosto-2"} <= set(campos)
    assert "rosto-3" not in campos


def test_a_foto_sem_borrao_so_sai_pelo_painel_sem_cache(adm, pendente, midia):
    """Original apagada (design: `imagem.jpg` com `no-store`)."""
    resposta = adm.get(tela_de_borrar(pendente) + "imagem.jpg")

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "image/jpeg"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    assert "no-store" in resposta["Cache-Control"]
    assert (
        b"".join(resposta.streaming_content)
        == (midia / pendente.arquivo.name).read_bytes()
    )


@pytest.mark.parametrize("com_rosto", [True, False], ids=["com rosto", "sem rosto"])
def test_sem_confirmacao(adm, acao, midia, com_rosto):
    """Confirmação em cada foto, "Sem confirmação": a foto continua fora do site."""
    type(acao).objects.filter(pk=acao.pk).update(publicada=True)
    foto = foto_no_banco(midia, acao, rostos=[ROSTO_A] if com_rosto else [])
    antes = retrato_das_acoes(midia)

    resposta = confirmar(adm, foto, tracos=[TRACO_C], sem_crianca=False)

    assert resposta.status_code == 200 and tem_erro(resposta)
    assert retrato_das_acoes(midia) == antes
    assert Client().get(foto_publica(foto)).status_code == 404


def test_formulario_com_erro_nao_perde_as_escolhas(adm, pendente):
    """Confirmação em cada foto (design: se voltar com erro, nada se perde)."""
    resposta = confirmar(
        adm, pendente, marcados=[2], tracos=[TRACO_C], sem_crianca=False
    )

    campos = formulario_com(resposta, "descricao")["campos"]
    assert campos["descricao"].strip() == "Mudas na margem"
    assert "rosto-1" not in campos and "rosto-2" in campos
    assert json.loads(campos["tracos"]) == [TRACO_C]


@pytest.mark.parametrize("descricao", ["", "   ", "d" * 301])
def test_descricao_obrigatoria_ate_300(adm, pendente, midia, descricao):
    """Confirmação em cada foto (design: `descricao`, texto alternativo)."""
    antes = retrato_das_acoes(midia)

    resposta = confirmar(adm, pendente, descricao=descricao)

    assert resposta.status_code == 200 and tem_erro(resposta)
    assert retrato_das_acoes(midia) == antes


def test_rosto_de_adulto_sem_borrao(adm, quem, pendente, midia):
    """Confirmação em cada foto, "Rosto de adulto sem borrão"."""
    antes = (midia / pendente.arquivo.name).read_bytes()

    resposta = confirmar(adm, pendente, marcados=[2])

    assert resposta.status_code == 302
    depois = publicada_no_disco(pendente)
    assert intacta(depois, antes, MIOLO_A), "o rosto desmarcado foi borrado"
    assert borrada(depois, MIOLO_B)
    assert intacta(depois, antes, LONGE)
    assert pendente.confirmada_por == quem and pendente.confirmada_em
    assert not pendente.rostos
    assert pendente.descricao == "Mudas na margem"
    assert itens_do_log() == [
        (
            "alterou",
            "Ação Oficina",
            "foto confirmada sem rosto de criança; rostos achados: 2, "
            "borrados: 1, traços: 0",
            "educacao",
        )
    ]
    assert Client().get(foto_publica(pendente)).status_code == 200


def test_depois_de_borrar(adm, pendente, midia):
    """Original apagada, "Depois de borrar": só o arquivo borrado fica."""
    rascunho = midia / pendente.arquivo.name

    assert confirmar(adm, pendente, marcados=[1, 2]).status_code == 302

    depois = publicada_no_disco(pendente)
    assert borrada(depois, MIOLO_A) and borrada(depois, MIOLO_B)
    assert not rascunho.exists()
    assert pendente.arquivo.name != f"acoes/{rascunho.name}", "o nome é novo"
    assert arquivos_no_disco(midia) == caminhos(midia, pendente)


def test_formulario_como_veio_sem_javascript(adm, pendente):
    """Confirmação em cada foto (design: funciona sem JavaScript)."""
    tela = adm.get(tela_de_borrar(pendente))
    campos = formulario_com(tela, "descricao")["campos"]
    # Caixa sem `value` vai como "on", como no navegador.
    campos = {
        nome: valor or "on" for nome, valor in campos.items() if valor or "-" in nome
    }
    campos |= {"descricao": "Plantio", "sem_crianca": "on"}

    with efetivando():
        resposta = adm.post(tela_de_borrar(pendente), campos)

    assert resposta.status_code == 302
    depois = publicada_no_disco(pendente)
    assert borrada(depois, MIOLO_A) and borrada(depois, MIOLO_B)


def test_rosto_de_perfil(adm, acao, midia, achados):
    """Pincel para borrar à mão, "Rosto de perfil": a região sai borrada."""
    original = xadrez()
    enviar_fotos(adm, acao, original)
    (foto,) = fotos_de(acao)
    type(acao).objects.filter(pk=acao.pk).update(publicada=True)

    assert confirmar(adm, foto, tracos=[TRACO_C]).status_code == 302

    publica = b"".join(Client().get(foto_publica(foto)).streaming_content)
    assert borrada(publica, MIOLO_C)
    assert intacta(publica, original, MIOLO_D)
    assert itens_do_log()[-1][2].endswith("rostos achados: 0, borrados: 0, traços: 1")


def test_borrao_somado_e_nunca_desfeito(adm, pendente, midia):
    """Original apagada: o borrão faz parte do arquivo e não pode ser removido."""
    confirmar(adm, pendente, marcados=[1], tracos=[TRACO_C])
    publicada_no_disco(pendente)
    primeiro = midia / pendente.arquivo.name
    assert "rosto-1" not in adm.get(tela_de_borrar(pendente)).content.decode()

    # Sem rosto marcado nem traço, o que estava borrado continua.
    assert confirmar(adm, pendente, descricao="Nova").status_code == 302
    assert confirmar(adm, pendente, tracos=[TRACO_D]).status_code == 302

    depois = publicada_no_disco(pendente)
    for miolo in (MIOLO_A, MIOLO_C, MIOLO_D):
        assert borrada(depois, miolo), miolo
    assert not primeiro.exists()
    assert arquivos_no_disco(midia) == caminhos(midia, pendente)


def test_foto_pronta_pede_nova_confirmacao(adm, acao, midia):
    """Confirmação em cada foto (design: mudar foto pronta confirma de novo)."""
    foto = foto_no_banco(midia, acao, pronta=True)
    antes = retrato_das_acoes(midia)

    resposta = confirmar(
        adm, foto, tracos=[TRACO_C], descricao="Outra", sem_crianca=False
    )

    assert resposta.status_code == 200 and tem_erro(resposta)
    assert retrato_das_acoes(midia) == antes


def traco(pontos=((0.5, 0.5),), raio=0.1):
    return {"pontos": [list(p) for p in pontos], "raio": raio}


MALFORMADOS = {
    "json cortado": "[{",
    "aninhado demais": "[" * 100_000,
    "não é lista": json.dumps(traco()),
    "item não é objeto": "[1]",
    "sem pontos": '[{"raio": 0.1}]',
    "sem raio": '[{"pontos": [[0.5, 0.5]]}]',
    "ponto com um número": json.dumps([traco([(0.5,)])]),
    "ponto com três": json.dumps([traco([(0.5, 0.5, 0.5)])]),
    "texto no ponto": json.dumps([traco([("0.5", 0.5)])]),
    "texto no raio": json.dumps([traco(raio="0.1")]),
    "nan": '[{"pontos": [[NaN, 0.5]], "raio": 0.1}]',
    "infinito no raio": '[{"pontos": [[0.5, 0.5]], "raio": Infinity}]',
    "número enorme": '[{"pontos": [[1e999, 0.5]], "raio": 0.1}]',
    "x acima de 1": json.dumps([traco([(1.01, 0.5)])]),
    "y negativo": json.dumps([traco([(0.5, -0.01)])]),
    "raio pequeno": json.dumps([traco(raio=0.004)]),
    "raio grande": json.dumps([traco(raio=0.26)]),
    "101 traços": json.dumps([traco()] * 101),
    "501 pontos": json.dumps([traco([(0.5, 0.5)] * 501)]),
    "5001 pontos": json.dumps([traco([(0.5, 0.5)] * 500)] * 10 + [traco([(0.5, 0.5)])]),
}


@pytest.mark.parametrize("caso", MALFORMADOS)
def test_tracos_malformados(pendente, midia, quem, caso):
    """Pincel para borrar à mão (design: formato e limites dos traços)."""
    client = Client(raise_request_exception=False)
    client.force_login(quem)
    antes = retrato_das_acoes(midia)

    resposta = confirmar(client, pendente, tracos=MALFORMADOS[caso])

    assert resposta.status_code == 200 and tem_erro(resposta)
    assert retrato_das_acoes(midia) == antes


@pytest.mark.parametrize(
    "tracos",
    [
        [traco([(0, 0), (1, 1)], 0.005), traco([(0, 1)], 0.25)],
        [traco([(0.5, 0.5)] * 50)] * 100,
        [traco([(0.5, 0.5)] * 500)] * 10,
    ],
    ids=["bordas", "100 traços", "500 por traço"],
)
def test_tracos_no_limite(adm, pendente, tracos):
    """Pincel para borrar à mão (design: os limites valem)."""
    assert confirmar(adm, pendente, tracos=tracos).status_code == 302


@VARIAS_CONEXOES
@pytest.mark.parametrize("no_commit", [False, True], ids=["gravacao", "commit"])
def test_falha_na_gravacao_apaga_o_arquivo_novo(midia, pendente, quem, no_commit):
    """Original apagada (design: se a gravação falhar, o arquivo novo é apagado)."""
    client = Client(raise_request_exception=False)
    client.force_login(quem)
    antes = retrato_das_acoes(midia)
    quebrar_o_log(no_commit)
    try:
        resposta = confirmar(client, pendente, marcados=[1])
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert retrato_das_acoes(midia) == antes


@VARIAS_CONEXOES
def test_duas_confirmacoes_da_mesma_foto(midia, pendente, quem):
    """Original apagada: uma confirmação não desfaz o borrão da outra."""
    clientes = []
    for tracos in (TRACO_C, TRACO_D):
        client = Client(raise_request_exception=False)
        client.force_login(quem)
        clientes.append((client, tracos))

    codigos = em_paralelo(
        lambda par: confirmar(par[0], pendente, tracos=[par[1]]).status_code,
        clientes,
        2,
    )

    assert 302 in codigos and 500 not in codigos, codigos
    depois = publicada_no_disco(pendente)
    for codigo, miolo in zip(codigos, (MIOLO_C, MIOLO_D), strict=True):
        if codigo == 302:
            assert borrada(depois, miolo), codigos
    assert arquivos_no_disco(midia) == caminhos(midia, pendente)


# Expiração e limpeza.


def listar(client, midia):
    with efetivando():
        assert client.get(PAINEL_ACOES).status_code == 200


def enviar_outra(client, midia):
    enviar_fotos(client, criar_acao("educacao", "Outra"), xadrez())


def limpar(client, midia):
    with efetivando():
        call_command("apagar_arquivos_sobrando")


@pytest.mark.parametrize("momento", [listar, enviar_outra, limpar])
def test_foto_nao_confirmada_dura_24_horas(adm, acao, midia, achados, momento):
    """Original apagada (design: depois de 24 horas, linha e arquivo)."""
    velha = foto_no_banco(midia, acao, horas=25)
    recente = foto_no_banco(midia, acao, horas=23)
    pronta = foto_no_banco(midia, acao, pronta=True, horas=25)
    ontem = time.time() - 25 * 3600
    for foto in (velha, pronta):
        os.utime(midia / foto.arquivo.name, (ontem, ontem))

    momento(adm, midia)

    assert {f.pk for f in fotos_de(acao)} == {recente.pk, pronta.pk}
    assert not (midia / velha.arquivo.name).exists()
    assert (midia / recente.arquivo.name).exists()
    assert (midia / pronta.arquivo.name).exists()


@pytest.mark.parametrize("momento", [listar, enviar_outra, limpar])
def test_rascunho_sem_linha_dura_uma_hora(adm, acao, midia, achados, momento):
    """Original apagada (design: sobra de uma falha, nos três momentos)."""
    em_uso = foto_no_banco(midia, acao, horas=2)
    pasta = midia / "acoes-rascunho"
    velho, novo = (pasta / f"{uuid.uuid4().hex}.jpg" for _ in range(2))
    for caminho in (velho, novo):
        caminho.write_bytes(b"x")
    antes = time.time() - 2 * 3600
    for caminho in (velho, midia / em_uso.arquivo.name):
        os.utime(caminho, (antes, antes))

    momento(adm, midia)

    assert not velho.exists()
    assert novo.exists()
    assert (midia / em_uso.arquivo.name).exists()


def test_envio_que_falha_sem_resposta_do_banco(acao, midia, achados, monkeypatch):
    """Original apagada (design: o arquivo sai mesmo sem resposta do banco)."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from acoes import servicos
    from acoes.models import Foto

    def cair(*args, **kwargs):
        monkeypatch.setattr(Foto.objects, "filter", cair)
        raise OperationalError("conexão perdida")

    monkeypatch.setattr(Foto, "save", cair)
    arquivo = SimpleUploadedFile("a.jpg", xadrez(), "image/jpeg")

    with pytest.raises(OperationalError):
        servicos.enviar_fotos(acao.pk, personagem("adm_educacao"), [arquivo])

    assert arquivos_no_disco(midia) == set()


def test_comando_apaga_arquivos_sem_linha_nas_duas_pastas(acao, midia):
    """Original apagada (design: `apagar_arquivos_sobrando`)."""
    em_uso = [
        foto_no_banco(midia, acao, horas=1),
        foto_no_banco(midia, acao, pronta=True, horas=48),
    ]
    velhas, novas = [], []
    for pasta in ("acoes", "acoes-rascunho"):
        (midia / pasta).mkdir(parents=True, exist_ok=True)
        velhas.append(midia / pasta / f"{uuid.uuid4().hex}.jpg")
        novas.append(midia / pasta / f"{uuid.uuid4().hex}.jpg")
    for caminho in velhas + novas:
        caminho.write_bytes(b"x")
    ontem = time.time() - 25 * 3600
    for caminho in velhas + [midia / f.arquivo.name for f in em_uso]:
        os.utime(caminho, (ontem, ontem))

    call_command("apagar_arquivos_sobrando")

    assert arquivos_no_disco(midia) == {*novas, *caminhos(midia, *em_uso)}


# Dependência e modelo.


def test_opencv_com_versao_fixa_e_modelo_com_licenca():
    """Detecção de rostos (design: YuNet pelo OpenCV, modelo no repositório)."""
    requisitos = (RAIZ / "requirements.txt").read_text()
    assert re.search(
        r"^opencv-python-headless==5\.1\.0\.95\s*$", requisitos, re.MULTILINE
    )
    pasta = RAIZ / "acoes" / "modelo"
    modelo = pasta / "face_detection_yunet_2023mar.onnx"
    assert modelo.stat().st_size > 200_000
    outros = [c for c in pasta.iterdir() if c.is_file() and c != modelo]
    assert any("MIT" in c.read_text(errors="ignore") for c in outros), "falta a licença"
