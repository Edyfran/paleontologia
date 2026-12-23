"""Mudança add-modelos-3d, issue #9: arquivos STL, versão leve e implantação.

Requisitos "Versão leve automática", "Arquivo conferido" e "Quem cadastra"
(cenário "Exclusão"), e as regras do design sobre a conversão e o disco.
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid

import numpy as np
import pytest
from conftest import (
    NOVO_MODELO,
    RAIZ,
    VARIAS_CONEXOES,
    arquivos_do_modelo,
    arquivos_no_disco,
    cadastrar_modelo,
    cubo,
    dados_do_modelo,
    em_paralelo,
    enviar_modelo,
    excluir_modelo,
    itens_do_log,
    ler_stl,
    modelos,
    personagem,
    stl_binario,
    stl_texto,
    tem_erro,
    toro,
)
from django.core.management import call_command
from django.db import connection
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

SEGREDO = b"segredo-no-cabecalho"


@pytest.fixture
def cadastro(client):
    client.force_login(personagem("com_modelos_3d"))
    return client


def recusado(resposta, midia):
    assert resposta.status_code == 200, resposta.status_code
    assert tem_erro(resposta)
    assert not modelos().exists()
    assert arquivos_no_disco(midia) == set()
    assert itens_do_log() == []


def ordenados(triangulos):
    linhas = np.asarray(triangulos, dtype="<f4").reshape(len(triangulos), 9)
    return linhas[np.lexsort(linhas.T)]


def leve_de(modelo):
    return ler_stl(arquivos_do_modelo(modelo)[1].read_bytes())


# Arquivos aceitos.


ACEITOS = {
    "binario": lambda: stl_binario(),
    "binario que começa com solid": lambda: stl_binario(cabecalho=b"solid peca"),
    "texto": lambda: stl_texto(),
    "texto com CRLF": lambda: stl_texto(fim="\r\n"),
}


@pytest.mark.parametrize("caso", ACEITOS)
def test_stl_aceito(cadastro, midia, caso):
    """Versão leve automática, "Envio de STL": guarda o original e a leve."""
    enviado = ACEITOS[caso]()

    modelo = cadastrar_modelo(
        cadastro, arquivo=enviado, nome_do_arquivo="fulano-na-bancada.txt"
    )

    original, leve = arquivos_do_modelo(modelo)
    assert original != leve
    assert arquivos_no_disco(midia) == {original, leve}
    for caminho in (original, leve):
        assert caminho.parent == midia / "modelos"
        assert "fulano" not in caminho.name
    assert original.read_bytes() == enviado
    assert modelo.triangulos == 12
    cabecalho, triangulos = ler_stl(leve.read_bytes())
    assert set(cabecalho) <= {0, 32}, "o cabeçalho da leve é em branco"
    np.testing.assert_allclose(ordenados(triangulos), ordenados(cubo()), rtol=1e-5)


@pytest.mark.parametrize(
    "conteudo",
    [
        lambda: stl_binario(cabecalho=SEGREDO),
        lambda: stl_texto(nome=SEGREDO.decode()),
    ],
    ids=["binario", "texto"],
)
def test_cabecalho_da_leve_nao_traz_o_texto(cadastro, conteudo):
    """Versão leve automática (design: cabeçalho em branco)."""
    modelo = cadastrar_modelo(cadastro, arquivo=conteudo())

    assert SEGREDO not in arquivos_do_modelo(modelo)[1].read_bytes()


def test_cem_mil_triangulos_ficam_todos(cadastro):
    """Versão leve automática (design: até 100 mil é só regravado)."""
    malha = toro(250, 200)

    modelo = cadastrar_modelo(cadastro, arquivo=stl_binario(malha))

    _, triangulos = leve_de(modelo)
    assert modelo.triangulos == len(triangulos) == 100_000
    np.testing.assert_array_equal(ordenados(triangulos), ordenados(malha))


def test_modelo_grande_e_simplificado(cadastro):
    """Versão leve automática (design: até 100 mil, nas mesmas coordenadas)."""
    malha = toro(300, 200)
    enviado = stl_binario(malha, cabecalho=SEGREDO)

    modelo = cadastrar_modelo(cadastro, arquivo=enviado)

    original, leve = arquivos_do_modelo(modelo)
    assert original.read_bytes() == enviado
    assert modelo.triangulos == 120_000
    dados = leve.read_bytes()
    assert SEGREDO not in dados
    _, triangulos = ler_stl(dados)
    assert 1_000 < len(triangulos) <= 100_000
    assert np.isfinite(triangulos).all()
    for funcao in (np.min, np.max):
        np.testing.assert_allclose(
            funcao(triangulos, axis=(0, 1)), funcao(malha, axis=(0, 1)), atol=0.5
        )


# Arquivos recusados.


def com_coordenada(valor):
    malha = cubo().copy()
    malha[5, 1, 2] = valor
    return malha


def texto_com(valor):
    return stl_texto().replace(b"vertex 0.000000e+00", f"vertex {valor}".encode(), 1)


RECUSADOS = {
    "html": lambda: b"<!doctype html><script>alert(1)</script>",
    "html longo": lambda: b"<!doctype html>" + b"<p>pagina</p>" * 100,
    "png": lambda: b"\x89PNG\r\n\x1a\n" + bytes(200),
    "vazio": lambda: b"",
    "texto qualquer": lambda: b"solid isto nao e um modelo",
    "binario cortado": lambda: stl_binario()[:-20],
    "so o cabecalho": lambda: stl_binario()[:80],
    "contagem maior": lambda: stl_binario(contagem=13),
    "contagem menor": lambda: stl_binario(contagem=11),
    "contagem enorme": lambda: stl_binario(contagem=2**32 - 1),
    "binario sem triangulos": lambda: stl_binario(cubo()[:0]),
    "texto sem triangulos": lambda: b"solid x\nendsolid x\n",
    "texto cortado": lambda: stl_texto()[: len(stl_texto()) // 2],
    "texto com dois vertices": lambda: re.sub(
        rb"\n\s*vertex [^\n]*", b"", stl_texto(), count=1
    ),
    "texto com coordenada que falta": lambda: re.sub(
        rb"(vertex \S+ \S+) \S+", rb"\1", stl_texto(), count=1
    ),
    "texto com coordenada que nao e numero": lambda: texto_com("abc"),
    "binario com NaN": lambda: stl_binario(com_coordenada(np.nan)),
    "binario com infinito": lambda: stl_binario(com_coordenada(np.inf)),
    "texto com NaN": lambda: texto_com("nan"),
    "texto com infinito": lambda: texto_com("-inf"),
    "texto grande demais para o STL": lambda: texto_com("1e39"),
}


@pytest.mark.parametrize("caso", RECUSADOS)
def test_arquivo_recusado(midia, caso):
    """Arquivo conferido, "Outro arquivo com nome de STL": recusa e explica."""
    client = Client(raise_request_exception=False)
    client.force_login(personagem("com_modelos_3d"))

    resposta = enviar_modelo(client, arquivo=RECUSADOS[caso](), nome_do_arquivo="a.stl")

    recusado(resposta, midia)


def test_maior_que_100_mb(cadastro, midia, tmp_path):
    """Arquivo conferido: passa do limite, mesmo sendo um STL que bate.

    Arquivo esparso: só o cabeçalho é escrito de fato.
    """
    total = 2_097_152
    grande = tmp_path / "grande.stl"
    with grande.open("wb") as saida:
        saida.write(bytes(80) + total.to_bytes(4, "little"))
        saida.truncate(84 + 50 * total)

    with grande.open("rb") as entrada:
        resposta = cadastro.post(NOVO_MODELO, dados_do_modelo(arquivo=entrada))

    recusado(resposta, midia)


@pytest.mark.parametrize("caso", ["html", "binario cortado", "texto com NaN"])
def test_troca_por_arquivo_ruim_nao_muda_nada(cadastro, midia, caso):
    """Arquivo conferido: na edição, os arquivos em uso continuam."""
    modelo = cadastrar_modelo(cadastro)
    antes = list(modelos().values()), arquivos_no_disco(midia), itens_do_log()

    resposta = enviar_modelo(cadastro, modelo, nome="Outro", arquivo=RECUSADOS[caso]())

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    depois = list(modelos().values()), arquivos_no_disco(midia), itens_do_log()
    assert depois == antes


# O processo da conversão.


class Processos:
    """Observa os processos que o portal abre; `troca` muda o que eles fazem."""

    def __init__(self, monkeypatch):
        self.abertos, self.tempos = [], []
        self.troca = None  # código Python a rodar no lugar da conversão
        self.durante = None  # chamado enquanto o portal espera o processo
        iniciar, esperar = subprocess.Popen.__init__, subprocess.Popen.communicate
        eu = self

        def abrir(processo, args, *resto, **opcoes):
            eu.abertos.append(opcoes.get("env"))
            if eu.troca:
                args = [sys.executable, "-c", eu.troca]
            iniciar(processo, args, *resto, **opcoes)

        def comunicar(processo, input=None, timeout=None):
            eu.tempos.append(timeout)
            if eu.durante:
                eu.durante(processo)
            return esperar(processo, input, timeout)

        monkeypatch.setattr(subprocess.Popen, "__init__", abrir)
        monkeypatch.setattr(subprocess.Popen, "communicate", comunicar)


@pytest.fixture
def processos(monkeypatch):
    return Processos(monkeypatch)


def travas():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND database = "
            "(SELECT oid FROM pg_database WHERE datname = current_database())"
        )
        return cursor.fetchone()[0]


def test_conversao_em_processo_separado_com_trava(cadastro, processos):
    """Versão leve automática (design: processo sem as variáveis e com trava)."""
    durante = []
    processos.durante = lambda processo: durante.append(travas())

    cadastrar_modelo(cadastro)

    assert len(processos.abertos) == 1
    (ambiente,) = processos.abertos
    assert ambiente is not None, "o processo herdou o ambiente do portal"
    assert not [c for c in ambiente if c.startswith(("DJANGO_", "POSTGRES_"))]
    assert processos.tempos[0] is not None and processos.tempos[0] <= 40
    assert durante == [1], "a conversão roda com a trava no banco"
    assert travas() == 0


@pytest.mark.parametrize(
    "campos", [{"autor": ""}, {"licenca": "x"}, {"nome": "n" * 121}], ids=str
)
def test_formulario_errado_nem_converte(cadastro, processos, campos):
    """Arquivo conferido (design: só converte se o resto estiver certo)."""
    resposta = enviar_modelo(cadastro, **campos)

    assert resposta.status_code == 200
    assert processos.abertos == []


def estourar_o_tempo(processos):
    vistos = set()

    def durante(processo):
        if processo not in vistos:
            vistos.add(processo)
            raise subprocess.TimeoutExpired(processo.args, 40)

    processos.troca = "import time; time.sleep(30)"
    processos.durante = durante


@pytest.mark.parametrize(
    "falha",
    [
        estourar_o_tempo,
        lambda p: setattr(p, "troca", "raise SystemExit(1)"),
        lambda p: setattr(
            p, "troca", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"
        ),
    ],
    ids=["tempo esgotado", "erro", "morto"],
)
def test_conversao_que_falha(cadastro, midia, processos, falha):
    """Arquivo conferido (design: falhou, nada fica e o formulário explica)."""
    falha(processos)

    resposta = enviar_modelo(cadastro)

    assert processos.abertos, "o portal não abriu o processo da conversão"
    recusado(resposta, midia)
    assert travas() == 0


def quem_cadastra():
    client = Client(raise_request_exception=False)
    client.force_login(personagem("com_modelos_3d"))
    return client


@VARIAS_CONEXOES
def test_uma_conversao_por_vez(processos):
    """Versão leve automática (design: uma conversão por vez, e a outra espera)."""
    intervalos = []

    def durante(processo):
        inicio = time.monotonic()
        time.sleep(0.5)
        intervalos.append((inicio, time.monotonic()))

    processos.durante = durante

    codigos = em_paralelo(
        lambda c: enviar_modelo(c).status_code, [quem_cadastra(), quem_cadastra()], 2
    )

    assert codigos == [302, 302]
    assert len(intervalos) == 2
    primeiro, segundo = sorted(intervalos)
    assert primeiro[1] <= segundo[0], "as duas conversões rodaram juntas"


@VARIAS_CONEXOES
def test_servidor_ocupado(midia, processos):
    """Versão leve automática (design: depois de 15 segundos, servidor ocupado).

    Demora os 15 segundos da espera.
    """
    entrou, liberar = threading.Event(), threading.Event()

    def durante(processo):
        if not entrou.is_set():
            entrou.set()
            liberar.wait(30)

    processos.durante = durante
    primeiro, segundo = quem_cadastra(), quem_cadastra()

    def enviar(ordem):
        if ordem == 0:
            return enviar_modelo(primeiro, nome="Primeiro"), 0
        assert entrou.wait(10), "a primeira conversão não começou"
        inicio = time.monotonic()
        try:
            return enviar_modelo(segundo, nome="Segundo"), time.monotonic() - inicio
        finally:
            liberar.set()

    (ganhou, _), (ocupado, espera) = em_paralelo(enviar, [0, 1], 2)

    assert ocupado.status_code == 200
    assert "ocupado" in ocupado.content.decode()
    assert 14 <= espera < 25, espera
    assert ganhou.status_code == 302
    assert [m.nome for m in modelos()] == ["Primeiro"]
    assert len(arquivos_no_disco(midia)) == 2


# Arquivos no disco.


def test_trocar_apaga_os_antigos(cadastro, midia):
    """Versão leve automática (design: trocar apaga os arquivos antigos)."""
    outro = cadastrar_modelo(cadastro, nome="Outro")
    modelo = cadastrar_modelo(cadastro)
    antigos = set(arquivos_do_modelo(modelo))
    novo = stl_binario(cubo(1, 2, 3))

    assert enviar_modelo(cadastro, modelo, arquivo=novo).status_code == 302

    novos = set(arquivos_do_modelo(modelo))
    assert novos.isdisjoint(antigos)
    assert arquivos_no_disco(midia) == novos | set(arquivos_do_modelo(outro))
    assert arquivos_do_modelo(modelo)[0].read_bytes() == novo
    assert leve_de(modelo)[1].max() == 3


def test_editar_sem_arquivo_mantem_os_arquivos(cadastro, midia):
    """Modelos cadastráveis (design: o arquivo é opcional na edição)."""
    modelo = cadastrar_modelo(cadastro)
    antes = arquivos_do_modelo(modelo)

    enviar_modelo(cadastro, modelo, nome="Outro nome")

    assert arquivos_do_modelo(modelo) == antes
    assert arquivos_no_disco(midia) == set(antes)


def test_excluir_apaga_os_arquivos(cadastro, midia):
    """Quem cadastra, "Exclusão": some da biblioteca e os arquivos são apagados."""
    outro = cadastrar_modelo(cadastro, nome="Outro")
    modelo = cadastrar_modelo(cadastro)

    assert excluir_modelo(cadastro, modelo).status_code == 302

    assert [m.pk for m in modelos()] == [outro.pk]
    assert arquivos_no_disco(midia) == set(arquivos_do_modelo(outro))


@pytest.mark.parametrize("link", [False, True], ids=["pastas", "temporarios-em-link"])
def test_comando_apaga_so_as_sobras_antigas(cadastro, midia, link):
    """Arquivo conferido (design: `apagar_arquivos_sobrando` cuida dos modelos)."""
    em_uso = arquivos_do_modelo(cadastrar_modelo(cadastro))
    velha, nova = (midia / "modelos" / f"{uuid.uuid4().hex}.stl" for _ in range(2))
    for caminho in (velha, nova):
        caminho.write_bytes(b"x")
    ontem = time.time() - 25 * 3600
    for caminho in (velha, *em_uso):
        os.utime(caminho, (ontem, ontem))
    if link:
        (midia / "temporarios").symlink_to(midia / "modelos")

    call_command("apagar_arquivos_sobrando")

    assert arquivos_no_disco(midia / "modelos") == {nova, *em_uso}


# Implantação.


def ler(nome):
    return (RAIZ / nome).read_text(encoding="utf-8")


def test_nginx_para_o_envio_de_modelos():
    """Arquivo conferido (design: 110 MB, limites de pedidos e 90 segundos)."""
    texto = re.sub(r"#.*", "", ler("docker/nginx.conf"))
    blocos = dict(re.findall(r"location\s+([^{]+?)\s*\{([^{}]*)\}", texto))

    assert "/painel/modelos/" in blocos
    bloco = blocos["/painel/modelos/"]
    assert re.search(r"client_max_body_size\s+110[mM]\s*;", bloco)
    assert re.search(r"proxy_read_timeout\s+90s?\s*;", bloco)
    assert "proxy_pass" in bloco
    portfolio = blocos["/painel/portfolio/"]
    for regra in ("limit_req", "limit_req_status", "limit_conn", "limit_conn_status"):
        padrao = rf"\b{regra}\s+[^;]+;"
        assert re.findall(padrao, bloco) == re.findall(padrao, portfolio), regra


@pytest.mark.parametrize(
    "arquivo, linha",
    [("Dockerfile", "COPY modelos3d modelos3d"), (".dockerignore", "!modelos3d")],
)
def test_app_entra_na_imagem(arquivo, linha):
    """Modelos cadastráveis (design: app `modelos3d`)."""
    assert linha in ler(arquivo).splitlines()


@pytest.mark.parametrize("pacote", ["numpy", "fast-simplification"])
def test_dependencia_do_portal_com_versao_fixa(pacote):
    """Versão leve automática (design: versões fixas em `requirements.txt`)."""
    assert re.search(
        rf"^{pacote}==\d[\w.]*\s*$",
        ler("requirements.txt"),
        re.MULTILINE | re.IGNORECASE,
    )


@pytest.mark.parametrize("pacote", ["three", "esbuild"])
def test_dependencia_do_visualizador_com_versao_fixa(pacote):
    """Visualização no navegador (design: `three` e `esbuild` com versões fixas)."""
    projeto = json.loads(ler("frontend/package.json"))
    todas = projeto.get("dependencies", {}) | projeto.get("devDependencies", {})

    assert re.fullmatch(r"\d+\.\d+\.\d+", todas.get(pacote, "")), pacote
    trava = json.loads(ler("frontend/package-lock.json"))["packages"]
    assert trava[f"node_modules/{pacote}"]["version"] == todas[pacote]


def test_build_junta_o_visualizador():
    """Visualização no navegador (design: um arquivo só, por `esbuild`)."""
    frente = RAIZ / "frontend"
    build = json.loads(ler("frontend/package.json"))["scripts"]["build"]
    receita = build + "".join(f.read_text() for f in frente.glob("*.mjs"))
    fontes = "".join(f.read_text() for f in (frente / "src").rglob("*.js"))

    assert "esbuild" in receita and "visualizador" in receita
    assert "STLLoader" in fontes and "OrbitControls" in fontes
