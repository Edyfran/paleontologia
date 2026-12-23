"""Mudança add-catalogo-artesaos, issue #5: achados da revisão de segurança.

Requisito "Imagem enviada com segurança": um arquivo preparado ou pesado demais
não ocupa o servidor, e nada do original fica no disco.
"""

import os
import re
import time
import uuid
from pathlib import Path

import pytest
from conftest import (
    RAIZ,
    arquivo_enviado,
    arquivos_no_banco,
    arquivos_no_disco,
    artesao_com_portfolio,
    bytes_de_imagem,
    com_imagens,
    enviar_portfolio,
    tem_erro,
)
from django.core.management import call_command

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]


def com_varreduras(quantas):
    """JPEG progressivo com a última varredura repetida."""
    dados = bytes_de_imagem(tamanho=(64, 64), progressive=True)
    ultima = dados[dados.rindex(b"\xff\xda") : -2]
    return dados[:-2] + ultima * quantas + b"\xff\xd9"


@pytest.mark.parametrize(
    ("conteudo", "aviso"),
    [
        (lambda: com_varreduras(40), "Não deu para ler"),
        (lambda: bytes_de_imagem("PNG", (6000, 5000)), "megapixels"),
        (lambda: bytes_de_imagem("WEBP", (6000, 5000)), "megapixels"),
    ],
    ids=["jpeg com 40 varreduras", "png de 30 MP", "webp de 30 MP"],
)
def test_imagem_que_pesa_demais_e_recusada(client, midia, conteudo, aviso):
    """Imagem enviada com segurança (design: varreduras e megapixels)."""
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(client, croche, nova_1=arquivo_enviado(conteudo()))

    assert resposta.status_code == 200
    assert aviso in resposta.content.decode()
    assert arquivos_no_disco(midia) == set()


def test_jpeg_progressivo_e_jpeg_grande_continuam_aceitos(client):
    """Imagem enviada com segurança: foto comum de celular entra."""
    _, croche = artesao_com_portfolio(client)

    resposta = enviar_portfolio(
        client,
        croche,
        nova_1=arquivo_enviado(bytes_de_imagem(progressive=True)),
        nova_2=arquivo_enviado(bytes_de_imagem(tamanho=(6000, 5000))),
    )

    assert resposta.status_code == 302
    assert len(arquivos_no_banco()) == 2


def test_imagem_demorada_vira_erro_no_formulario(client, midia, monkeypatch):
    """Imagem enviada com segurança (design: processo separado, com limite)."""
    from catalogo import imagens

    monkeypatch.setattr(imagens, "SEGUNDOS", 0.001)
    _, croche = artesao_com_portfolio(client)

    inicio = time.monotonic()
    resposta = enviar_portfolio(client, croche, nova_1=arquivo_enviado())

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert time.monotonic() - inicio < 5
    assert arquivos_no_disco(midia) == set()


@pytest.mark.parametrize("motivo", ["descrição vazia", "mais de três"])
def test_formulario_errado_nem_abre_a_imagem(client, monkeypatch, motivo):
    """Imagem enviada com segurança (design: só abre se o resto estiver certo)."""
    from catalogo import imagens

    _, croche = artesao_com_portfolio(client)
    campos = {"descricao": ""}
    if motivo == "mais de três":
        enviar_portfolio(
            client, croche, **{f"nova_{n}": arquivo_enviado() for n in (1, 2, 3)}
        )
        campos = {"foto": arquivo_enviado()}
    abertas = []
    monkeypatch.setattr(imagens, "processar", lambda *a, **k: abertas.append(a))

    resposta = enviar_portfolio(client, croche, nova_1=arquivo_enviado(), **campos)

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert abertas == []


def test_comando_apaga_so_as_sobras_antigas(client, midia):
    """Imagem enviada com segurança (design: sobras de um processo interrompido)."""
    _, croche = artesao_com_portfolio(client)
    com_imagens(client, croche)
    (em_uso,) = arquivos_no_banco().values()
    temporarios = midia / "temporarios"
    temporarios.mkdir()
    velhas = [
        midia / "portfolios" / f"{uuid.uuid4().hex}.jpg",
        temporarios / "velho.upload.jpg",
    ]
    novas = [
        midia / "portfolios" / f"{uuid.uuid4().hex}.jpg",
        temporarios / "novo.upload.jpg",
    ]
    ontem = time.time() - 25 * 3600
    for caminho in velhas + novas:
        caminho.write_bytes(b"x")
    for caminho in [*velhas, Path(em_uso)]:
        os.utime(caminho, (ontem, ontem))

    call_command("apagar_arquivos_sobrando")

    assert not any(caminho.exists() for caminho in velhas)
    assert all(caminho.exists() for caminho in [*novas, Path(em_uso)])


def test_comando_sem_pasta_de_envios():
    """Imagem enviada com segurança: servidor novo, sem nenhum envio."""
    call_command("apagar_arquivos_sobrando")


def test_nginx_limita_os_pedidos_de_envio():
    """Imagem enviada com segurança (design: limite de pedidos por visitante)."""
    texto = (RAIZ / "docker" / "nginx.conf").read_text()
    bloco = re.search(r"location /painel/portfolio/ \{(.*?)\}", texto, re.DOTALL)[1]
    assert "limit_req " in bloco
    assert "limit_conn " in bloco


def test_servidor_ocupado_avisa_e_nao_abre_outra_imagem(client, monkeypatch):
    """Imagem enviada com segurança (design: uma imagem por vez em cada processo)."""
    from catalogo import imagens

    monkeypatch.setattr(imagens, "ESPERA", 0.01)
    _, croche = artesao_com_portfolio(client)

    with imagens.VEZ:
        ocupado = enviar_portfolio(client, croche, nova_1=arquivo_enviado())
    depois = enviar_portfolio(client, croche, nova_1=arquivo_enviado())

    assert ocupado.status_code == 200
    assert "ocupado" in ocupado.content.decode()
    assert depois.status_code == 302


def test_comando_nao_segue_pasta_que_e_link(client, midia):
    """Imagem enviada com segurança: a limpeza nunca apaga imagem em uso."""
    _, croche = artesao_com_portfolio(client)
    com_imagens(client, croche)
    (em_uso,) = arquivos_no_banco().values()
    ontem = time.time() - 25 * 3600
    os.utime(em_uso, (ontem, ontem))
    (midia / "temporarios").symlink_to(midia / "portfolios")

    call_command("apagar_arquivos_sobrando")

    assert Path(em_uso).exists()


def test_portal_atende_durante_um_envio():
    """Imagem enviada com segurança (design: linhas de execução do Gunicorn)."""
    assert "--threads" in (RAIZ / "docker" / "entrada.sh").read_text()


def test_temporarios_esvaziados_na_subida():
    """Imagem enviada com segurança (design: temporários)."""
    texto = (RAIZ / "docker" / "entrada.sh").read_text()
    assert texto.index("media/temporarios") < texto.index("exec gunicorn")
