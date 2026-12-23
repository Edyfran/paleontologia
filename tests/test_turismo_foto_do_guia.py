"""Mudança add-foto-guia, issue #62: a foto do guia.

Requisitos "Foto do guia", "Aprovação da foto do guia" e "Foto do guia enviada
com segurança", e as regras do design. Só imagens geradas.
"""

import io
import os
import re
import time
import uuid
from pathlib import Path

import pytest
from conftest import (
    RAIZ,
    VARIAS_CONEXOES,
    arquivo_enviado,
    arquivos_no_disco,
    bytes_de_imagem,
    caminho_do_redirecionamento,
    consertar_o_log,
    criar_local,
    criar_roteiro,
    efetivando,
    itens_do_log,
    novo_guia,
    perfil_de,
    personagem,
    quebrar_o_log,
    tem_erro,
    vinculo_de,
)
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

GUIAS = "/turismo/guias/"
FILA = "/painel/aprovacoes/"
NOME = "Maria Guia"


def tela(vinculo):
    return f"/painel/perfil/{vinculo.pk}/"


def do_painel(foto):
    return f"/painel/perfil/fotos/{foto}.jpg"


def publica(foto):
    return f"/turismo/guias/fotos/{foto}.jpg"


def enviar(client, vinculo, foto=None, remover=False, **campos):
    """POST de "Meu perfil de guia". `foto` são os bytes, ou True para uma qualquer."""
    dados = {"nome_publico": NOME, "apresentacao": "Conduz visitas."} | campos
    if foto is not None:
        dados["foto"] = arquivo_enviado(None if foto is True else foto)
    if remover:
        dados["remover_foto"] = "on"
    with efetivando():
        return client.post(tela(vinculo), dados)


def pendente(vinculo):
    from aprovacao.models import Envio

    return Envio.pendentes.do_alvo(perfil_de(vinculo)).get()


def decidir(vinculo, acao="aprovar"):
    from aprovacao import servicos

    with efetivando():
        getattr(servicos, acao)(pendente(vinculo), personagem("portal"))


def enviar_foto(client, vinculo, **opcoes):
    """Envia uma foto nova e devolve o id que ficou esperando aprovação."""
    resposta = enviar(client, vinculo, foto=opcoes.pop("foto", True), **opcoes)
    assert resposta.status_code == 302, resposta.status_code
    return pendente(vinculo).dados["foto"]


def com_foto(client, vinculo):
    foto = enviar_foto(client, vinculo)
    decidir(vinculo)
    return foto


def fotos():
    from contas.models import FotoDePerfil

    return {str(f.pk): Path(f.arquivo.path) for f in FotoDePerfil.objects.all()}


def conferir_fotos(midia, *ids):
    """No banco e no disco estão exatamente estas fotos."""
    no_banco = fotos()
    assert set(no_banco) == set(ids)
    assert arquivos_no_disco(midia) == set(no_banco.values())


def tirar_o_papel(vinculo):
    adm = Client()
    adm.force_login(personagem("adm_turismo"))
    with efetivando():
        assert adm.post(f"/painel/vinculos/{vinculo.pk}/remover/").status_code == 302


def ler(endereco, client=None):
    resposta = (client or Client()).get(endereco)
    assert resposta.status_code == 200, (endereco, resposta.status_code)
    if resposta.streaming:
        return b"".join(resposta.streaming_content)
    return resposta.content


def pagina(endereco, client=None):
    return ler(endereco, client).decode()


def imagens(html, prefixo):
    """{src: alt} das imagens da página cujo endereço começa com o prefixo."""
    achadas = {}
    for tag in re.findall(r"<img\b[^>]*>", html):
        atributos = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        if atributos.get("src", "").startswith(prefixo):
            achadas[atributos["src"]] = atributos.get("alt")
    return achadas


def no_site(roteiro):
    """As fotos de guia na lista de guias e na página do roteiro."""
    return [
        imagens(pagina(endereco), "/turismo/guias/fotos/")
        for endereco in (GUIAS, f"/turismo/roteiros/{roteiro.slug}/")
    ]


@pytest.fixture
def guia(client):
    """Guia com perfil aprovado, sem foto, já dentro do painel."""
    usuario, vinculo = novo_guia(NOME)
    client.force_login(usuario)
    return usuario, vinculo


@pytest.fixture
def roteiro(guia):
    local = criar_local()
    return criar_roteiro(guia[1], [local, local])


# Requisito "Foto do guia".


def test_foto_aprovada(client, guia, roteiro):
    """Foto do guia, "Foto aprovada": na lista e no roteiro, em cima do nome."""
    vinculo = guia[1]
    foto = com_foto(client, vinculo)

    assert perfil_de(vinculo).foto == foto
    assert no_site(roteiro) == [{publica(foto): f"Foto de {NOME}"}] * 2
    for endereco in (GUIAS, f"/turismo/roteiros/{roteiro.slug}/"):
        html = pagina(endereco)
        assert html.index(publica(foto)) < html.index(f">{NOME}<"), endereco
    assert ler(publica(foto)) == fotos()[foto].read_bytes()


def test_guia_sem_foto(client, guia, roteiro):
    """Foto do guia, "Guia sem foto": aparece no site, sem a foto."""
    resposta = enviar(client, guia[1], apresentacao="Sem retrato.")
    assert resposta.status_code == 302
    assert "foto" not in pendente(guia[1]).dados
    decidir(guia[1])

    assert no_site(roteiro) == [{}, {}]
    assert NOME in pagina(GUIAS)
    assert NOME in pagina(f"/turismo/roteiros/{roteiro.slug}/")
    assert not fotos()


@pytest.mark.parametrize(
    "envio, fica",
    [
        ({"foto": True}, "nova"),
        ({"remover": True}, None),
        ({"foto": True, "remover": True}, "nova"),
    ],
    ids=["trocar", "remover", "os dois"],
)
def test_trocar_ou_remover(client, midia, guia, roteiro, envio, fica):
    """Foto do guia, "Trocar ou remover" (design: com os dois, vale o arquivo)."""
    vinculo = guia[1]
    antiga = com_foto(client, vinculo)

    assert enviar(client, vinculo, **envio).status_code == 302
    nova = pendente(vinculo).dados["foto"]
    assert nova != antiga and bool(nova) == bool(fica)
    decidir(vinculo)

    assert perfil_de(vinculo).foto == nova
    esperado = {publica(nova): f"Foto de {NOME}"} if nova else {}
    assert no_site(roteiro) == [esperado] * 2
    assert Client().get(publica(antiga)).status_code == 404
    conferir_fotos(midia, *([nova] if nova else []))


def test_mudar_so_o_texto(client, midia, guia, roteiro):
    """Foto do guia, "Mudar só o texto": o envio traz a foto atual."""
    vinculo = guia[1]
    foto = com_foto(client, vinculo)

    enviar(client, vinculo, apresentacao="Outro texto.")
    assert pendente(vinculo).dados["foto"] == foto
    decidir(vinculo)

    assert perfil_de(vinculo).foto == foto
    assert list(no_site(roteiro)[0]) == [publica(foto)]
    conferir_fotos(midia, foto)


def test_reenvio_so_de_texto_mantem_a_foto_pendente(client, midia, guia):
    """Foto do guia, "Mudar só o texto" (design: sem nenhum campo, ela continua)."""
    vinculo = guia[1]
    nova = enviar_foto(client, vinculo)

    enviar(client, vinculo, apresentacao="Outro texto.")

    assert pendente(vinculo).dados["foto"] == nova
    conferir_fotos(midia, nova)


def test_reenvio_apaga_a_pendente_substituida(client, midia, guia):
    """Foto do guia (design: foto fora do aprovado e do pendente é apagada)."""
    vinculo = guia[1]
    aprovada = com_foto(client, vinculo)
    primeira = enviar_foto(client, vinculo)
    conferir_fotos(midia, aprovada, primeira)

    segunda = enviar_foto(client, vinculo)

    conferir_fotos(midia, aprovada, segunda)


def test_tela_do_perfil(client, guia):
    """Foto do guia (design: campos do formulário e um cartão para cada foto)."""
    vinculo = guia[1]
    html = pagina(tela(vinculo), client)
    assert 'name="foto"' in html and 'type="file"' in html
    assert 'enctype="multipart/form-data"' in html
    assert 'name="remover_foto"' not in html

    aprovada = com_foto(client, vinculo)
    nova = enviar_foto(client, vinculo)

    html = pagina(tela(vinculo), client)
    assert 'name="remover_foto"' in html
    achadas = imagens(html, "/painel/perfil/fotos/")
    assert set(achadas) == {do_painel(aprovada), do_painel(nova)}


# Requisito "Aprovação da foto do guia".


@pytest.mark.parametrize("tem_anterior", [False, True], ids=["primeira", "troca"])
def test_foto_esperando_aprovacao(client, guia, roteiro, tem_anterior):
    """Aprovação da foto do guia, "Foto esperando aprovação"."""
    vinculo = guia[1]
    anterior = com_foto(client, vinculo) if tem_anterior else ""

    nova = enviar_foto(client, vinculo)

    assert perfil_de(vinculo).foto == anterior
    for achadas in no_site(roteiro):
        assert list(achadas) == ([publica(anterior)] if anterior else [])
    assert Client().get(publica(nova)).status_code == 404
    assert client.get(publica(nova)).status_code == 404


def test_quem_aprova_ve_as_duas_fotos(client, guia):
    """Aprovação da foto do guia, "Quem aprova vê a foto"."""
    vinculo = guia[1]
    aprovada = com_foto(client, vinculo)
    nova = enviar_foto(client, vinculo)
    adm = Client()
    adm.force_login(personagem("adm_turismo"))

    html = pagina(FILA, adm)

    achadas = imagens(html, "/painel/perfil/fotos/")
    assert set(achadas) == {do_painel(aprovada), do_painel(nova)}
    assert html.index(do_painel(aprovada)) < html.index(do_painel(nova))
    for foto in (aprovada, nova):
        assert ler(do_painel(foto), adm) == fotos()[foto].read_bytes()


@pytest.mark.parametrize("tem_anterior", [False, True], ids=["primeira", "troca"])
def test_foto_recusada(client, midia, guia, roteiro, tem_anterior):
    """Aprovação da foto do guia, "Foto recusada": o arquivo recusado sai."""
    vinculo = guia[1]
    anterior = com_foto(client, vinculo) if tem_anterior else ""
    antes = no_site(roteiro)
    enviar_foto(client, vinculo)

    decidir(vinculo, "recusar")

    assert perfil_de(vinculo).foto == anterior
    assert no_site(roteiro) == antes
    conferir_fotos(midia, *([anterior] if anterior else []))


@pytest.mark.parametrize("qual", ["aprovada", "pendente"])
@pytest.mark.parametrize(
    "quem, pode",
    [
        ("dono", True),
        ("portal", True),
        ("adm_turismo", True),
        ("guia", False),
        ("artesao", False),
        ("adm_artesaos", False),
        ("adm_dinotour", False),
        ("sem_papel", False),
        (None, False),
    ],
)
def test_quem_ve_a_foto_no_painel(client, guia, qual, quem, pode):
    """Aprovação da foto do guia, "Outra pessoa tenta ver"."""
    usuario, vinculo = guia
    ids = {"aprovada": com_foto(client, vinculo)}
    ids["pendente"] = enviar_foto(client, vinculo)
    outro = Client()
    if quem:
        outro.force_login(usuario if quem == "dono" else personagem(quem))

    resposta = outro.get(do_painel(ids[qual]))

    if pode:
        assert resposta.status_code == 200
        assert resposta["Content-Type"] == "image/jpeg"
        assert resposta["X-Content-Type-Options"] == "nosniff"
        assert b"".join(resposta.streaming_content) == fotos()[ids[qual]].read_bytes()
    elif quem or resposta.status_code == 403:
        assert resposta.status_code == 403
    else:
        assert caminho_do_redirecionamento(resposta) == "/entrar/"


def test_enderecos_da_foto(client, midia, guia):
    """Aprovação da foto do guia (design: só GET, 404, nada em /media/)."""
    foto = com_foto(client, guia[1])
    visitante = Client()

    for metodo in ("post", "put", "patch", "delete"):
        assert getattr(client, metodo)(do_painel(foto)).status_code == 405, metodo
        assert getattr(visitante, metodo)(publica(foto)).status_code == 405, metodo
    assert visitante.head(publica(foto)).status_code == 200
    resposta = visitante.get(publica(foto))
    assert resposta["Content-Type"] == "image/jpeg"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    assert "no-cache" in resposta["Cache-Control"]
    assert client.get(do_painel(uuid.uuid4())).status_code == 404
    assert visitante.get(publica(uuid.uuid4())).status_code == 404
    caminho = fotos()[foto].relative_to(midia).as_posix()
    assert visitante.get(f"/media/{caminho}").status_code == 404


def test_nginx_entrega_a_foto(client, settings, midia, guia):
    """Aprovação da foto do guia (design: sai por `config.comum.entregar`)."""
    foto = com_foto(client, guia[1])
    settings.NGINX_ENTREGA = True

    resposta = Client().get(publica(foto))

    nome = fotos()[foto].relative_to(midia).as_posix()
    assert resposta.status_code == 200
    assert resposta["X-Accel-Redirect"] == f"/_enviados/{nome}"
    assert "no-cache" in resposta["Cache-Control"]
    assert not resposta.streaming and resposta.content == b""


@pytest.mark.parametrize("como", ["conta desativada", "papel tirado"])
def test_guia_fora_do_site(client, midia, guia, como):
    """Aprovação da foto do guia, "Guia fora do site" (design: some com o perfil)."""
    usuario, vinculo = guia
    foto = com_foto(client, vinculo)
    ler(publica(foto))

    if como == "conta desativada":
        usuario.is_active = False
        usuario.save()
    else:
        enviar_foto(client, vinculo)
        tirar_o_papel(vinculo)

    assert Client().get(publica(foto)).status_code == 404
    assert publica(foto) not in pagina(GUIAS)
    if como == "papel tirado":
        conferir_fotos(midia)


# Requisito "Foto do guia enviada com segurança".


def test_localizacao_gravada_na_foto(client, midia, guia):
    """Foto do guia enviada com segurança, "Localização gravada na foto"."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    exif[0x8825] = {1: "S", 2: (6.0, 45.0, 0.0), 3: "W", 4: (38.0, 13.0, 0.0)}
    original = bytes_de_imagem(exif=exif, comment=b"comentario-secreto")

    foto = enviar_foto(client, guia[1], foto=original)

    (caminho,) = arquivos_no_disco(midia)
    assert caminho == fotos()[foto]
    assert caminho.parent == midia / "guias"
    assert caminho.name != "foto.jpg"
    gravado = caminho.read_bytes()
    assert dict(Image.open(io.BytesIO(gravado)).getexif()) == {}
    for trecho in (b"Exif", b"secret"):
        assert trecho not in gravado, trecho


@pytest.mark.parametrize(
    "formato, antes, depois",
    [
        ("JPEG", (2000, 1000), (640, 320)),
        ("PNG", (1000, 3000), (213, 640)),
        ("WEBP", (30, 20), (30, 20)),
    ],
)
def test_formato_e_tamanho(client, guia, formato, antes, depois):
    """Foto do guia enviada com segurança (design: JPEG de até 640 px)."""
    foto = enviar_foto(client, guia[1], foto=bytes_de_imagem(formato, antes))

    with Image.open(fotos()[foto]) as imagem:
        assert imagem.format == "JPEG"
        assert abs(imagem.width - depois[0]) <= 1
        assert abs(imagem.height - depois[1]) <= 1


RECUSADOS = {
    "texto": lambda: b"nao sou imagem",
    "svg": lambda: b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>',
    "gif": lambda: bytes_de_imagem("GIF"),
    "jpeg cortado": lambda: bytes_de_imagem(tamanho=(300, 300))[:400],
    "mais de 10 MB": lambda: bytes_de_imagem() + bytes(10 * 1024 * 1024),
}


@pytest.mark.parametrize("caso", RECUSADOS)
def test_arquivo_que_nao_e_imagem(client, midia, guia, caso):
    """Foto do guia enviada com segurança, "Arquivo que não é imagem"."""
    from aprovacao.models import Envio

    vinculo = guia[1]

    resposta = enviar(client, vinculo, foto=RECUSADOS[caso]())

    assert resposta.status_code == 200
    assert tem_erro(resposta)
    assert resposta.context["form"].errors.get("foto")
    assert not Envio.objects.exists()
    conferir_fotos(midia)


def test_formulario_errado_nao_abre_nem_grava_a_foto(client, midia, guia, monkeypatch):
    """Foto do guia enviada com segurança (design: a imagem só é aberta se o resto
    do formulário estiver certo).
    """
    from aprovacao.models import Envio
    from catalogo import imagens as processamento

    abertas = []
    real = processamento._regravar

    def contar(*args, **kwargs):
        abertas.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(processamento, "_regravar", contar)
    vinculo = guia[1]

    resposta = enviar(client, vinculo, foto=True, nome_publico="")

    assert resposta.status_code == 200 and tem_erro(resposta)
    assert not abertas and not Envio.objects.exists()
    conferir_fotos(midia)

    enviar_foto(client, vinculo)
    assert abertas


def test_perfil_de_artesao(client, midia):
    """Foto do guia enviada com segurança, "Perfil de artesão"."""
    from aprovacao.models import Envio

    usuario = personagem("artesao")
    vinculo = vinculo_de(usuario, "artesaos")
    client.force_login(usuario)
    html = pagina(tela(vinculo), client)
    assert 'name="foto"' not in html and 'name="remover_foto"' not in html

    enviar(client, vinculo, foto=True)
    if Envio.pendentes.exists():
        decidir(vinculo)

    assert perfil_de(vinculo).foto == ""
    conferir_fotos(midia)


def recusado_pelo_servico(usuario, vinculo, foto):
    from aprovacao import servicos
    from aprovacao.models import Envio

    perfil = perfil_de(vinculo)
    antes = list(Envio.objects.values_list("pk", "dados"))
    dados = {"nome_publico": "Outro nome", "apresentacao": "", "foto": foto}
    with pytest.raises(ValidationError), efetivando():
        servicos.enviar(usuario, perfil, vinculo.secao, dados)
    assert list(Envio.objects.values_list("pk", "dados")) == antes


@pytest.mark.parametrize("caso", ["de outro perfil", "inexistente", "abc", "../x"])
def test_servico_recusa_foto_que_nao_e_do_perfil(client, midia, guia, caso):
    """Aprovação da foto do guia (design: id malformado, alheio ou que não existe)."""
    usuario, vinculo = guia
    outro_usuario, outro = novo_guia("Outro Guia")
    cliente_do_outro = Client()
    cliente_do_outro.force_login(outro_usuario)
    alheia = com_foto(cliente_do_outro, outro)
    ids = {"de outro perfil": alheia, "inexistente": str(uuid.uuid4())}

    recusado_pelo_servico(usuario, vinculo, ids.get(caso, caso))

    conferir_fotos(midia, alheia)


def test_servico_recusa_foto_no_perfil_de_artesao(midia):
    """Foto do guia enviada com segurança, "Perfil de artesão": pelo serviço."""
    from contas.models import FotoDePerfil

    usuario = personagem("artesao")
    vinculo = vinculo_de(usuario, "artesaos")
    (midia / "guias").mkdir(parents=True)
    (midia / "guias" / "a.jpg").write_bytes(bytes_de_imagem())
    foto = FotoDePerfil.objects.create(perfil=perfil_de(vinculo), arquivo="guias/a.jpg")

    recusado_pelo_servico(usuario, vinculo, str(foto.pk))


# Arquivos, log, Nginx e consultas.


@VARIAS_CONEXOES
@pytest.mark.parametrize("no_commit", [False, True], ids=["gravacao", "commit"])
@pytest.mark.parametrize("acao", ["enviar", "aprovar", "recusar"])
def test_falha_no_meio_nao_mexe_nos_arquivos(midia, acao, no_commit):
    """Aprovação da foto do guia (design: se falhar, o arquivo gravado também sai,
    e o que está em uso continua).
    """
    client = Client(raise_request_exception=False)
    usuario, vinculo = novo_guia(NOME)
    client.force_login(usuario)
    aprovada = com_foto(client, vinculo)
    nova = enviar_foto(client, vinculo)
    adm = Client(raise_request_exception=False)
    adm.force_login(personagem("adm_turismo"))
    endereco = f"{FILA}{pendente(vinculo).pk}/{acao}/"

    quebrar_o_log(no_commit)
    try:
        if acao == "enviar":
            resposta = enviar(client, vinculo, foto=True)
        else:
            with efetivando():
                resposta = adm.post(endereco)
    finally:
        consertar_o_log()

    assert resposta.status_code == 500
    assert pendente(vinculo).dados["foto"] == nova
    assert perfil_de(vinculo).foto == aprovada
    conferir_fotos(midia, aprovada, nova)


def test_apagar_arquivos_sobrando(client, midia, guia):
    """Aprovação da foto do guia (design: o comando cuida de `media/guias/`)."""
    vinculo = guia[1]
    com_foto(client, vinculo)
    enviar_foto(client, vinculo)
    em_uso = set(fotos().values())
    sobra, recente = (midia / "guias" / f"{n}.jpg" for n in ("sobra", "recente"))
    for caminho in (sobra, recente):
        caminho.write_bytes(bytes_de_imagem())
    ontem = time.time() - 25 * 3600
    for caminho in (sobra, *em_uso):
        os.utime(caminho, (ontem, ontem))

    call_command("apagar_arquivos_sobrando")

    assert arquivos_no_disco(midia) == em_uso | {recente}


def test_log_cita_a_foto_sem_o_id(client, guia):
    """Aprovação da foto do guia (design: o log cita "foto" entre o que muda)."""
    vinculo = guia[1]
    antes = len(itens_do_log())

    foto = enviar_foto(client, vinculo)
    decidir(vinculo)

    itens = itens_do_log(antes)
    assert [i[0] for i in itens] == ["enviou", "aprovou"]
    for _, item, detalhe, secao in itens:
        assert "foto" in detalhe.split(", ") and secao == "turismo"
        assert foto not in item + detalhe

    antes = len(itens_do_log())
    enviar(client, vinculo, apresentacao="Outro texto.")
    assert "foto" not in itens_do_log(antes)[0][2]


def test_consultas_da_lista_de_guias_nao_crescem():
    """Foto do guia, "Foto aprovada": as consultas não dependem da quantidade."""
    from contas.models import FotoDePerfil

    def semear(quantos):
        for _ in range(quantos):
            perfil = perfil_de(novo_guia("Condutor")[1])
            foto = FotoDePerfil.objects.create(perfil=perfil, arquivo="guias/a.jpg")
            perfil_de(perfil.vinculo, foto=str(foto.pk))

    def consultas(quantos):
        with CaptureQueriesContext(connection) as capturadas:
            html = pagina(GUIAS)
        assert len(imagens(html, "/turismo/guias/fotos/")) == quantos
        return len(capturadas)

    semear(2)
    antes = consultas(2)
    semear(6)
    assert consultas(8) == antes


def locais_do_nginx():
    texto = (RAIZ / "docker" / "nginx.conf").read_text(encoding="utf-8")
    padrao = r'location\s+((?:"[^"]*"|[^{"])+?)\s*\{([^{}]*)\}'
    return dict(re.findall(padrao, re.sub(r"(?m)#.*", "", texto)))


def bloco_que_atende(caminho):
    """O `location` que o Nginx escolheria: regex, senão o prefixo mais longo."""
    blocos = locais_do_nginx()
    for chave, bloco in blocos.items():
        partes = chave.split(None, 1)
        if partes[0] in ("~", "~*") and re.search(partes[1].strip('"'), caminho):
            return bloco
    prefixos = [c for c in blocos if caminho.startswith(c.removeprefix("^~ "))]
    return blocos[max(prefixos, key=lambda c: len(c.removeprefix("^~ ")))]


def test_nginx_entrega_a_pasta_so_por_dentro():
    """Aprovação da foto do guia (design: `/_enviados/guias/` interno)."""
    bloco = locais_do_nginx()["/_enviados/guias/"]
    assert "internal;" in bloco
    assert "alias /vol/enviados/guias/;" in bloco
    assert "nosniff" in bloco


def test_nginx_limita_o_envio_e_nao_a_foto_vista():
    """Foto do guia enviada com segurança (design: 11 MB e os limites do portfólio;
    as fotos vistas no painel não contam).
    """
    envio = bloco_que_atende("/painel/perfil/7/")
    portfolio = locais_do_nginx()["/painel/portfolio/"]
    assert re.search(r"client_max_body_size\s+11[mM]\s*;", envio)
    assert "proxy_pass" in envio
    for regra in ("limit_req", "limit_req_status", "limit_conn", "limit_conn_status"):
        padrao = rf"\b{regra}\s+[^;]+;"
        assert re.findall(padrao, envio) == re.findall(padrao, portfolio), regra

    vista = bloco_que_atende(do_painel(uuid.uuid4()))
    assert "proxy_pass" in vista
    assert not re.search(r"\blimit_(req|conn)\b", vista)
