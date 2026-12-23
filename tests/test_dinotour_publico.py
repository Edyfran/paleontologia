"""Mudança add-dinotour, issue #10: telas públicas, entrega e ligação com o turismo.

Requisitos "Várias mídias por sítio", "Player próprio", "Versões menores do
vídeo" e "Opção de ocultar as coordenadas" do Dinotour, e "Link opcional para o
Dinotour" do turismo (cenários "Com link" e "Sem link"). O comportamento do
player em JavaScript é conferido no navegador.
"""

import json
import re
import uuid
from urllib.parse import urlsplit

import pytest
from conftest import (
    COORDENADAS,
    DINOTOUR,
    LOCAIS,
    NOVO_LOCAL,
    PAINEL_DINOTOUR,
    RAIZ,
    VAZAMENTO,
    criar_local,
    criar_roteiro,
    criar_sitio,
    criar_video,
    efetivando,
    enviar_foto_360,
    enviar_video,
    formulario_com,
    foto_do_sitio,
    itens_do_log,
    montar_mp4,
    no_dinotour,
    novo_guia,
    pagina_do_sitio,
    personagem,
    tem_erro,
    texto_visivel,
    url_da_foto,
    url_da_versao,
    versao_pronta,
)
from django.db import IntegrityError, connection, transaction
from django.test import Client
from django.test.utils import CaptureQueriesContext

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]


def ler(endereco, client=None):
    resposta = (client or Client()).get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    return resposta


def corpo(resposta):
    if resposta.streaming:
        return b"".join(resposta.streaming_content)
    return resposta.content


def scripts(pagina):
    return re.findall(r'<script\b[^>]*\bsrc="([^"]+)"', pagina)


def entrar(quem):
    client = Client()
    client.force_login(personagem(quem))
    return client


def pagina_do_local(local):
    return f"/turismo/locais/{local.slug}/"


# Página do sítio.


def test_seis_midias(midia, disco):
    """Várias mídias por sítio, "Mídias variadas": a página mostra as seis."""
    from dinotour.models import Midia, Versao

    sitio = criar_sitio()
    adm = entrar("adm_dinotour")
    for n in (1, 2):
        no_dinotour(adm, f"{sitio.pk}/videos/", {"titulo": f"Vídeo número {n}"})
        video = Midia.objects.get(titulo=f"Vídeo número {n}")
        conteudo = montar_mp4(mdat=bytes([n]) * 50)
        assert enviar_video(adm, video, conteudo).json()["pronto"] is True
    assert enviar_foto_360(adm, sitio, titulo="Volta inteira").status_code == 302
    for n in (1, 2, 3):
        resposta = enviar_foto_360(adm, sitio, tipo="foto", titulo=f"Retrato {n}")
        assert resposta.status_code == 302

    pagina = ler(pagina_do_sitio(sitio))

    fonte, visivel = pagina.content.decode(), texto_visivel(pagina)
    for versao in Versao.objects.all():
        assert url_da_versao(versao) in fonte
    fotos = Midia.objects.exclude(tipo="video360")
    assert fotos.count() == 4
    for foto in fotos:
        assert url_da_foto(foto) in fonte
    for n in (1, 2):
        assert f"Vídeo número {n}" in visivel
    assert "Volta inteira" in visivel
    assert visivel.count("Abrir em 360") == 3
    for n in (1, 2, 3):
        assert f"Retrato {n}" in fonte
    # Na ordem de envio.
    assert fonte.index("Vídeo número 1") < fonte.index("Vídeo número 2")
    assert (
        fonte.index("Retrato 1") < fonte.index("Retrato 2") < fonte.index("Retrato 3")
    )


def test_titulo_e_o_texto_da_foto(midia):
    """Várias mídias (design: o título é o texto para quem não enxerga)."""
    sitio = criar_sitio()
    foto = foto_do_sitio(midia, sitio, titulo="Pegada de terópode")
    fonte = ler(pagina_do_sitio(sitio)).content.decode()
    (imagem,) = [
        t for t in re.findall(r"<img\b[^>]*>", fonte) if url_da_foto(foto) in t
    ]
    assert 'alt="Pegada de terópode"' in imagem


def test_nada_pesado_antes_do_toque(midia):
    """Player próprio (design: a mídia 360 só é baixada ao abrir)."""
    sitio = criar_sitio()
    versao_pronta(midia, criar_video(sitio))
    foto = foto_do_sitio(midia, sitio, tipo="foto360")

    fonte = ler(pagina_do_sitio(sitio)).content.decode()

    for imagem in re.findall(r"<img\b[^>]*>", fonte):
        assert url_da_foto(foto) not in imagem
    for video in re.findall(r"<video\b[^>]*>", fonte):
        assert 'preload="none"' in video and "autoplay" not in video
    assert not re.search(r'rel="(preload|prefetch)"[^>]*/dinotour/', fonte)


def test_video_toca_dentro_do_portal(midia):
    """Player próprio, "Assistir": player do portal, só na página do sítio."""
    sitio = criar_sitio()
    versao = versao_pronta(midia, criar_video(sitio))

    fonte = ler(pagina_do_sitio(sitio)).content.decode()

    assert url_da_versao(versao) in fonte and "youtu" not in fonte.lower()
    assert any(s.endswith("js/panorama.js") for s in scripts(fonte))
    assert [s for s in scripts(fonte) if urlsplit(s).netloc] == []
    for endereco in (DINOTOUR, "/"):
        assert "panorama" not in " ".join(scripts(ler(endereco).content.decode()))


def test_scripts_entram_no_build():
    """Player próprio e Envio que continua (design: `panorama.js` e `envio.js`)."""
    build = json.loads((RAIZ / "frontend" / "package.json").read_text())["scripts"]
    montagem = build["build"] + (RAIZ / "frontend" / "copiar.mjs").read_text()
    for nome in ("panorama.js", "envio.js"):
        assert nome in montagem, nome


@pytest.mark.parametrize("classes", [["8k"], ["leve"], ["8k", "4k", "leve"]])
def test_versoes_entregues_ao_player(midia, classes):
    """Versões menores, "Com versões menores" e "Só 8K": a página oferece todas."""
    sitio = criar_sitio()
    video = criar_video(sitio, "Trilha do rio")
    versoes = [versao_pronta(midia, video, c) for c in classes]

    pagina = ler(pagina_do_sitio(sitio))

    assert "Trilha do rio" in texto_visivel(pagina)
    for versao in versoes:
        assert url_da_versao(versao) in pagina.content.decode()


def test_video_sem_versao_nao_aparece(midia):
    """Versões menores (design: o vídeo sem versão pronta não aparece)."""
    sitio = criar_sitio()
    criar_video(sitio, "Ainda sem arquivo")
    pagina = ler(pagina_do_sitio(sitio))
    assert "Ainda sem arquivo" not in pagina.content.decode()
    assert "Abrir em 360" not in texto_visivel(pagina)


def test_sitio_sem_midia_aparece():
    """Sítios cadastráveis, "Sítio novo": aparece mesmo sem mídia."""
    sitio = criar_sitio("Sítio vazio")
    assert "Sítio vazio" in texto_visivel(ler(DINOTOUR))
    assert "Sítio vazio" in texto_visivel(ler(pagina_do_sitio(sitio)))
    assert Client().get(f"{DINOTOUR}nao-existe/").status_code == 404


# Lista.


def test_lista_em_ordem_alfabetica_com_24_por_pagina():
    """Sítios cadastráveis (design: ordem alfabética, 24 por página)."""
    nomes = [f"Lugar {n:02}" for n in range(25)]
    for nome in reversed(nomes):
        criar_sitio(nome)

    def achar(endereco):
        return list(
            dict.fromkeys(re.findall(r"Lugar \d\d", texto_visivel(ler(endereco))))
        )

    assert achar(DINOTOUR) == nomes[:24]
    assert achar(f"{DINOTOUR}?page=2") == nomes[24:]
    assert "page=2" in ler(DINOTOUR).content.decode()
    assert Client().get(f"{DINOTOUR}?page=abc").status_code in (200, 404)


def test_lista_mostra_a_primeira_foto_normal(midia):
    """Sítios cadastráveis (design: a primeira foto normal de cada sítio)."""
    sitio = criar_sitio()
    panorama = foto_do_sitio(midia, sitio, tipo="foto360")
    primeira = foto_do_sitio(midia, sitio)
    segunda = foto_do_sitio(midia, sitio)
    fonte = ler(DINOTOUR).content.decode()
    assert url_da_foto(primeira) in fonte
    assert url_da_foto(segunda) not in fonte and url_da_foto(panorama) not in fonte


@pytest.mark.parametrize("endereco", ["lista", "sitio"])
def test_consultas_nao_crescem(midia, endereco):
    """Várias mídias: as consultas não dependem da quantidade."""
    sitio = criar_sitio("Principal", ocultar_coordenadas=False)

    def semear():
        video = criar_video(sitio)
        versao_pronta(midia, video, "8k")
        versao_pronta(midia, video, "4k")
        foto_do_sitio(midia, sitio)
        foto_do_sitio(midia, sitio, tipo="foto360")
        outro = criar_sitio("Outro")
        foto_do_sitio(midia, outro)
        criar_local(sitio=outro)
        criar_local(sitio=sitio)

    onde = DINOTOUR if endereco == "lista" else pagina_do_sitio(sitio)

    def contar():
        with CaptureQueriesContext(connection) as capturadas:
            ler(onde)
        return len(capturadas)

    semear()
    antes = contar()
    for _ in range(5):
        semear()
    assert contar() == antes


def test_texto_digitado_nao_vira_html(midia):
    """Sítios cadastráveis: nada do que foi cadastrado é interpretado como HTML."""
    mau = '"><script>alert(1)</script>'
    sitio = criar_sitio(f"Sítio {mau}", descricao=mau)
    video = criar_video(sitio, mau)
    versao_pronta(midia, video)
    foto_do_sitio(midia, sitio, titulo=mau)
    foto_do_sitio(midia, sitio, tipo="foto360", titulo=mau)
    local = criar_local(sitio=sitio)
    for endereco in (DINOTOUR, pagina_do_sitio(sitio), pagina_do_local(local)):
        fonte = ler(endereco).content.decode()
        assert "<script>alert" not in fonte, endereco


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_telas_publicas_so_get_e_head(midia, metodo):
    """Sítios cadastráveis (design: telas públicas só aceitam GET e HEAD)."""
    sitio = criar_sitio()
    versao = versao_pronta(midia, criar_video(sitio))
    foto = foto_do_sitio(midia, sitio)
    enderecos = [DINOTOUR, pagina_do_sitio(sitio), url_da_foto(foto)]
    for endereco in [*enderecos, url_da_versao(versao)]:
        assert getattr(Client(), metodo)(endereco).status_code == 405, endereco
        assert Client().head(endereco).status_code == 200, endereco


# Entrega dos arquivos.


@pytest.fixture
def arquivos(midia):
    """(endereço público, objeto, tipo) da foto, da 360 e do vídeo."""
    sitio = criar_sitio()
    versao = versao_pronta(midia, criar_video(sitio))
    foto = foto_do_sitio(midia, sitio)
    panorama = foto_do_sitio(midia, sitio, tipo="foto360")
    return [
        (url_da_foto(foto), foto, "image/jpeg"),
        (url_da_foto(panorama), panorama, "image/jpeg"),
        (url_da_versao(versao), versao, "video/mp4"),
    ]


def test_sem_nginx_o_django_entrega(arquivos, midia):
    """Sem conversão, "Arquivo preservado" (design: o arquivo inteiro)."""
    for endereco, objeto, tipo in arquivos:
        resposta = ler(endereco)
        assert resposta["Content-Type"] == tipo
        assert resposta["X-Content-Type-Options"] == "nosniff"
        assert "no-cache" in resposta["Cache-Control"]
        assert "X-Accel-Redirect" not in resposta
        assert corpo(resposta) == (midia / objeto.arquivo.name).read_bytes()


@pytest.mark.parametrize("metodo", ["get", "head"])
def test_nginx_entrega_o_arquivo(arquivos, settings, metodo):
    """Player próprio (design: `X-Accel-Redirect` para `/_enviados/dinotour/`)."""
    settings.NGINX_ENTREGA = True
    for endereco, objeto, tipo in arquivos:
        resposta = getattr(Client(), metodo)(endereco)
        assert resposta.status_code == 200, endereco
        assert resposta["X-Accel-Redirect"] == f"/_enviados/{objeto.arquivo.name}"
        assert objeto.arquivo.name.startswith("dinotour/")
        assert resposta["Content-Type"] == tipo
        assert "no-cache" in resposta["Cache-Control"]
        assert not resposta.streaming and resposta.content == b""


def test_endereco_que_nao_existe(arquivos, midia):
    """Player próprio: mídia inexistente ou fora do Dinotour responde 404."""
    for endereco in (
        f"/dinotour/fotos/{uuid.uuid4()}.jpg",
        f"/dinotour/videos/{uuid.uuid4()}.mp4",
        "/media/" + arquivos[0][1].arquivo.name,
    ):
        assert Client().get(endereco).status_code == 404, endereco
    video = arquivos[2][1].midia
    assert Client().get(url_da_foto(video)).status_code == 404


def test_compose_e_nginx_da_entrega():
    """Player próprio (design: endereço interno, só `media/dinotour/`)."""
    nginx = re.sub(r"#.*", "", (RAIZ / "docker" / "nginx.conf").read_text())
    blocos = dict(re.findall(r"location\s+([^{]+?)\s*\{([^{}]*)\}", nginx))
    bloco = blocos["/_enviados/dinotour/"]
    assert "internal;" in bloco
    assert "alias /vol/enviados/dinotour/;" in bloco
    assert re.search(r"limit_conn \w+ 40;", bloco)
    assert "nosniff" in bloco
    assert "max_ranges" not in nginx, "o vídeo precisa de pedido de trecho"
    assert "dinotour-envios" not in nginx


def test_nginx_para_o_envio():
    """Envio que continua (design: 41 MB nas telas e 9 MB nas partes)."""
    nginx = re.sub(r"#.*", "", (RAIZ / "docker" / "nginx.conf").read_text())
    blocos = dict(re.findall(r"location\s+([^{]+?)\s*\{([^{}]*)\}", nginx))
    painel, partes = blocos["/painel/dinotour/"], blocos["/painel/dinotour/envios/"]
    portfolio = blocos["/painel/portfolio/"]

    assert re.search(r"client_max_body_size\s+41[mM]\s*;", painel)
    for regra in ("limit_req", "limit_req_status", "limit_conn", "limit_conn_status"):
        padrao = rf"\b{regra}\s+[^;]+;"
        assert re.findall(padrao, painel) == re.findall(padrao, portfolio), regra
    assert re.search(r"client_max_body_size\s+9[mM]\s*;", partes)
    assert not re.search(r"\blimit_req\s", partes)
    assert re.search(r"\blimit_conn\s+\w+\s+5\s*;", partes)
    assert re.search(r"proxy_read_timeout\s+90s\s*;", partes)
    assert "proxy_pass" in painel and "proxy_pass" in partes


def test_app_instalado_e_na_imagem():
    """Sítios cadastráveis (design: app `dinotour`)."""
    from django.conf import settings

    assert "dinotour" in settings.INSTALLED_APPS
    assert "COPY dinotour dinotour" in (RAIZ / "Dockerfile").read_text().splitlines()
    assert "!dinotour" in (RAIZ / ".dockerignore").read_text().splitlines()


# Coordenadas ocultas.


@pytest.fixture
def lugar(midia):
    """Sítio com mídias, o local ligado a ele e um roteiro que passa pelo local."""
    sitio = criar_sitio("Passagem das Pedras")
    video = criar_video(sitio, "Volta pelo leito")
    com_local = versao_pronta(midia, video, "8k", tem_local=True)
    sem_local = versao_pronta(midia, video, "4k")
    foto = foto_do_sitio(midia, sitio)
    local = criar_local("Passagem", sitio=sitio)
    vinculo = novo_guia("Maria Guia")[1]
    roteiro = criar_roteiro(vinculo, [local, local])
    return sitio, local, roteiro, com_local, sem_local, foto


def publicas(sitio, local, roteiro):
    return [
        "/",
        DINOTOUR,
        pagina_do_sitio(sitio),
        "/turismo/",
        pagina_do_local(local),
        "/turismo/roteiros/",
        f"/turismo/roteiros/{roteiro.slug}/",
        "/turismo/guias/",
    ]


def conferir_visibilidade(lugar, ocultas):
    sitio, local, roteiro, com_local, sem_local, foto = lugar
    for endereco in publicas(sitio, local, roteiro):
        resposta = ler(endereco)
        if ocultas:
            fonte = resposta.content.decode()
            assert not VAZAMENTO.search(fonte), endereco
            assert "google.com/maps" not in fonte, endereco
    for endereco in (pagina_do_sitio(sitio), pagina_do_local(local)):
        resposta = ler(endereco)
        fonte = resposta.content.decode()
        assert bool(VAZAMENTO.search(texto_visivel(resposta))) is not ocultas
        assert ("google.com/maps/dir/" in fonte) is not ocultas, endereco
        assert "no-cache" in resposta["Cache-Control"], endereco

    pagina = ler(pagina_do_sitio(sitio)).content.decode()
    assert (url_da_versao(com_local) in pagina) is not ocultas
    assert url_da_versao(sem_local) in pagina
    assert url_da_foto(foto) in pagina
    status = Client().get(url_da_versao(com_local)).status_code
    assert status == (404 if ocultas else 200)
    assert Client().get(url_da_versao(sem_local)).status_code == 200
    assert Client().get(url_da_foto(foto)).status_code == 200


def test_coordenadas_a_mostra(lugar):
    """Opção de ocultar, "Cadastro novo": coordenadas, rota e todas as versões."""
    conferir_visibilidade(lugar, ocultas=False)


@pytest.mark.parametrize("onde", ["sitio", "local"])
def test_coordenadas_ocultas_nas_duas_paginas(lugar, onde):
    """Opção de ocultar, "Coordenadas ocultas": vale para o sítio e o local."""
    sitio, local = lugar[:2]
    escolhido = sitio if onde == "sitio" else local
    # A mudança vale no pedido seguinte, e o vídeo volta quando é desligada.
    conferir_visibilidade(lugar, ocultas=False)
    type(escolhido).objects.filter(pk=escolhido.pk).update(ocultar_coordenadas=True)
    conferir_visibilidade(lugar, ocultas=True)
    type(escolhido).objects.filter(pk=escolhido.pk).update(ocultar_coordenadas=False)
    conferir_visibilidade(lugar, ocultas=False)


def test_qualquer_local_ligado_esconde_o_sitio(lugar):
    """Opção de ocultar (design: algum local ligado as ocultar)."""
    sitio = lugar[0]
    criar_local("Mirante", sitio=sitio, ocultar_coordenadas=True)
    resposta = ler(pagina_do_sitio(sitio))
    assert not VAZAMENTO.search(resposta.content.decode())
    assert "google.com/maps" not in resposta.content.decode()
    assert Client().get(url_da_versao(lugar[3])).status_code == 404


def test_um_local_esconde_tambem_os_outros_do_mesmo_sitio(lugar):
    """Opção de ocultar (design: inclusive por causa de outro local)."""
    outro = criar_local("Mirante", sitio=lugar[0])
    conferir_visibilidade(lugar, ocultas=False)
    type(outro).objects.filter(pk=outro.pk).update(ocultar_coordenadas=True)
    conferir_visibilidade(lugar, ocultas=True)


def test_local_sem_ligacao_nao_esconde(lugar):
    """Opção de ocultar: só conta o local ligado ao sítio."""
    criar_local("Sem ligação", ocultar_coordenadas=True)
    criar_local("De outro sítio", sitio=criar_sitio("Outro"), ocultar_coordenadas=True)
    pagina = ler(pagina_do_sitio(lugar[0]))
    assert VAZAMENTO.search(texto_visivel(pagina))
    assert Client().get(url_da_versao(lugar[3])).status_code == 200


def test_video_so_com_versao_que_traz_localizacao(midia):
    """Coordenadas ocultas, "inclusive dentro de um vídeo"."""
    sitio = criar_sitio(ocultar_coordenadas=True)
    versao = versao_pronta(midia, criar_video(sitio), tem_local=True)
    pagina = ler(pagina_do_sitio(sitio))
    assert url_da_versao(versao) not in pagina.content.decode()
    assert "Abrir em 360" not in texto_visivel(pagina)
    assert Client().get(url_da_versao(versao)).status_code == 404
    assert Client().head(url_da_versao(versao)).status_code == 404


def test_envio_com_localizacao_marca_a_versao(midia, disco):
    """Coordenadas ocultas (design: `tem_local` vem do arquivo enviado)."""
    from conftest import caixa

    sitio = criar_sitio(ocultar_coordenadas=True)
    video = criar_video(sitio)
    xyz = caixa(b"\xa9xyz", b"\x00\x12\x15\xc7+00.0000+000.0000/")
    conteudo = montar_mp4(no_moov=(caixa("udta", xyz),))
    assert enviar_video(entrar("adm_dinotour"), video, conteudo).json()["pronto"]
    from dinotour.models import Versao

    versao = Versao.objects.get()
    assert versao.tem_local is True
    assert Client().get(url_da_versao(versao)).status_code == 404


def test_painel_do_roteiro_nao_vaza(lugar):
    """Opção de ocultar: o formulário do guia não leva coordenadas."""
    sitio = lugar[0]
    type(sitio).objects.filter(pk=sitio.pk).update(ocultar_coordenadas=True)
    guia = Client()
    guia.force_login(novo_guia(quem="artesao_guia")[0])
    fonte = ler("/painel/roteiros/novo/", guia).content.decode()
    assert not VAZAMENTO.search(fonte)


# Ligação com o turismo.


def dados_do_local(**campos):
    return {
        "nome": "Passagem das Pedras",
        "tipo": "sitio",
        "descricao": "",
        "coordenadas": COORDENADAS,
    } | campos


def salvar_local(client, local=None, **campos):
    endereco = f"{LOCAIS}{local.pk}/" if local else NOVO_LOCAL
    with efetivando():
        return client.post(endereco, dados_do_local(**campos))


def test_local_com_link():
    """Link opcional para o Dinotour, "Com link": acesso ao passeio 360."""
    from turismo.models import Local

    sitio = criar_sitio()
    adm = entrar("adm_turismo")
    assert salvar_local(adm, sitio=sitio.pk).status_code == 302

    local = Local.objects.get()

    assert local.sitio_id == sitio.pk
    pagina = ler(pagina_do_local(local))
    assert "Passeio 360" in texto_visivel(pagina)
    assert f'href="{pagina_do_sitio(sitio)}"' in pagina.content.decode()
    campos = formulario_com(adm.get(f"{LOCAIS}{local.pk}/"), "coordenadas")["campos"]
    assert campos["sitio"] == str(sitio.pk)


def test_local_sem_link():
    """Link opcional para o Dinotour, "Sem link": página normal, sem o 360."""
    from turismo.models import Local

    sitio = criar_sitio()
    assert salvar_local(entrar("adm_turismo"), sitio="").status_code == 302
    local = Local.objects.get()
    assert local.sitio is None
    pagina = ler(pagina_do_local(local))
    assert "Passagem das Pedras" in texto_visivel(pagina)
    assert "Passeio 360" not in texto_visivel(pagina)
    assert pagina_do_sitio(sitio) not in pagina.content.decode()


@pytest.mark.parametrize("tipo", ["restaurante", "ponto"])
def test_local_que_nao_e_sitio(tipo):
    """Link opcional para o Dinotour, "Local que não é sítio": recusado."""
    from turismo.models import Local

    sitio, adm = criar_sitio(), entrar("adm_turismo")
    resposta = salvar_local(adm, tipo=tipo, sitio=sitio.pk)
    assert resposta.status_code == 200 and tem_erro(resposta)
    assert not Local.objects.exists()

    # Mudar o tipo de um local já ligado dá no mesmo; sem a ligação, pode.
    local = criar_local("Passagem das Pedras", descricao="", sitio=sitio)
    resposta = salvar_local(adm, local, tipo=tipo, sitio=sitio.pk)
    assert resposta.status_code == 200 and tem_erro(resposta)
    local.refresh_from_db()
    assert (local.tipo, local.sitio) == ("sitio", sitio)
    assert salvar_local(adm, local, tipo=tipo, sitio="").status_code == 302


def test_banco_recusa_ligacao_de_outro_tipo():
    """Link opcional (design: o banco tem a mesma regra)."""
    sitio = criar_sitio()
    with pytest.raises(IntegrityError), transaction.atomic():
        criar_local("Cantina", tipo="restaurante", sitio=sitio)


def test_dois_locais_no_mesmo_sitio():
    """Link opcional (design: um sítio pode ter mais de um local)."""
    sitio = criar_sitio()
    for local in (criar_local("A", sitio=sitio), criar_local("B", sitio=sitio)):
        assert pagina_do_sitio(sitio) in ler(pagina_do_local(local)).text


def test_ligar_e_desligar_vai_para_o_log():
    """Link opcional (design: entra como o campo `sítio do Dinotour`)."""
    sitio = criar_sitio()
    local = criar_local("Passagem das Pedras", descricao="")
    adm = entrar("adm_turismo")
    for valor in (sitio.pk, ""):
        assert salvar_local(adm, local, sitio=valor).status_code == 302
        acao, _, detalhe, secao = itens_do_log()[-1]
        assert (acao, secao) == ("alterou", "turismo")
        assert "sítio do Dinotour" in detalhe
    assert len(itens_do_log()) == 2


@pytest.mark.parametrize("valor", ["999999", "abc"])
def test_sitio_que_nao_existe(valor):
    """Link opcional: sítio inexistente volta com erro e nada é gravado."""
    from turismo.models import Local

    resposta = salvar_local(entrar("adm_turismo"), sitio=valor)
    assert resposta.status_code == 200 and tem_erro(resposta)
    assert not Local.objects.exists()


def test_excluir_o_sitio_deixa_o_local(midia):
    """Link opcional (design: o campo fica vazio se o sítio for excluído)."""
    sitio = criar_sitio()
    local = criar_local(sitio=sitio)
    adm = entrar("adm_dinotour")
    assert no_dinotour(adm, f"{sitio.pk}/excluir/").status_code == 302
    local.refresh_from_db()
    assert local.sitio is None
    assert "Passeio 360" not in texto_visivel(ler(pagina_do_local(local)))


def escondido(item):
    item.refresh_from_db()
    return item.ocultar_coordenadas


@pytest.mark.parametrize("onde", ["sitio", "local"])
def test_excluir_o_sitio_nao_mostra_o_que_estava_escondido(midia, onde):
    """Opção de ocultar (design: desfazer a ligação nunca mostra)."""
    sitio = criar_sitio(ocultar_coordenadas=onde == "sitio")
    local = criar_local("A", sitio=sitio)
    criar_local("B", sitio=sitio, ocultar_coordenadas=onde == "local")
    livre = criar_local("C", sitio=criar_sitio("Outro"))
    no_dinotour(entrar("adm_dinotour"), f"{sitio.pk}/excluir/")

    assert escondido(local) and not escondido(livre)
    assert not VAZAMENTO.search(ler(pagina_do_local(local)).content.decode())
    linhas = [i for i in itens_do_log() if i[1] == "Local A"]
    assert linhas == [("alterou", "Local A", "ocultar coordenadas: sim", "turismo")]


def test_excluir_o_local_que_escondia_o_sitio():
    """Opção de ocultar (design: desfazer a ligação nunca mostra)."""
    sitio = criar_sitio()
    local = criar_local(sitio=sitio, ocultar_coordenadas=True)
    with efetivando():
        entrar("adm_turismo").post(f"{LOCAIS}{local.pk}/excluir/")

    assert escondido(sitio)
    assert not VAZAMENTO.search(ler(pagina_do_sitio(sitio)).content.decode())
    (linha,) = [i for i in itens_do_log() if i[3] == "dinotour"]
    assert (linha[0], linha[2]) == ("alterou", "ocultar coordenadas: sim")


@pytest.mark.parametrize("escondia", ["sitio", "local", "outro_local"])
@pytest.mark.parametrize("troca", [False, True])
def test_tirar_a_ligacao_nao_mostra_o_que_estava_escondido(escondia, troca):
    """Opção de ocultar (design: ao tirar ou trocar a ligação)."""
    sitio = criar_sitio(ocultar_coordenadas=escondia == "sitio")
    local = criar_local(sitio=sitio, ocultar_coordenadas=escondia == "local")
    criar_local("B", sitio=sitio, ocultar_coordenadas=escondia == "outro_local")
    campos = {"ocultar_coordenadas": "on"} if escondia == "local" else {}
    novo = criar_sitio("Outro").pk if troca else ""
    resposta = salvar_local(entrar("adm_turismo"), local, sitio=novo, **campos)

    assert resposta.status_code == 302
    assert escondido(local) and escondido(sitio)


@pytest.mark.parametrize("motivo", ["sitio", "outro_local", "so_ele"])
def test_tirar_a_ligacao_e_desligar_a_opcao_juntos(motivo):
    """Opção de ocultar (design: a única exceção é o local ser o único motivo)."""
    sitio = criar_sitio("Pedras", ocultar_coordenadas=motivo == "sitio")
    local = criar_local("A", sitio=sitio, ocultar_coordenadas=True)
    criar_local("B", sitio=sitio, ocultar_coordenadas=motivo == "outro_local")
    adm = entrar("adm_turismo")
    with efetivando():
        resposta = adm.post(
            f"{LOCAIS}{local.pk}/", dados_do_local(nome="A", sitio=""), follow=True
        )

    assert escondido(local) is (motivo != "so_ele")
    assert escondido(sitio)
    # O aviso cita os cadastros que continuam escondidos por causa disso.
    avisos = texto_visivel(resposta)
    assert "continuam ocultas" in avisos
    if motivo != "sitio":
        assert "Pedras" in avisos


@pytest.mark.parametrize("lado", ["sitio", "local"])
def test_excluir_avisa_o_que_continua_escondido(midia, lado):
    """Opção de ocultar (design: um aviso na tela que cita cada cadastro)."""
    sitio = criar_sitio("Pedras", ocultar_coordenadas=lado == "sitio")
    local = criar_local("Cantinho", sitio=sitio, ocultar_coordenadas=lado == "local")
    if lado == "sitio":
        client, endereco = entrar("adm_dinotour"), f"{PAINEL_DINOTOUR}{sitio.pk}/"
    else:
        client, endereco = entrar("adm_turismo"), f"{LOCAIS}{local.pk}/"
    with efetivando():
        resposta = client.post(f"{endereco}excluir/", follow=True)
    avisos = texto_visivel(resposta)
    assert "continuam ocultas" in avisos
    assert ("Cantinho" if lado == "sitio" else "Pedras") in avisos


def test_tirar_a_ligacao_com_tudo_a_mostra():
    """Opção de ocultar: sem nada escondido, a opção não é ligada."""
    sitio = criar_sitio()
    local = criar_local(sitio=sitio)
    salvar_local(entrar("adm_turismo"), local, sitio="")
    assert not escondido(local) and not escondido(sitio)


def test_painel_do_dinotour_exige_login_na_lista():
    """Sítios cadastráveis: o painel não é página pública."""
    assert Client().get(PAINEL_DINOTOUR).status_code == 302
