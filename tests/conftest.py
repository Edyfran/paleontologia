"""Preparação comum dos testes.

O banco vem das variáveis POSTGRES_* do ambiente (máquina local ou GitHub
Actions). Nenhuma senha ou chave fica escrita aqui.
"""

import html
import importlib
import importlib.util
import io
import itertools
import os
import re
import secrets
import socket
import subprocess
import sys
import time
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from django.utils.text import slugify

RAIZ = Path(__file__).resolve().parent.parent

# A chave dos testes é sorteada a cada execução, se o ambiente não trouxer uma.
os.environ.setdefault("DJANGO_SECRET_KEY", secrets.token_urlsafe(50))
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,testserver")
os.environ.setdefault("DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost")


def _ambiente(sem=(), **troca):
    """Ambiente controlado para um processo novo do portal."""
    ambiente = {
        chave: os.environ[chave]
        for chave in ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT")
        if chave in os.environ
    }
    ambiente.update(
        {
            chave: valor
            for chave, valor in os.environ.items()
            if chave.startswith(("POSTGRES_", "DJANGO_"))
        }
    )
    ambiente["DJANGO_SETTINGS_MODULE"] = "config.settings"
    ambiente["DJANGO_ALLOWED_HOSTS"] = "localhost,testserver"
    ambiente.pop("DJANGO_DEBUG", None)
    ambiente.update(troca)
    for chave in sem:
        ambiente.pop(chave, None)
    return ambiente


@pytest.fixture
def iniciar_portal():
    """Inicia o Django em um processo novo e roda o código dado depois disso."""

    def rodar(codigo="", sem=(), **troca):
        return subprocess.run(
            [sys.executable, "-c", "import django\ndjango.setup()\n" + codigo],
            check=False,
            cwd=RAIZ,
            env=_ambiente(sem=sem, **troca),
            capture_output=True,
            text=True,
            timeout=60,
        )

    return rodar


@pytest.fixture
def porta_fechada():
    """Porta local em que nada escuta (reservada e sem listen durante o teste)."""
    with socket.socket() as reserva:
        reserva.bind(("127.0.0.1", 0))
        yield str(reserva.getsockname()[1])


@pytest.fixture(autouse=True)
def pedidos_de_pdf(monkeypatch):
    """Nenhum teste inicia o processo real que gera os PDFs: ele abriria o banco
    errado. Devolve a lista das vezes em que o portal o teria iniciado.
    """
    pedidos = []
    if importlib.util.find_spec("catalogo.pdf"):
        pdf = importlib.import_module("catalogo.pdf")
        monkeypatch.setattr(
            pdf, "iniciar_processo", lambda *a, **k: pedidos.append((a, k))
        )
    return pedidos


# Apoio aos testes de login, papéis e aprovação. Os módulos do código novo são
# importados dentro das funções, para os testes da base rodarem sem eles.

SECOES = (
    "artesaos",
    "turismo",
    "dinotour",
    "reflorestamento",
    "educacao",
    "biblioteca-3d",
)


def senha_nova():
    return secrets.token_urlsafe(18)


def secao(slug):
    from contas.models import Secao

    return Secao.objects.get(slug=slug)


def vincular(usuario, papel, slug):
    from contas.models import Vinculo

    return Vinculo.objects.create(usuario=usuario, papel=papel, secao=secao(slug))


def criar_pessoa(nome, *vinculos, senha=None, portal=False, **campos):
    """Cria um usuário e os vínculos dados como pares (papel, slug da seção)."""
    from django.contrib.auth import get_user_model

    criar = get_user_model().objects.create_user
    usuario = criar(
        username=f"{nome}-{secrets.token_hex(4)}",
        password=senha or senha_nova(),
        is_superuser=portal,
        **campos,
    )
    for papel, slug in vinculos:
        vincular(usuario, papel, slug)
    return usuario


# Nome do personagem -> (vínculos, outros campos).
PERSONAGENS = {
    "portal": ((), {"portal": True}),
    "artesao": ((("artesao", "artesaos"),), {}),
    "outro_artesao": ((("artesao", "artesaos"),), {}),
    "guia": ((("guia", "turismo"),), {}),
    "artesao_guia": ((("artesao", "artesaos"), ("guia", "turismo")), {}),
    "sem_papel": ((), {}),
    "com_modelos_3d": ((), {"pode_modelos_3d": True}),
    "com_infografico": ((), {"pode_infografico": True}),
    **{f"adm_{slug}": ((("administrador", slug),), {}) for slug in SECOES},
}


def personagem(nome, **extra):
    vinculos, campos = PERSONAGENS[nome]
    return criar_pessoa(nome, *vinculos, **campos, **extra)


def vinculo_de(usuario, slug, **filtros):
    from contas.models import Vinculo

    return Vinculo.objects.get(usuario=usuario, secao__slug=slug, **filtros)


def perfil_de(vinculo, **valores):
    """Perfil do vínculo (criado aqui, se o portal ainda não o tiver criado)."""
    from contas.models import Perfil

    perfil, _ = Perfil.objects.get_or_create(vinculo=vinculo)
    if valores:
        Perfil.objects.filter(pk=perfil.pk).update(**valores)
        perfil.refresh_from_db()
    return perfil


def perfil_publicado(vinculo):
    """O que está aprovado no perfil: (nome_publico, apresentacao)."""
    from contas.models import Perfil

    perfil = Perfil.objects.filter(vinculo=vinculo).first()
    return (perfil.nome_publico, perfil.apresentacao) if perfil else ("", "")


ANTES = {"nome_publico": "Nome aprovado", "apresentacao": "Texto aprovado"}
DEPOIS = {"nome_publico": "Nome proposto", "apresentacao": "Texto proposto"}


def enviar_perfil(usuario, slug="artesaos", dados=None):
    """Envio pendente do perfil, sobre um perfil que já tem dados aprovados."""
    from aprovacao import servicos

    vinculo = vinculo_de(usuario, slug, papel__in=("artesao", "guia"))
    perfil = perfil_de(vinculo, **ANTES)
    return servicos.enviar(usuario, perfil, vinculo.secao, dict(dados or DEPOIS))


def retrato():
    """Tudo o que o painel pode alterar, para conferir que nada mudou."""
    from django.apps import apps
    from django.contrib.auth import get_user_model

    Perfil, Vinculo = (apps.get_model("contas", n) for n in ("Perfil", "Vinculo"))
    Envio = apps.get_model("aprovacao", "Envio")

    def linhas(modelo, *sem):
        campos = [c.attname for c in modelo._meta.fields if c.attname not in sem]
        return list(modelo.objects.order_by("pk").values_list(*campos))

    return {
        "usuarios": linhas(get_user_model(), "last_login"),
        "vinculos": linhas(Vinculo),
        "perfis": linhas(Perfil),
        "envios": linhas(Envio),
    }


def caminho_do_redirecionamento(resposta):
    assert resposta.status_code == 302, resposta.status_code
    return urlsplit(resposta["Location"]).path


def pede_login(resposta, endereco):
    """Confere o redirecionamento para /entrar/?next=<endereço>."""
    assert caminho_do_redirecionamento(resposta) == "/entrar/"
    destino = parse_qs(urlsplit(resposta["Location"]).query)
    assert destino.get("next") == [endereco]


@pytest.fixture
def senhas_rapidas(settings):
    """Só para os testes não gastarem tempo calculando senha."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


# Apoio aos testes com várias conexões. Eles esvaziam o banco no fim, inclusive as
# seções criadas por migração: `serialized_rollback` as devolve a cada um deles.

VARIAS_CONEXOES = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def em_paralelo(funcao, argumentos, trabalhadores):
    """Roda a função em várias threads, cada uma com a sua conexão ao banco."""
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    def uma(argumento):
        try:
            return funcao(argumento)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=trabalhadores) as grupo:
        return list(grupo.map(uma, argumentos))


def com_a_linha_presa(alterar, acao):
    """Prende uma linha por outra conexão, inicia a ação e só então grava.

    `alterar` recebe o cursor da outra conexão. A ação precisa esperar a trava e
    conferir o que ficou gravado. Devolve a exceção levantada, ou None.
    """
    import threading

    from django.db import connection, connections

    erros = []

    def rodar():
        try:
            acao()
        except Exception as erro:
            erros.append(erro)
        finally:
            connections.close_all()

    outra = connection.copy()
    linha = threading.Thread(target=rodar)
    try:
        outra.set_autocommit(False)
        with outra.cursor() as cursor:
            alterar(cursor)
        linha.start()
        linha.join(timeout=0.5)
        outra.commit()
        linha.join(timeout=20)
    finally:
        outra.close()
    assert not linha.is_alive(), "a ação não terminou"
    return erros[0] if erros else None


# Apoio aos testes do catálogo (mudança add-catalogo-artesaos). Os envios passam
# pela tela, e `efetivando` roda o que o portal deixou para depois da transação.


@pytest.fixture
def midia(settings, tmp_path):
    """Arquivos enviados em uma pasta temporária, nunca na do projeto."""
    pasta = tmp_path / "media"
    settings.MEDIA_ROOT = pasta
    return pasta


def efetivando():
    from django.test import TestCase

    return TestCase.captureOnCommitCallbacks(execute=True)


def bytes_de_imagem(
    formato="JPEG", tamanho=(12, 8), cor="red", modo="RGB", imagem=None, **opcoes
):
    from PIL import Image

    saida = io.BytesIO()
    (imagem or Image.new(modo, tamanho, cor)).save(saida, formato, **opcoes)
    return saida.getvalue()


def arquivo_enviado(conteudo=None, nome="foto.jpg"):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile(nome, conteudo or bytes_de_imagem())


def categoria(nome="Crochê"):
    from catalogo.models import Categoria

    return Categoria.objects.create(nome=nome, slug=slugify(nome))


def criar_portfolio(vinculo, cat, **valores):
    from catalogo.models import Portfolio

    return Portfolio.objects.create(vinculo=vinculo, categoria=cat, **valores)


def artesao_com_portfolio(client=None, nome="artesao", cat=None):
    usuario = personagem(nome)
    if client:
        client.force_login(usuario)
    vinculo = vinculo_de(usuario, "artesaos", papel="artesao")
    return usuario, criar_portfolio(vinculo, cat or categoria())


def tela_do_portfolio(portfolio):
    return (
        f"/painel/portfolio/{portfolio.vinculo_id}/"
        f"?categoria={portfolio.categoria.slug}"
    )


def enviar_portfolio(client, portfolio, descricao="Peças novas", links="", **campos):
    """POST do formulário. `nova_1` e `foto` viram os campos `-arquivo`."""
    dados = {"descricao": descricao, "links": links}
    for nome, valor in campos.items():
        if nome.startswith("nova_") and len(nome) == 6:
            nome = f"nova-{nome[-1]}-arquivo"
        elif nome == "foto":
            nome = "foto-arquivo"
        dados[nome.replace("_", "-")] = valor
    with efetivando():
        return client.post(tela_do_portfolio(portfolio), dados)


def envio_pendente(portfolio):
    from aprovacao.models import Envio

    return Envio.pendentes.do_alvo(portfolio).get()


def decidir(portfolio, acao="aprovar"):
    from aprovacao import servicos

    quem = criar_pessoa("decisor", portal=True)
    with efetivando():
        getattr(servicos, acao)(envio_pendente(portfolio), quem)
    portfolio.refresh_from_db()


def com_imagens(client, portfolio, quantas=1, aprovar=True):
    """Envia imagens novas pela tela e devolve os ids, na ordem."""
    for inicio in range(0, quantas, 3):
        lugares = range(1, 1 + min(3, quantas - inicio))
        novas = {f"nova_{n}": arquivo_enviado() for n in lugares}
        resposta = enviar_portfolio(client, portfolio, **novas)
        assert resposta.status_code == 302, resposta.status_code
    ids = [item["id"] for item in envio_pendente(portfolio).dados["imagens"]]
    assert len(ids) == quantas
    if aprovar:
        decidir(portfolio)
    return ids


def arquivos_no_banco():
    from catalogo.models import Arquivo

    return {str(a.pk): Path(a.arquivo.path) for a in Arquivo.objects.all()}


def arquivos_no_disco(pasta):
    return {caminho for caminho in Path(pasta).rglob("*") if caminho.is_file()}


def miniaturas_no_banco():
    from catalogo.models import Arquivo

    return {
        Path(a.miniatura.path)
        for a in Arquivo.objects.all()
        if getattr(a, "miniatura", None)
    }


def conferir_arquivos(pasta, ids):
    """No banco e no disco estão exatamente estes arquivos e as miniaturas deles."""
    no_banco = arquivos_no_banco()
    assert set(no_banco) == set(ids)
    assert arquivos_no_disco(pasta) == set(no_banco.values()) | miniaturas_no_banco()


def itens_do_log(antes=0):
    from registro.models import Registro

    return [
        (r.acao, r.item, r.detalhe, r.secao.slug if r.secao else None)
        for r in Registro.objects.select_related("secao").order_by("pk")[antes:]
    ]


def quebrar_o_log(no_commit=False):
    """O banco passa a recusar o log: na gravação ou só no fim da transação.

    Em teste sem transação própria, chame `consertar_o_log` no fim.
    """
    from django.db import connection

    from registro.models import Registro

    tabela = connection.ops.quote_name(Registro._meta.db_table)
    tipo = "CONSTRAINT TRIGGER" if no_commit else "TRIGGER"
    quando = "AFTER" if no_commit else "BEFORE"
    adiar = "DEFERRABLE INITIALLY DEFERRED" if no_commit else ""
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE FUNCTION falha_no_catalogo() RETURNS trigger LANGUAGE plpgsql "
            "AS $$ BEGIN RAISE EXCEPTION 'falha de teste'; END $$"
        )
        cursor.execute(
            f"CREATE {tipo} falha_no_catalogo {quando} INSERT ON {tabela} "
            f"{adiar} FOR EACH ROW EXECUTE FUNCTION falha_no_catalogo()"
        )


def consertar_o_log():
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("DROP FUNCTION IF EXISTS falha_no_catalogo() CASCADE")


def tem_erro(resposta):
    """A página voltou com algum erro à vista (formulário ou mensagem)."""
    pagina = resposta.content.decode()
    marcas = ("aria-invalid", "errorlist", "alert-error", "text-error", "_erro")
    return any(marca in pagina for marca in marcas)


# Apoio aos testes da biblioteca 3D (mudança add-modelos-3d). NumPy e os módulos
# novos são importados dentro das funções.

LIVRE_PARA_MODELOS = ("portal", "adm_biblioteca-3d", "com_modelos_3d")
PAINEL_MODELOS = "/painel/modelos/"
NOVO_MODELO = "/painel/modelos/novo/"
BIBLIOTECA = "/modelos-3d/"


def cubo(dx=10.0, dy=20.0, dz=30.0):
    """Os 12 triângulos de uma caixa, como matriz (12, 3, 3)."""
    import numpy as np

    faces = "0132 4675 0451 2376 0264 1573"
    cantos = np.array(
        [(x * dx, y * dy, z * dz) for x in (0, 1) for y in (0, 1) for z in (0, 1)],
        dtype="<f4",
    )
    indices = []
    for face in faces.split():
        a, b, c, d = map(int, face)
        indices += [(a, b, c), (a, c, d)]
    return cantos[np.array(indices)]


def toro(n, m):
    """Superfície fechada com 2·n·m triângulos, fora da origem."""
    import numpy as np

    u, v = np.meshgrid(
        np.linspace(0, 2 * np.pi, n, endpoint=False),
        np.linspace(0, 2 * np.pi, m, endpoint=False),
        indexing="ij",
    )
    raio = 30 + 10 * np.cos(v)
    pontos = np.stack(
        [100 + raio * np.cos(u), 50 + raio * np.sin(u), 10 * np.sin(v)], axis=-1
    ).astype("<f4")
    i, j = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    a = pontos[i, j]
    b = pontos[(i + 1) % n, j]
    c = pontos[(i + 1) % n, (j + 1) % m]
    d = pontos[i, (j + 1) % m]
    return np.concatenate([np.stack([a, b, c], -2), np.stack([a, c, d], -2)]).reshape(
        -1, 3, 3
    )


def stl_binario(triangulos=None, cabecalho=b"", contagem=None):
    import numpy as np

    triangulos = cubo() if triangulos is None else triangulos
    linhas = np.zeros(
        len(triangulos), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]
    )
    linhas["v"] = triangulos
    total = len(triangulos) if contagem is None else contagem
    return cabecalho.ljust(80, b"\0") + total.to_bytes(4, "little") + linhas.tobytes()


def stl_texto(triangulos=None, nome="peca", fim="\n"):
    linhas = [f"solid {nome}"]
    for triangulo in cubo() if triangulos is None else triangulos:
        linhas += ["  facet normal 0 0 0", "    outer loop"]
        linhas += [f"      vertex {x:e} {y:e} {z:e}" for x, y, z in triangulo]
        linhas += ["    endloop", "  endfacet"]
    linhas.append(f"endsolid {nome}")
    return (fim.join(linhas) + fim).encode()


def ler_stl(dados):
    """(cabeçalho, triângulos) de um STL binário, conferindo o tamanho."""
    import numpy as np

    assert len(dados) >= 84, "menor que o cabeçalho de um STL binário"
    total = int.from_bytes(dados[80:84], "little")
    assert len(dados) == 84 + 50 * total, "a contagem não bate com o tamanho"
    tipo = [("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]
    linhas = np.frombuffer(dados, dtype=tipo, offset=84)
    return dados[:80], linhas["v"]


def dados_do_modelo(**campos):
    return {
        "nome": "Pegada de terópode",
        "descricao": "Réplica de uma pegada.",
        "autor": "Laboratório de exemplo",
        "licenca": "cc-by",
    } | campos


def enviar_modelo(client, modelo=None, arquivo=..., nome_do_arquivo="p.stl", **campos):
    """POST do cadastro (sem `modelo`) ou da edição. `arquivo` são os bytes.

    No cadastro, sem dizer nada vai um cubo; na edição, nenhum arquivo.
    """
    dados = dados_do_modelo(**campos)
    if arquivo is ...:
        arquivo = None if modelo else stl_binario()
    if arquivo is not None:
        # Um `BytesIO`, e não `arquivo_enviado`, para o arquivo vazio ir vazio.
        dados["arquivo"] = io.BytesIO(arquivo)
        dados["arquivo"].name = nome_do_arquivo
    endereco = f"{PAINEL_MODELOS}{modelo.pk}/" if modelo else NOVO_MODELO
    with efetivando():
        return client.post(endereco, dados)


def excluir_modelo(client, modelo):
    with efetivando():
        return client.post(f"{PAINEL_MODELOS}{modelo.pk}/excluir/")


def modelos():
    from modelos3d.models import Modelo

    return Modelo.objects.order_by("pk")


def cadastrar_modelo(client, **campos):
    """Cadastra pela tela, com quem já entrou no `client`, e devolve o modelo."""
    resposta = enviar_modelo(client, **campos)
    assert resposta.status_code == 302, resposta.status_code
    return modelos().last()


def modelo_pronto(pasta, nome="Modelo pronto", **campos):
    """Grava um modelo direto no banco, com os dois arquivos, sem converter."""
    from modelos3d.models import Modelo

    (Path(pasta) / "modelos").mkdir(parents=True, exist_ok=True)
    arquivos = {}
    for campo in ("original", "leve"):
        arquivos[campo] = f"modelos/{secrets.token_hex(16)}.stl"
        (Path(pasta) / arquivos[campo]).write_bytes(stl_binario())
    valores = dados_do_modelo(nome=nome) | {
        "slug": slugify(nome),
        "triangulos": 12,
    }
    return Modelo.objects.create(**(valores | arquivos | campos))


def arquivos_do_modelo(modelo):
    """(original, leve) como caminhos no disco."""
    modelo.refresh_from_db()
    return Path(modelo.original.path), Path(modelo.leve.path)


# Apoio aos testes do turismo (mudança add-turismo). Os modelos novos são
# importados dentro das funções.

LOCAIS = "/painel/locais/"
NOVO_LOCAL = "/painel/locais/novo/"
ROTEIROS = "/painel/roteiros/"
NOVO_ROTEIRO = "/painel/roteiros/novo/"
LATITUDE, LONGITUDE = "-6.759123", "-38.231456"
COORDENADAS = f"{LATITUDE}, {LONGITUDE}"
# Acha as coordenadas mesmo arredondadas ou escritas com vírgula.
VAZAMENTO = re.compile(r"6[.,]7591|38[.,]2314")


def criar_local(nome="Sítio das Pegadas", tipo="sitio", **campos):
    """Grava o local direto no banco."""
    from turismo.models import Local

    valores = {
        "nome": nome,
        "slug": f"{slugify(nome)}-{secrets.token_hex(3)}",
        "tipo": tipo,
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
    }
    return Local.objects.create(**(valores | campos))


def novo_guia(nome_publico=None, apresentacao="Conduz visitas.", quem="guia"):
    """(usuário, vínculo de guia). Com `nome_publico`, o perfil está aprovado."""
    usuario = personagem(quem)
    vinculo = vinculo_de(usuario, "turismo", papel="guia")
    if nome_publico:
        perfil_de(vinculo, nome_publico=nome_publico, apresentacao=apresentacao)
    return usuario, vinculo


def pontos_de(*locais):
    """Os pontos como o portal os grava."""
    return [
        {
            "local": local.pk,
            "km": "0.0" if n == 0 else "1.5",
            "fazer": f"Fazer {n + 1}",
        }
        for n, local in enumerate(locais)
    ]


def criar_roteiro(criador, locais, nome="Roteiro das pegadas", **campos):
    """Roteiro já publicado, gravado direto no banco, com o criador marcado."""
    from turismo.models import GuiaDoRoteiro, Roteiro

    valores = {
        "criador": criador,
        "slug": f"{slugify(nome)}-{secrets.token_hex(3)}",
        "nome": nome,
        "descricao": "Um passeio.",
        "pontos": pontos_de(*locais),
    }
    roteiro = Roteiro.objects.create(**(valores | campos))
    if criador:
        GuiaDoRoteiro.objects.create(roteiro=roteiro, vinculo=criador)
    return roteiro


def linhas_do_formulario(linhas):
    """Cada linha é (local ou "", km, o que fazer)."""
    dados = {}
    for n, (local, km, fazer) in enumerate(linhas, 1):
        dados[f"ponto-{n}-local"] = str(getattr(local, "pk", local))
        dados[f"ponto-{n}-km"] = km
        dados[f"ponto-{n}-fazer"] = fazer
    return dados


def enviar_roteiro(
    client, linhas, roteiro=None, nome="Roteiro das pegadas", descricao="", **extra
):
    """POST do formulário do roteiro (novo, sem `roteiro`)."""
    dados = {"nome": nome, "descricao": descricao} | linhas_do_formulario(linhas)
    endereco = f"{ROTEIROS}{roteiro.pk}/" if roteiro else NOVO_ROTEIRO
    return client.post(endereco, dados | extra)


class _Formularios(HTMLParser):
    """Campos e botões de cada formulário, como o navegador os enviaria."""

    def __init__(self):
        super().__init__()
        self.formularios = []
        self._campo = self._select = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.formularios.append({"campos": {}, "botoes": []})
        if not self.formularios:
            return
        form = self.formularios[-1]
        nome, tipo = a.get("name"), (a.get("type") or "").lower()
        if tag == "button" and (tipo or "submit") == "submit":
            form["botoes"].append((nome, a.get("value")))
        elif tag == "input" and tipo in ("submit", "image"):
            form["botoes"].append((nome, a.get("value")))
        elif tag == "input" and nome:
            if tipo not in ("checkbox", "radio") or "checked" in a:
                form["campos"][nome] = a.get("value") or ""
        elif tag == "textarea":
            self._campo = nome
            form["campos"][nome] = ""
        elif tag == "select":
            self._select = nome
        elif tag == "option" and self._select:
            if "selected" in a or self._select not in form["campos"]:
                form["campos"][self._select] = a.get("value") or ""

    def handle_endtag(self, tag):
        if tag == "textarea":
            self._campo = None
        elif tag == "select":
            self._select = None

    def handle_data(self, data):
        if self._campo:
            self.formularios[-1]["campos"][self._campo] += data


def formulario_com(resposta, campo):
    """O formulário da página que tem o campo dado: {"campos", "botoes"}."""
    assert resposta.status_code == 200, resposta.status_code
    leitor = _Formularios()
    leitor.feed(resposta.content.decode())
    for form in leitor.formularios:
        if campo in form["campos"]:
            return form
    raise AssertionError(f"nenhum formulário com o campo {campo}")


def texto_visivel(resposta):
    """O texto da página, sem marcação, com os espaços juntados."""
    pagina = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", resposta.content.decode())
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", pagina)).split())


# Apoio aos testes das ações (mudança add-acoes, issue #8). Os modelos e módulos
# novos são importados dentro das funções.

PAINEL_ACOES = "/painel/acoes/"
NOVA_ACAO = "/painel/acoes/nova/"
INFOGRAFICO = "/painel/infografico/"
# Rostos no xadrez de 600 x 600: a fração que o portal grava e o miolo em pixels.
ROSTO_A, MIOLO_A = [0.1, 0.1, 0.2, 0.2], (60, 60, 180, 180)
ROSTO_B, MIOLO_B = [0.6, 0.6, 0.2, 0.2], (360, 360, 480, 480)
# Traços de um ponto só, longe dos dois rostos e um do outro.
TRACO_C = {"pontos": [[0.75, 0.25]], "raio": 0.1}
TRACO_D = {"pontos": [[0.25, 0.75]], "raio": 0.1}
MIOLO_C, MIOLO_D = (420, 120, 480, 180), (120, 420, 180, 480)
LONGE = (250, 250, 320, 320)


def xadrez(largura=600, altura=600, lado=16):
    """JPEG em xadrez: um borrão leve não apaga quadrados deste tamanho."""
    import numpy as np
    from PIL import Image

    y, x = np.indices((altura, largura))
    tons = np.where((x // lado + y // lado) % 2, 225, 30).astype("uint8")
    return bytes_de_imagem(imagem=Image.fromarray(tons).convert("RGB"), quality=95)


def tons_de(dados, caixa):
    import numpy as np
    from PIL import Image

    imagem = Image.open(io.BytesIO(dados)).convert("L").crop(caixa)
    return np.asarray(imagem, dtype=float)


def borrada(dados, caixa):
    """A variação dentro da caixa foi destruída (no xadrez, o desvio é ~97)."""
    return tons_de(dados, caixa).std() < 35


def intacta(dados, antes, caixa):
    return abs(tons_de(dados, caixa) - tons_de(antes, caixa)).mean() < 8


def rosto_desenhado():
    """Desenho de 600 x 600 que a detecção acha. Nenhuma foto real."""
    from PIL import Image, ImageDraw, ImageFilter

    imagem = Image.new("RGB", (600, 600), (150, 170, 190))
    d = ImageDraw.Draw(imagem)
    pele, escuro = (224, 180, 150), (60, 40, 30)
    d.ellipse((170, 100, 430, 450), fill=pele)
    d.chord((160, 80, 440, 330), 180, 360, fill=escuro)
    d.ellipse((180, 150, 420, 440), fill=pele)
    for x in (245, 355):
        d.arc((x - 32, 215, x + 32, 250), 200, 340, fill=escuro, width=8)
        d.ellipse((x - 24, 245, x + 24, 272), fill="white")
        d.ellipse((x - 11, 247, x + 11, 270), fill=(40, 30, 20))
    d.polygon([(300, 265), (280, 330), (320, 330)], fill=(200, 150, 120))
    d.ellipse((255, 355, 345, 385), fill=(170, 70, 70))
    d.line((258, 370, 342, 370), fill=(110, 40, 40), width=4)
    return bytes_de_imagem(
        imagem=imagem.filter(ImageFilter.GaussianBlur(2.5)), quality=95
    )


@pytest.fixture
def achados(monkeypatch):
    """Troca a detecção: devolve os rostos que o teste puser nesta lista."""
    from acoes import rostos

    lista = []
    monkeypatch.setattr(rostos, "procurar", lambda jpeg: [list(r) for r in lista])
    return lista


def criar_acao(slug="reflorestamento", titulo="Plantio de mudas", **campos):
    """Grava a ação direto no banco."""
    from acoes.models import Acao

    # O design não diz se `secao` é ligação ou o próprio slug.
    ligacao = Acao._meta.get_field("secao").is_relation
    valores = {
        "secao": secao(slug) if ligacao else slug,
        "titulo": titulo,
        "slug": f"{slugify(titulo)[:40]}-{secrets.token_hex(3)}",
        "relato": "Plantamos mudas na margem.",
        "local": "Margem do Rio do Peixe",
        "data": "2026-03-10",
    }
    return Acao.objects.create(**(valores | campos))


def secao_da_acao(acao):
    return getattr(acao.secao, "slug", acao.secao)


def foto_no_banco(
    pasta, acao, pronta=False, rostos=(), conteudo=None, horas=0, **campos
):
    """Grava a foto e o arquivo direto, sem detecção. `horas` é a idade dela."""
    from datetime import UTC, datetime, timedelta

    from acoes.models import Foto

    subpasta = "acoes" if pronta else "acoes-rascunho"
    (Path(pasta) / subpasta).mkdir(parents=True, exist_ok=True)
    nome = f"{subpasta}/{secrets.token_hex(16)}.jpg"
    (Path(pasta) / nome).write_bytes(conteudo or xadrez())
    valores = {"descricao": "Mudas na margem" if pronta else ""}
    if pronta:
        valores |= {
            "confirmada_por": criar_pessoa("conferiu", portal=True),
            "confirmada_em": datetime.now(UTC),
        }
    foto = Foto.objects.create(
        acao=acao,
        arquivo=nome,
        pronta=pronta,
        rostos=[list(r) for r in rostos],
        **(valores | campos),
    )
    if horas:
        quando = datetime.now(UTC) - timedelta(hours=horas)
        Foto.objects.filter(pk=foto.pk).update(criado_em=quando)
    return foto


def fotos_de(acao):
    from acoes.models import Foto

    return list(Foto.objects.filter(acao=acao).order_by("criado_em"))


def tela_de_borrar(foto):
    return f"{PAINEL_ACOES}fotos/{foto.pk}/"


def foto_publica(foto):
    return f"/acoes/fotos/{foto.pk}.jpg"


def enviar_fotos(client, acao, *conteudos, **opcoes):
    """POST do envio. Cada conteúdo são os bytes de um arquivo."""
    arquivos = [arquivo_enviado(c, f"f{n}.jpg") for n, c in enumerate(conteudos)]
    with efetivando():
        return client.post(
            f"{PAINEL_ACOES}{acao.pk}/fotos/", {"fotos": arquivos}, **opcoes
        )


def confirmar(
    client,
    foto,
    marcados=(),
    tracos=(),
    descricao="Mudas na margem",
    sem_crianca=True,
):
    """POST da tela de borrar. `marcados` são os números dos rostos a borrar."""
    import json

    dados = {f"rosto-{n}": "on" for n in marcados}
    dados["tracos"] = tracos if isinstance(tracos, str) else json.dumps(list(tracos))
    dados["descricao"] = descricao
    if sem_crianca:
        dados["sem_crianca"] = "on"
    with efetivando():
        return client.post(tela_de_borrar(foto), dados)


def no_painel_das_acoes(client, caminho, dados=None):
    """POST em um endereço do painel, rodando o que ficou para depois do commit."""
    with efetivando():
        return client.post(PAINEL_ACOES + caminho, dados or {})


def retrato_das_acoes(pasta):
    """Ações, fotos, números, arquivos e log, para conferir que nada mudou."""
    from acoes.models import Acao, Foto, Numero

    return (
        [list(m.objects.order_by("pk").values()) for m in (Acao, Foto, Numero)],
        {c: c.read_bytes() for c in arquivos_no_disco(pasta)},
        itens_do_log(),
    )


# Apoio aos testes do Dinotour (mudança add-dinotour, issue #10). Os modelos e
# módulos novos são importados dentro das funções. Nenhum vídeo nem foto real:
# o MP4 é montado aqui, caixa por caixa, e as fotos são geradas pelo Pillow.

PAINEL_DINOTOUR = "/painel/dinotour/"
NOVO_SITIO = "/painel/dinotour/novo/"
DINOTOUR = "/dinotour/"
# docs/spherical-video-rfc.md, do google/spatial-media.
UUID_V1 = bytes.fromhex("ffcc8263f8554a938814587a02521fdd")
PARTE = 8 * 1024 * 1024


def caixa(tipo, *conteudo, largo=False):
    """Uma caixa de MP4. Com `largo`, o tamanho vai em 64 bits."""
    corpo = b"".join(conteudo)
    tipo = tipo if isinstance(tipo, bytes) else tipo.encode("latin-1")
    if largo:
        return (
            (1).to_bytes(4, "big") + tipo + (16 + len(corpo)).to_bytes(8, "big") + corpo
        )
    return (8 + len(corpo)).to_bytes(4, "big") + tipo + corpo


def _n(valor, bytes_=4):
    return int(valor).to_bytes(bytes_, "big")


def _cheia(tipo, *conteudo, versao=0, marcas=0):
    """FullBox: versão e marcas antes do conteúdo."""
    return caixa(tipo, _n(versao, 1), _n(marcas, 3), *conteudo)


_MATRIZ = b"".join(_n(v) for v in (0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000))


def st3d(modo=0):
    return _cheia("st3d", _n(modo, 1))


def projecao_equi(cortes=(0, 0, 0, 0)):
    """Cortes de cima, baixo, esquerda e direita, em ponto fixo 0.32."""
    return _cheia("equi", *[_n(c) for c in cortes])


def projecao_cubo():
    return _cheia("cbmp", _n(0), _n(0))


def projecao_malha():
    return _cheia("mshp", _n(0), b"raw ", caixa("mesh", bytes(16)))


def sv3d(dados=None):
    """Metadata V2. `dados` é a caixa da projeção; `b""` deixa o `proj` sem ela."""
    return caixa(
        "sv3d",
        _cheia("svhd", b"teste\0"),
        caixa(
            "proj",
            _cheia("prhd", _n(0), _n(0), _n(0)),
            projecao_equi() if dados is None else dados,
        ),
    )


def xml_v1(spherical="true", projecao="equirectangular", stereo=None, antes=""):
    modo = f"<GSpherical:StereoMode>{stereo}</GSpherical:StereoMode>" if stereo else ""
    return (
        f'<?xml version="1.0"?>{antes}<rdf:SphericalVideo '
        'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:GSpherical="http://ns.google.com/videos/1.0/spherical/">'
        f"<GSpherical:Spherical>{spherical}</GSpherical:Spherical>"
        "<GSpherical:Stitched>true</GSpherical:Stitched>"
        "<GSpherical:StitchingSoftware>teste</GSpherical:StitchingSoftware>"
        f"<GSpherical:ProjectionType>{projecao}</GSpherical:ProjectionType>"
        f"{modo}</rdf:SphericalVideo>"
    )


def uuid_v1(xml=None, identificador=UUID_V1):
    """Metadata V1: vai dentro do `trak`."""
    return caixa("uuid", identificador, (xml or xml_v1()).encode())


def _faixa(numero, manipulador, entrada, largura=0, altura=0, extras=()):
    cabecalho_de_midia = {
        b"vide": _cheia("vmhd", bytes(8), marcas=1),
        b"soun": _cheia("smhd", bytes(4)),
    }.get(manipulador, _cheia("nmhd"))
    tkhd = _cheia(
        "tkhd",
        _n(0) + _n(0) + _n(numero) + _n(0) + _n(1000),
        bytes(8),
        _n(0, 2) + _n(0, 2) + _n(0x100 if manipulador == b"soun" else 0, 2) + _n(0, 2),
        _MATRIZ,
        _n(largura << 16) + _n(altura << 16),
        marcas=3,
    )
    mdhd = _cheia(
        "mdhd", _n(0) + _n(0) + _n(1000) + _n(1000) + _n(0x55C4, 2) + _n(0, 2)
    )
    hdlr = _cheia("hdlr", _n(0), manipulador, bytes(12), b"faixa\0")
    stbl = caixa(
        "stbl",
        _cheia("stsd", _n(1), entrada),
        _cheia("stts", _n(0)),
        _cheia("stsc", _n(0)),
        _cheia("stsz", _n(0), _n(0)),
        _cheia("stco", _n(0)),
    )
    dinf = caixa("dinf", _cheia("dref", _n(1), _cheia("url ", marcas=1)))
    minf = caixa("minf", cabecalho_de_midia, dinf, stbl)
    return caixa("trak", tkhd, caixa("mdia", mdhd, hdlr, minf), *extras)


def entrada_de_video(codec, largura, altura, extras=()):
    """VisualSampleEntry, com as caixas extras depois da configuração do codec."""
    configuracao = {"avc1": "avcC", "avc3": "avcC", "hvc1": "hvcC", "hev1": "hvcC"}
    return caixa(
        codec,
        bytes(6) + _n(1, 2) + bytes(16),
        _n(largura, 2) + _n(altura, 2),
        _n(0x480000) + _n(0x480000) + _n(0) + _n(1, 2),
        bytes(32),
        _n(24, 2) + _n(0xFFFF, 2),
        caixa(configuracao.get(codec, "vpcC"), bytes([1, 66, 0, 30, 0xFF, 0xE0, 0])),
        *extras,
        caixa("pasp", _n(1) + _n(1)),
    )


def faixa_de_dados(tipo, manipulador=None, numero=3):
    """Faixa que não é de vídeo nem de áudio, como `camm` e `gpmd`."""
    entrada = caixa(tipo, bytes(6) + _n(1, 2))
    return _faixa(numero, (manipulador or tipo).encode(), entrada)


def faixa_de_audio(numero=2, extras=()):
    entrada = caixa(
        "mp4a",
        bytes(6) + _n(1, 2) + bytes(8) + _n(2, 2) + _n(16, 2) + bytes(4),
        _n(48000 << 16),
    )
    return _faixa(numero, b"soun", entrada, extras=extras)


def montar_mp4(
    largura=7680,
    altura=3840,
    codec="avc1",
    na_descricao=None,
    no_trak=(),
    no_moov=(),
    videos=1,
    audio=True,
    duracao=120,
    mvhd_versao=0,
    mdat=bytes(64),
    moov_no_fim=False,
    largas=False,
    antes=b"",
    sem=(),
):
    """Um MP4 pequeno. Sem dizer nada: 8K, H.264, com metadata 360 V2.

    `na_descricao` troca as caixas 360 da descrição da faixa (padrão: `sv3d`).
    `sem` tira "moov" ou "mdat". `largas` usa tamanhos de 64 bits.
    """
    na_descricao = (sv3d(),) if na_descricao is None else na_descricao
    escala = 1000
    tempo = 8 if mvhd_versao else 4
    mvhd = _cheia(
        "mvhd",
        bytes(tempo) + bytes(tempo) + _n(escala) + _n(duracao * escala, tempo),
        _n(0x10000) + _n(0x100, 2) + bytes(10),
        _MATRIZ,
        bytes(24),
        _n(9),
        versao=mvhd_versao,
    )
    faixas = [
        _faixa(
            1 + n,
            b"vide",
            entrada_de_video(codec, largura, altura, na_descricao),
            largura,
            altura,
            no_trak,
        )
        for n in range(videos)
    ]
    if audio:
        faixas.append(faixa_de_audio())
    partes = {
        "moov": caixa("moov", mvhd, *faixas, *no_moov, largo=largas),
        "mdat": caixa("mdat", mdat, largo=largas),
    }
    ordem = ("mdat", "moov") if moov_no_fim else ("moov", "mdat")
    ftyp = caixa("ftyp", b"isom", _n(0x200), b"isomiso2mp41")
    return ftyp + antes + b"".join(partes[p] for p in ordem if p not in sem)


def campo_de(resultado, nome):
    """O design não diz se `mp4.conferir` devolve dicionário ou objeto."""
    return resultado[nome] if isinstance(resultado, dict) else getattr(resultado, nome)


@pytest.fixture
def disco(monkeypatch):
    """Espaço livre em disco controlado: os testes não dependem da máquina.

    `disco.livre` é em bytes. `os.statvfs` é a base de `shutil.disk_usage`.
    """
    from types import SimpleNamespace

    estado = SimpleNamespace(livre=10**12)

    def statvfs(_caminho):
        blocos = estado.livre // 4096
        return SimpleNamespace(
            f_bsize=4096,
            f_frsize=4096,
            f_blocks=10**12,
            f_bfree=blocos,
            f_bavail=blocos,
        )

    monkeypatch.setattr(os, "statvfs", statvfs, raising=False)
    return estado


def criar_sitio(nome="Vale dos Dinossauros", **campos):
    """Grava o sítio direto no banco."""
    from dinotour.models import Sitio

    valores = {
        "nome": nome,
        "slug": f"{slugify(nome)[:50]}-{secrets.token_hex(3)}",
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
    }
    return Sitio.objects.create(**(valores | campos))


def criar_video(sitio, titulo="Trilha das pegadas"):
    from dinotour.models import Midia

    return Midia.objects.create(sitio=sitio, tipo="video360", titulo=titulo)


def _gravar_no_dinotour(pasta, sufixo, conteudo):
    (Path(pasta) / "dinotour").mkdir(parents=True, exist_ok=True)
    nome = f"dinotour/{secrets.token_hex(16)}.{sufixo}"
    (Path(pasta) / nome).write_bytes(conteudo)
    return nome


def versao_pronta(pasta, midia, classe="8k", tem_local=False):
    """Versão gravada direto no banco, com o arquivo, sem passar pelo envio."""
    from dinotour.models import Versao

    largura = {"8k": 7680, "4k": 3840, "leve": 1920}[classe]
    conteudo = montar_mp4(largura, largura // 2, mdat=secrets.token_bytes(32))
    return Versao.objects.create(
        midia=midia,
        classe=classe,
        arquivo=_gravar_no_dinotour(pasta, "mp4", conteudo),
        largura=largura,
        altura=largura // 2,
        codec="avc1",
        bytes=len(conteudo),
        duracao=120,
        tem_local=tem_local,
    )


def foto_do_sitio(pasta, sitio, tipo="foto", titulo="Pegada de perto"):
    from dinotour.models import Midia

    conteudo = bytes_de_imagem(tamanho=(20, 10))
    return Midia.objects.create(
        sitio=sitio,
        tipo=tipo,
        titulo=titulo,
        arquivo=_gravar_no_dinotour(pasta, "jpg", conteudo),
        largura=20,
        altura=10,
    )


def url_da_foto(midia):
    return f"/dinotour/fotos/{midia.pk}.jpg"


def url_da_versao(versao):
    return f"/dinotour/videos/{versao.pk}.mp4"


def pagina_do_sitio(sitio):
    return f"/dinotour/{sitio.slug}/"


def url_de_comecar(midia):
    return f"{PAINEL_DINOTOUR}midias/{getattr(midia, 'pk', midia)}/envio/"


def url_de_envio(envio):
    return f"{PAINEL_DINOTOUR}envios/{envio}/"


def comecar_envio(client, midia, tamanho):
    with efetivando():
        return client.post(url_de_comecar(midia), {"tamanho": tamanho})


def mandar_parte(client, envio, inicio, parte):
    with efetivando():
        return client.post(
            f"{url_de_envio(envio)}?inicio={inicio}",
            parte,
            content_type="application/octet-stream",
        )


def cancelar_envio(client, envio):
    with efetivando():
        return client.post(f"{url_de_envio(envio)}cancelar/")


def enviar_video(client, midia, conteudo, parte=PARTE):
    """Começa (ou retoma) o envio e manda tudo. Devolve a última resposta."""
    resposta = comecar_envio(client, midia, len(conteudo))
    assert resposta.status_code in (200, 201), (resposta.status_code, resposta.content)
    envio, inicio = resposta.json()["envio"], resposta.json()["recebido"]
    while True:
        resposta = mandar_parte(
            client, envio, inicio, conteudo[inicio : inicio + parte]
        )
        inicio += parte
        if resposta.status_code != 200 or inicio >= len(conteudo):
            return resposta


def xmp_360(projecao="equirectangular", como_elemento=False, extra="", **medidas):
    """XMP de foto panorâmica (GPano). `medidas` são os campos de corte."""
    campos = {"ProjectionType": projecao} | medidas
    atributos = elementos = ""
    for nome, valor in campos.items():
        if como_elemento:
            elementos += f"<GPano:{nome}>{valor}</GPano:{nome}>"
        else:
            atributos += f' GPano:{nome}="{valor}"'
    return (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" '
        'xmlns:GPano="http://ns.google.com/photos/1.0/panorama/" '
        'xmlns:exif="http://ns.adobe.com/exif/1.0/"'
        f"{atributos}>{elementos}{extra}</rdf:Description></rdf:RDF></x:xmpmeta>"
    ).encode()


def foto_360(tamanho=(200, 100), xmp=..., **opcoes):
    return bytes_de_imagem(
        tamanho=tamanho, xmp=xmp_360() if xmp is ... else xmp, **opcoes
    )


def enviar_foto_360(client, sitio, conteudo=None, tipo="foto360", titulo="Mirante"):
    """POST do formulário de foto (normal ou 360). Sem `titulo`, o campo não vai."""
    dados = {"tipo": tipo, "foto": arquivo_enviado(conteudo or foto_360())}
    if titulo is not None:
        dados["titulo"] = titulo
    with efetivando():
        return client.post(f"{PAINEL_DINOTOUR}{sitio.pk}/fotos/", dados, follow=False)


def no_dinotour(client, caminho, dados=None, **extra):
    """POST em um endereço do painel, rodando o que ficou para depois do commit."""
    with efetivando():
        return client.post(PAINEL_DINOTOUR + caminho, dados or {}, **extra)


# Apoio aos testes da página pública e do PDF do catálogo (issue #6).

CORES = ("terracota", "ocre", "verde", "azul", "roxo")


def categoria_com_cor(nome="Crochê", cor="terracota"):

    cat = categoria(nome)
    cat.cor = cor
    cat.save()
    return cat


def artesao_no_site(
    cat,
    nome="Ana de Exemplo",
    descricao="Peças de exemplo.",
    links=(),
    usuario=None,
    **perfil,
):
    """Artesão com nome público e portfólio aprovado, gravado direto no banco."""
    usuario = usuario or personagem("artesao")
    vinculo = vinculo_de(usuario, "artesaos", papel="artesao")
    perfil_de(vinculo, nome_publico=nome, **perfil)
    return criar_portfolio(vinculo, cat, descricao=descricao, links=list(links))


def _arquivo_no_ar(pasta, portfolio, cor, tamanho):
    """O arquivo no disco e a linha no banco, sem miniatura."""
    from catalogo.models import Arquivo

    (Path(pasta) / "portfolios").mkdir(parents=True, exist_ok=True)
    nome = f"portfolios/{secrets.token_hex(16)}.jpg"
    (Path(pasta) / nome).write_bytes(bytes_de_imagem(tamanho=tamanho, cor=cor))
    return Arquivo.objects.create(portfolio=portfolio, arquivo=nome)


def imagem_no_ar(pasta, portfolio, cor="red", descricao="", tamanho=(40, 30)):
    """Foto de produto aprovada gravada direto. Devolve o `Arquivo`.

    Cores diferentes dão arquivos diferentes, que o PDF não junta em um só.
    """
    arquivo = _arquivo_no_ar(pasta, portfolio, cor, tamanho)
    item = {"id": str(arquivo.pk), "descricao": descricao}
    portfolio.imagens = [*portfolio.imagens, item]
    portfolio.save(update_fields=["imagens"])
    return arquivo


def foto_no_ar(pasta, portfolio, cor="blue", tamanho=(40, 30)):
    """Foto do artesão aprovada gravada direto. Devolve o `Arquivo`."""
    arquivo = _arquivo_no_ar(pasta, portfolio, cor, tamanho)
    portfolio.foto = str(arquivo.pk)
    portfolio.save(update_fields=["foto"])
    return arquivo


def atualizar_pdfs():
    from catalogo import pdf

    with efetivando():
        pdf.atualizar()


def pdfs_guardados():
    """{id da categoria (None no completo): (impressão, caminho do arquivo)}."""
    from catalogo.models import PdfGuardado

    return {
        p.categoria_id: (p.impressao, Path(p.arquivo.path))
        for p in PdfGuardado.objects.all()
    }


def _descomprimido(pdf):
    """O PDF com os blocos comprimidos abertos, onde ficam as folhas."""
    partes = [pdf]
    for bloco in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.DOTALL):
        try:
            partes.append(zlib.decompressobj().decompress(bloco))
        except zlib.error:
            pass
    return b"".join(partes)


def folhas(pdf):
    return len(re.findall(rb"/Type\s*/Page\b", _descomprimido(pdf)))


def larguras_das_imagens(pdf):
    """A largura de cada imagem (foto) que o PDF guarda, uma por imagem."""
    padrao = rb"<<(?:(?!endobj).)*?/Subtype\s*/Image(?:(?!endobj|stream).)*"
    objetos = re.findall(padrao, pdf, re.DOTALL)
    return [int(re.search(rb"/Width\s+(\d+)", o)[1]) for o in objetos]


def textos_de(valor):
    """Todos os textos de uma estrutura de listas e dicionários, em um só."""
    if isinstance(valor, dict):
        return textos_de([*valor.keys(), *valor.values()])
    if isinstance(valor, list | tuple):
        return "\n".join(textos_de(v) for v in valor)
    return "" if valor is None else str(valor)


_horas_adiante = itertools.count(1)


@pytest.fixture
def relogio(monkeypatch):
    """Adianta o relógio: cada teste começa uma hora depois do anterior, para o
    intervalo de um minuto entre pedidos não passar de um teste para outro.
    Devolve uma função que adianta mais tantos segundos.
    """
    from django.core.cache import cache

    monotonic, agora = time.monotonic, time.time
    desvio = [next(_horas_adiante) * 3600]
    monkeypatch.setattr(time, "monotonic", lambda: monotonic() + desvio[0])
    monkeypatch.setattr(time, "time", lambda: agora() + desvio[0])
    cache.clear()

    def adiantar(segundos):
        desvio[0] += segundos

    return adiantar
