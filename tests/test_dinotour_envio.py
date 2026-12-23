"""Mudança add-dinotour, issue #10: o envio do vídeo, em partes.

Requisitos "Vídeo somente 360", "Vídeo em 8K", "Versões menores do vídeo",
"Envio que continua" e "Sem conversão no servidor".
"""

import os
import secrets
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from conftest import (
    PARTE,
    VARIAS_CONEXOES,
    arquivos_no_disco,
    cancelar_envio,
    comecar_envio,
    consertar_o_log,
    criar_sitio,
    criar_video,
    efetivando,
    em_paralelo,
    enviar_video,
    itens_do_log,
    mandar_parte,
    montar_mp4,
    pede_login,
    personagem,
    quebrar_o_log,
    url_de_comecar,
    url_de_envio,
    versao_pronta,
)
from django.core.management import call_command
from django.test import Client

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("senhas_rapidas", "midia", "disco"),
]

GIB = 1024**3


def entrar(quem="adm_dinotour"):
    client = Client()
    usuario = personagem(quem)
    client.force_login(usuario)
    client.usuario = usuario
    return client


@pytest.fixture
def adm(client):
    client.usuario = personagem("adm_dinotour")
    client.force_login(client.usuario)
    return client


@pytest.fixture
def video():
    return criar_video(criar_sitio(), "Trilha das pegadas")


def envios():
    from dinotour.models import Envio

    return Envio.objects.all()


def versoes():
    from dinotour.models import Versao

    return Versao.objects.all()


def um_video(largura=7680, tamanho=3000):
    """MP4 válido com dados sorteados, para conferir byte a byte."""
    return montar_mp4(largura, largura // 2, mdat=secrets.token_bytes(tamanho))


def arquivo_do_envio(pasta, envio):
    return pasta / "dinotour-envios" / f"{envio}.parte"


def publicados(pasta):
    return arquivos_no_disco(pasta / "dinotour")


def iniciar(client, video, conteudo_ou_tamanho):
    tamanho = conteudo_ou_tamanho
    if not isinstance(tamanho, int):
        tamanho = len(tamanho)
    resposta = comecar_envio(client, video, tamanho)
    assert resposta.status_code in (200, 201), (resposta.status_code, resposta.content)
    return resposta.json()


def envelhecer(envio, pasta, **quanto):
    quando = datetime.now(UTC) - timedelta(**quanto)
    envios().filter(pk=envio).update(criado_em=quando, atualizado_em=quando)
    caminho = arquivo_do_envio(pasta, envio)
    if caminho.exists():
        os.utime(caminho, (quando.timestamp(), quando.timestamp()))


def recusa(resposta, *status):
    assert resposta.status_code in status, (resposta.status_code, resposta.content)
    return resposta.json()["erro"]


# Envio completo.


def test_envio_em_8k(adm, video, midia):
    """Vídeo em 8K, "Envio em 8K" e Sem conversão, "Arquivo preservado"."""
    conteudo = um_video(7680, PARTE + 1000)

    comeco = iniciar(adm, video, conteudo)
    assert (comeco["recebido"], comeco["parte"]) == (0, PARTE)
    primeira = mandar_parte(adm, comeco["envio"], 0, conteudo[:PARTE])
    assert primeira.status_code == 200
    assert primeira.json() == {"recebido": PARTE, "pronto": False}
    assert arquivo_do_envio(midia, comeco["envio"]).read_bytes() == conteudo[:PARTE]
    fim = mandar_parte(adm, comeco["envio"], PARTE, conteudo[PARTE:])

    assert fim.status_code in (200, 201), fim.content
    assert fim.json() == {"recebido": len(conteudo), "pronto": True, "classe": "8k"}
    versao = versoes().get()
    assert (versao.midia_id, versao.classe) == (video.pk, "8k")
    assert (versao.largura, versao.altura) == (7680, 3840)
    assert versao.bytes == len(conteudo)
    assert versao.duracao == pytest.approx(120)
    assert versao.codec and versao.tem_local is False
    assert versao.arquivo.name.startswith("dinotour/")
    assert str(video.pk) not in versao.arquivo.name
    assert publicados(midia) == {midia / versao.arquivo.name}
    assert (midia / versao.arquivo.name).read_bytes() == conteudo
    assert not envios().exists()
    assert arquivos_no_disco(midia / "dinotour-envios") == set()


@pytest.mark.parametrize(
    "largura, classe",
    [(8192, "8k"), (7000, "8k"), (6999, "4k"), (3000, "4k"), (2999, "leve")],
)
def test_classe_sai_da_largura(adm, video, largura, classe):
    """Versões menores (design: o servidor tira a classe da largura)."""
    fim = enviar_video(adm, video, um_video(largura))
    assert fim.json()["classe"] == classe
    assert versoes().get().classe == classe


def test_tres_versoes_e_classe_repetida(adm, video, midia):
    """Versões menores (design: uma por classe; repetir é recusado)."""
    for largura in (7680, 3840, 1920):
        assert enviar_video(adm, video, um_video(largura)).json()["pronto"]
    assert sorted(v.classe for v in versoes()) == ["4k", "8k", "leve"]
    antes = {p: p.read_bytes() for p in publicados(midia)}

    erro = recusa(enviar_video(adm, video, um_video(4096)), 400)

    assert "exclu" in erro.lower()
    assert {p: p.read_bytes() for p in publicados(midia)} == antes
    assert versoes().count() == 3
    assert not envios().exists()
    assert arquivos_no_disco(midia / "dinotour-envios") == set()


@pytest.mark.parametrize(
    "conteudo",
    [montar_mp4(na_descricao=()), b"isto nao e um video " * 50, montar_mp4()[:-5]],
    ids=["sem-metadata", "nao-e-mp4", "cortado"],
)
def test_recusa_no_fim_apaga_tudo(adm, video, midia, conteudo):
    """Vídeo somente 360, "Vídeo sem metadata": recusa, explica e nada fica."""
    erro = recusa(enviar_video(adm, video, conteudo), 400)

    assert erro.strip()
    assert not versoes().exists() and not envios().exists()
    assert arquivos_no_disco(midia) == set()
    assert not [i for i in itens_do_log() if "enviado" in i[2]]


def test_log_do_envio(adm, video):
    """Envio (design: `vídeo enviado: <título> (8K)` como `alterou` do sítio)."""
    enviar_video(adm, video, um_video(1920))
    assert itens_do_log()[-1] == (
        "alterou",
        f"Sítio {video.sitio.nome}",
        "vídeo enviado: Trilha das pegadas (Leve)",
        "dinotour",
    )


# Retomada.


def test_queda_no_meio(adm, video, midia):
    """Envio que continua, "Queda no meio": retoma e o arquivo fica idêntico."""
    conteudo = um_video()
    envio = iniciar(adm, video, conteudo)["envio"]
    assert mandar_parte(adm, envio, 0, conteudo[:1000]).status_code == 200

    # Outra sessão da mesma pessoa, com o mesmo arquivo.
    depois = Client()
    depois.force_login(adm.usuario)
    retomada = iniciar(depois, video, conteudo)
    assert (retomada["envio"], retomada["recebido"]) == (envio, 1000)
    fim = enviar_video(depois, video, conteudo, parte=1000)

    assert fim.json()["pronto"] is True
    assert (midia / versoes().get().arquivo.name).read_bytes() == conteudo


def test_arquivo_de_outro_tamanho_recomeca(adm, video, midia):
    """Envio que continua (design: se for diferente, o antigo é apagado)."""
    antigo = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, antigo, 0, b"a" * 100)

    novo = iniciar(adm, video, 6000)

    assert novo["envio"] != antigo and novo["recebido"] == 0
    assert [str(e.pk) for e in envios()] == [novo["envio"]]
    assert not arquivo_do_envio(midia, antigo).exists()
    assert mandar_parte(adm, antigo, 100, b"b").status_code == 404


@pytest.mark.parametrize("inicio", [0, 50, 101, 4000])
def test_inicio_errado(adm, video, midia, inicio):
    """Envio que continua (design: 409 com o `recebido` certo)."""
    envio = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, envio, 0, b"a" * 100)

    resposta = mandar_parte(adm, envio, inicio, b"z" * 100)

    assert resposta.status_code == 409
    assert resposta.json()["recebido"] == 100
    assert arquivo_do_envio(midia, envio).read_bytes() == b"a" * 100
    assert envios().get().recebido == 100


@pytest.mark.parametrize("consulta", ["", "?inicio=", "?inicio=-1", "?inicio=abc"])
def test_parte_sem_inicio_valido(adm, video, consulta):
    """Envio que continua (design: `inicio` precisa ser igual ao `recebido`)."""
    envio = iniciar(adm, video, 5000)["envio"]
    resposta = adm.post(
        url_de_envio(envio) + consulta,
        b"a" * 100,
        content_type="application/octet-stream",
    )
    assert resposta.status_code in (400, 409)
    assert envios().get().recebido == 0


@VARIAS_CONEXOES
def test_duas_partes_ao_mesmo_tempo(video, midia):
    """Envio que continua (design: uma entra, a outra recebe 409)."""
    usuario = personagem("adm_dinotour")
    clientes = [Client(), Client()]
    for cliente in clientes:
        cliente.force_login(usuario)
    envio = iniciar(clientes[0], video, 4 * 1024 * 1024)["envio"]
    parte = secrets.token_bytes(2 * 1024 * 1024)

    respostas = em_paralelo(
        lambda cliente: cliente.post(
            url_de_envio(envio) + "?inicio=0",
            parte,
            content_type="application/octet-stream",
        ),
        clientes,
        2,
    )

    assert sorted(r.status_code for r in respostas) == [200, 409]
    assert envios().get().recebido == len(parte)
    assert arquivo_do_envio(midia, envio).read_bytes() == parte


# Limites.


def test_parte_maior_que_8_mb(adm, video, midia):
    """Envio (design: partes de até 8 MB)."""
    envio = iniciar(adm, video, 3 * PARTE)["envio"]

    resposta = mandar_parte(adm, envio, 0, bytes(PARTE + 1))

    assert resposta.status_code in (400, 413)
    assert envios().get().recebido == 0
    caminho = arquivo_do_envio(midia, envio)
    assert not caminho.exists() or caminho.stat().st_size == 0


def test_alem_do_tamanho_combinado(adm, video, midia):
    """Envio (design: o que passar do tamanho combinado é recusado)."""
    envio = iniciar(adm, video, 100)["envio"]
    mandar_parte(adm, envio, 0, b"a" * 60)

    resposta = mandar_parte(adm, envio, 60, b"b" * 41)

    assert resposta.status_code in (400, 413)
    assert not versoes().exists()
    caminho = arquivo_do_envio(midia, envio)
    assert not caminho.exists() or caminho.stat().st_size <= 100
    assert publicados(midia) == set()


def test_ate_2_gib(adm, video):
    """Vídeo em 8K (design: até 2 GiB por arquivo, recusado já no começo)."""
    erro = recusa(comecar_envio(adm, video, 2 * GIB + 1), 400)
    assert erro.strip() and not envios().exists()
    assert iniciar(adm, video, 2 * GIB)["recebido"] == 0


@pytest.mark.parametrize("tamanho", ["", "0", "-1", "abc", "1.5"])
def test_tamanho_invalido(adm, video, tamanho):
    """Envio (design: `tamanho` em bytes)."""
    resposta = comecar_envio(adm, video, tamanho)
    assert resposta.status_code == 400
    assert not envios().exists()


def test_disco_precisa_ficar_com_10_gb_livres(adm, video, disco, midia):
    """Envio (design: sobrar 10 GB depois do arquivo, senão 400 no passo 1)."""
    tamanho = GIB
    disco.livre = tamanho + 9 * 10**9
    assert recusa(comecar_envio(adm, video, tamanho), 400).strip()
    assert not envios().exists()
    assert arquivos_no_disco(midia) == set()

    disco.livre = tamanho + 11 * GIB
    assert iniciar(adm, video, tamanho)["recebido"] == 0


def test_disco_conta_os_outros_envios_abertos(adm, video, disco):
    """Envio (design: 10 GB livres também depois do que falta nos outros)."""
    iniciar(adm, criar_video(video.sitio, "Outro"), GIB)
    disco.livre = GIB + 11 * 10**9
    assert recusa(comecar_envio(adm, video, GIB), 400).strip()
    disco.livre = 2 * GIB + 11 * 10**9
    assert iniciar(adm, video, GIB)["recebido"] == 0


def test_outro_arquivo_do_mesmo_tamanho_comeca_de_novo(adm, video, midia):
    """Envio que continua (design: só retoma com a mesma marca)."""

    def comecar(marca):
        with efetivando():
            dados = {"tamanho": 5000, "marca": marca}
            return adm.post(url_de_comecar(video), dados)

    envio = comecar("1700000000000").json()["envio"]
    mandar_parte(adm, envio, 0, b"a" * 100)
    assert comecar("1700000000000").json()["recebido"] == 100

    novo = comecar("1800000000000").json()
    assert novo["envio"] != envio and novo["recebido"] == 0
    assert not arquivo_do_envio(midia, envio).exists()
    assert comecar("x" * 101).status_code == 400


def test_ate_3_envios_abertos(adm, video):
    """Envio (design: até 3 envios abertos por pessoa)."""
    outros = [criar_video(video.sitio, f"Vídeo {n}") for n in range(3)]
    abertos = [iniciar(adm, v, 5000)["envio"] for v in outros]

    resposta = comecar_envio(adm, video, 5000)

    assert 400 <= resposta.status_code < 500 and resposta.json()["erro"]
    assert envios().count() == 3
    # Retomar um deles não é abrir outro.
    assert iniciar(adm, outros[0], 5000)["envio"] == abertos[0]
    # O limite é de cada pessoa.
    assert iniciar(entrar("portal"), video, 5000)["recebido"] == 0
    cancelar_envio(adm, abertos[1])
    quarto = criar_video(video.sitio, "Outro")
    assert iniciar(adm, quarto, 5000)["recebido"] == 0


@pytest.mark.parametrize("tipo", ["foto", "foto360"])
def test_envio_so_para_video(adm, tipo):
    """Envio (design: o envio em partes é o do vídeo)."""
    from dinotour.models import Midia

    foto = Midia.objects.create(sitio=criar_sitio(), tipo=tipo, titulo="Foto")
    resposta = comecar_envio(adm, foto, 5000)
    assert resposta.status_code in (400, 404)
    assert not envios().exists()


def test_video_que_nao_existe(adm, video):
    """Envio: mídia ou envio inexistente responde 404."""
    assert iniciar(adm, video, 100)["recebido"] == 0
    assert comecar_envio(adm, uuid.uuid4(), 100).status_code == 404
    assert mandar_parte(adm, uuid.uuid4(), 0, b"a").status_code == 404
    assert cancelar_envio(adm, uuid.uuid4()).status_code == 404


# De quem é o envio.


def test_outra_pessoa_enquanto_o_envio_anda(adm, video, midia):
    """Envio (design: recebeu algo nos últimos 10 minutos, responde 409)."""
    envio = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, envio, 0, b"a" * 100)
    outra = entrar("portal")
    envelhecer(envio, midia, minutes=9)

    resposta = comecar_envio(outra, video, 5000)

    assert resposta.status_code == 409
    assert envios().get().recebido == 100
    assert arquivo_do_envio(midia, envio).exists()


def test_qualquer_administrador_cancela(adm, video, midia):
    """Envio (design: quem administra o Dinotour pode cancelar)."""
    envio = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, envio, 0, b"a" * 100)
    outra = entrar("portal")
    # Começado agora também conta como em andamento.
    assert comecar_envio(outra, video, 5000).status_code == 409
    assert cancelar_envio(outra, envio).status_code in (200, 204, 302)
    assert not envios().exists()
    assert not arquivo_do_envio(midia, envio).exists()


def test_outra_pessoa_depois_de_10_minutos(adm, video, midia):
    """Envio (design: envio diferente e parado é apagado, e começa outro)."""
    envio = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, envio, 0, b"a" * 100)
    envelhecer(envio, midia, minutes=11)
    outra = entrar("portal")

    novo = iniciar(outra, video, 5000)

    assert novo["envio"] != envio and novo["recebido"] == 0
    assert envios().get().quem == outra.usuario
    assert not arquivo_do_envio(midia, envio).exists()


@pytest.mark.parametrize("quem", ["portal", "adm_dinotour"])
def test_so_quem_comecou_manda_partes(adm, video, midia, quem):
    """Envio (design: só quem começou o envio manda partes)."""
    envio = iniciar(adm, video, 5000)["envio"]

    resposta = mandar_parte(entrar(quem), envio, 0, b"z" * 100)

    assert resposta.status_code in (403, 404)
    assert envios().get().recebido == 0


@pytest.mark.parametrize("quem", ["guia", "adm_turismo", "sem_papel"])
def test_quem_nao_envia(adm, video, quem):
    """Sítios cadastráveis (design: só quem administra o Dinotour envia)."""
    envio = iniciar(adm, video, 5000)["envio"]
    client = entrar(quem)
    assert comecar_envio(client, video, 5000).status_code == 403
    assert mandar_parte(client, envio, 0, b"a").status_code == 403
    assert cancelar_envio(client, envio).status_code == 403
    assert envios().get().recebido == 0


def test_quem_perde_o_papel_no_meio(adm, video):
    """Envio (design: a permissão é conferida a cada parte)."""
    from contas.models import Vinculo

    envio = iniciar(adm, video, 5000)["envio"]
    Vinculo.objects.filter(usuario=adm.usuario).delete()
    assert mandar_parte(adm, envio, 0, b"a").status_code == 403
    assert envios().get().recebido == 0


def test_visitante_nao_envia(client, video):
    """Envio: sem login, vai para a entrada e nada é gravado."""
    envio = iniciar(entrar(), video, 5000)["envio"]
    for endereco, resposta in (
        (url_de_comecar(video), comecar_envio(client, video, 100)),
        (url_de_envio(envio), mandar_parte(client, envio, 0, b"a")),
        (f"{url_de_envio(envio)}cancelar/", cancelar_envio(client, envio)),
    ):
        assert resposta.status_code == 302, endereco
        assert resposta["Location"].startswith("/entrar/"), endereco
    pede_login(client.get(url_de_comecar(video)), url_de_comecar(video))
    assert envios().get().recebido == 0


def test_envio_so_por_post(adm, video):
    """Envio (design: começar, mandar parte e cancelar são POST)."""
    envio = iniciar(adm, video, 5000)["envio"]
    base = url_de_envio(envio)
    for endereco in (url_de_comecar(video), base, f"{base}cancelar/"):
        assert adm.get(endereco).status_code == 405, endereco
    assert envios().count() == 1


def test_envio_sem_csrf(video):
    """Envio: POST sem o código do formulário é recusado."""
    envio = iniciar(entrar(), video, 5000)["envio"]
    client = Client(enforce_csrf_checks=True)
    client.force_login(personagem("portal"))
    assert comecar_envio(client, video, 5000).status_code == 403
    assert mandar_parte(client, envio, 0, b"a").status_code == 403
    assert cancelar_envio(client, envio).status_code == 403
    assert envios().get().recebido == 0


# Cancelar, expirar e limpar.


def test_cancelar_apaga_tudo(adm, video, midia):
    """Envio (design: cancelar apaga tudo)."""
    envio = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, envio, 0, b"a" * 100)

    assert cancelar_envio(adm, envio).status_code in (200, 204, 302)

    assert not envios().exists()
    assert arquivos_no_disco(midia) == set()
    assert mandar_parte(adm, envio, 100, b"a").status_code == 404


def test_comecar_outro_apaga_o_expirado(adm, video, midia):
    """Envio (design: parado há mais de 24 horas é apagado ao começar outro)."""
    velho = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, velho, 0, b"a" * 100)
    recente = iniciar(adm, criar_video(video.sitio, "Recente"), 5000)["envio"]
    envelhecer(velho, midia, hours=25)
    envelhecer(recente, midia, hours=23)

    novo = iniciar(adm, criar_video(video.sitio, "Novo"), 5000)["envio"]

    assert {str(e.pk) for e in envios()} == {recente, novo}
    assert not arquivo_do_envio(midia, velho).exists()


def test_comando_apaga_envios_parados_e_sobras(adm, video, midia):
    """Envio (design: `apagar_arquivos_sobrando` cuida das duas pastas)."""
    velho = iniciar(adm, video, 5000)["envio"]
    mandar_parte(adm, velho, 0, b"a" * 100)
    recente = iniciar(adm, criar_video(video.sitio, "Recente"), 5000)["envio"]
    mandar_parte(adm, recente, 0, b"a" * 100)
    envelhecer(velho, midia, hours=25)
    envelhecer(recente, midia, hours=23)
    publicada = midia / versao_pronta(midia, video).arquivo.name
    ontem = time.time() - 25 * 3600
    os.utime(publicada, (ontem, ontem))
    antigas, novas = [], []
    for pasta, sufixo in (("dinotour", "mp4"), ("dinotour-envios", "parte")):
        for lista, idade in ((antigas, ontem), (novas, time.time())):
            caminho = midia / pasta / f"{uuid.uuid4()}.{sufixo}"
            caminho.write_bytes(b"x")
            os.utime(caminho, (idade, idade))
            lista.append(caminho)

    call_command("apagar_arquivos_sobrando")

    assert [str(e.pk) for e in envios()] == [recente]
    assert arquivos_no_disco(midia) == {
        publicada,
        arquivo_do_envio(midia, recente),
        *novas,
    }


def test_sem_log_nao_fica_arquivo(video, midia):
    """Envio (design: a versão e o registro são gravados juntos)."""
    client = Client(raise_request_exception=False)
    client.force_login(personagem("adm_dinotour"))
    conteudo = um_video()
    envio = iniciar(client, video, conteudo)["envio"]
    quebrar_o_log()
    try:
        resposta = mandar_parte(client, envio, 0, conteudo)
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert not versoes().exists()
    assert publicados(midia) == set()
