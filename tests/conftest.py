"""Preparação comum dos testes.

O banco vem das variáveis POSTGRES_* do ambiente (máquina local ou GitHub
Actions). Nenhuma senha ou chave fica escrita aqui.
"""

import html
import io
import os
import re
import secrets
import socket
import subprocess
import sys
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
    """POST do formulário. `nova_1` vira o campo `nova-1-arquivo`."""
    dados = {"descricao": descricao, "links": links}
    for nome, valor in campos.items():
        if nome.startswith("nova_") and len(nome) == 6:
            nome = f"nova-{nome[-1]}-arquivo"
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


def conferir_arquivos(pasta, ids):
    """No banco e no disco estão exatamente estes arquivos."""
    no_banco = arquivos_no_banco()
    assert set(no_banco) == set(ids)
    assert arquivos_no_disco(pasta) == set(no_banco.values())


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
