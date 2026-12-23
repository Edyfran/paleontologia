"""Mudança add-dinotour, issue #32: `importar_dinotour`.

Requisito "Importação do Dinotour original". A cópia do original é montada aqui,
com o mesmo formato de banco e de pastas, e com nomes e dados inventados. A única
exceção é o nome que o comando precisa corrigir.
"""

import io
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import (
    DINOTOUR,
    RAIZ,
    arquivos_no_disco,
    bytes_de_imagem,
    criar_local,
    criar_pessoa,
    criar_sitio,
    efetivando,
    foto_360,
    foto_do_sitio,
    itens_do_log,
    texto_visivel,
)
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client
from PIL import Image

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

MB = 1024 * 1024
ERRADO, CERTO = "Vale dos Dionssauros", "Vale dos Dinossauros"
COLUNAS = {
    "id": "INTEGER PRIMARY KEY",
    "name": "VARCHAR(200)",
    "description": "TEXT",
    "latitude": "FLOAT",
    "longitude": "FLOAT",
    "youtube_url": "VARCHAR(500)",
    "photo_filename": "VARCHAR(255)",
    "image_vr_filename": "VARCHAR(255)",
}


def linha(name, **campos):
    valores = {
        "name": name,
        "description": f"Descrição inventada de {name}.",
        "latitude": -7.101010,
        "longitude": -37.202020,
        "youtube_url": None,
        "photo_filename": None,
        "image_vr_filename": None,
    }
    return valores | campos


class Original:
    """Uma cópia inventada do repositório original."""

    def __init__(self, pasta):
        self.pasta = pasta
        self.fotos = pasta / "static" / "uploads"
        self.voltas = pasta / "static" / "vr_uploads"
        self.fotos.mkdir(parents=True)
        self.voltas.mkdir(parents=True)

    def gravar(self, *linhas, sem=None, tabela="site"):
        """Cria o app.db de novo. `sem` tira uma coluna."""
        banco = self.pasta / "app.db"
        banco.unlink(missing_ok=True)
        colunas = [c for c in COLUNAS if c != sem]
        conexao = sqlite3.connect(banco)
        tipos = ", ".join(f"{c} {COLUNAS[c]}" for c in colunas)
        conexao.execute(f"CREATE TABLE {tabela} ({tipos})")
        for numero, valores in enumerate(linhas, 1):
            valores = {"id": numero} | valores
            marcas = ", ".join("?" * len(colunas))
            conexao.execute(
                f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES ({marcas})",
                [valores[c] for c in colunas],
            )
        conexao.commit()
        conexao.close()

    def foto(self, nome, conteudo=None):
        (self.fotos / nome).write_bytes(conteudo or bytes_de_imagem(tamanho=(30, 20)))
        return nome

    def volta(self, nome, conteudo=None):
        (self.voltas / nome).write_bytes(conteudo or foto_360())
        return nome


@pytest.fixture
def original(tmp_path):
    return Original(tmp_path / "original")


def importar(original):
    """Roda o comando e devolve tudo o que ele escreveu."""
    saida = io.StringIO()
    with efetivando():
        call_command(
            "importar_dinotour", str(original.pasta), stdout=saida, stderr=saida
        )
    return saida.getvalue()


def sitios():
    from dinotour.models import Sitio

    return Sitio.objects.order_by("pk")


def midias():
    from dinotour.models import Midia

    return Midia.objects.order_by("criado_em")


def retrato(pasta):
    linhas = [list(m.values()) for m in (sitios(), midias())]
    return linhas, arquivos_no_disco(pasta)


def fotografia(pasta):
    return {
        str(c.relative_to(pasta)): (c.read_bytes(), c.stat().st_mtime_ns)
        for c in Path(pasta).rglob("*")
        if c.is_file()
    }


# Primeira importação.


def test_primeira_importacao(original, midia):
    """Importação, "Primeira importação": 26 sítios, com as fotos que tinham."""
    linhas = [linha(f"Lugar Inventado {n:02}") for n in range(26)]
    for n in range(4):
        linhas[n]["photo_filename"] = original.foto(f"foto{n}.jpg")
    linhas[0]["image_vr_filename"] = original.volta("volta.jpg")
    original.gravar(*linhas)

    saida = importar(original)

    assert {s.nome for s in sitios()} == {v["name"] for v in linhas}
    assert all(not s.ocultar_coordenadas and s.slug for s in sitios())
    assert sorted((m.sitio.nome, m.tipo, m.titulo) for m in midias()) == sorted(
        [
            (f"Lugar Inventado {n:02}", "foto", f"Foto de Lugar Inventado {n:02}")
            for n in range(4)
        ]
        + [
            (
                "Lugar Inventado 00",
                "foto360",
                "Vista em 360 graus de Lugar Inventado 00",
            )
        ]
    )
    assert arquivos_no_disco(midia) == {midia / m.arquivo.name for m in midias()}
    assert all(m.arquivo.name.startswith("dinotour/") for m in midias())
    assert "26" in saida
    assert "Lugar Inventado 25" in texto_visivel(Client().get(f"{DINOTOUR}?page=2"))


def test_dados_do_sitio(original):
    """Importação (design: descrição aparada, 6 casas e a correção do nome)."""
    original.gravar(
        linha(
            ERRADO,
            description="  \n Texto com sobras.  \r\n ",
            latitude=-6.7614666666666,
            longitude=-38.2345678912,
        ),
        linha("Lugar sem acento", description=None),
    )

    importar(original)

    assert sitios().count() == 2
    primeiro = sitios().get(nome=CERTO)
    segundo = sitios().get(nome="Lugar sem acento")
    assert primeiro.nome == CERTO
    assert primeiro.descricao == "Texto com sobras."
    assert (primeiro.latitude, primeiro.longitude) == (
        Decimal("-6.761467"),
        Decimal("-38.234568"),
    )
    assert (segundo.nome, segundo.descricao) == ("Lugar sem acento", "")


def test_fotos_regravadas_sem_metadados(original, midia):
    """Importação (design: JPEG nas medidas do portal e sem metadados)."""
    exif = Image.Exif()
    exif[0x010F] = "marca-secreta"
    exif[0x8825] = {1: "S", 2: (6.0, 45.0, 0.0), 3: "W", 4: (38.0, 13.0, 0.0)}
    normal = original.foto(
        "grande.png", bytes_de_imagem("PNG", tamanho=(3000, 1200), exif=exif)
    )
    volta = original.volta("volta.jpg", foto_360(tamanho=(6400, 3200), exif=exif))
    original.gravar(linha("Lugar A", photo_filename=normal, image_vr_filename=volta))

    importar(original)

    medidas = {"foto": (2000, 800), "foto360": (6000, 3000)}
    assert {m.tipo for m in midias()} == set(medidas)
    for uma in midias():
        dados = (midia / uma.arquivo.name).read_bytes()
        imagem = Image.open(io.BytesIO(dados))
        assert imagem.format == "JPEG" and imagem.size == medidas[uma.tipo]
        assert (uma.largura, uma.altura) == imagem.size
        assert dict(imagem.getexif()) == {}
        for trecho in (b"Exif", b"secreta", b"GPano", b"xmpmeta", b"GPS"):
            assert trecho not in dados, (uma.tipo, trecho)


def test_sem_limite_de_tamanho_do_arquivo(original):
    """Importação (design: o limite de 10 MB e o de 40 MB não valem aqui)."""
    normal = original.foto("pesada.jpg", bytes_de_imagem() + bytes(11 * MB))
    volta = original.volta("pesada360.jpg", foto_360() + bytes(41 * MB))
    original.gravar(linha("Lugar A", photo_filename=normal, image_vr_filename=volta))

    importar(original)

    assert {m.tipo for m in midias()} == {"foto", "foto360"}


def test_360_sem_metadata_e_proporcao(original, midia):
    """Importação (design: sem exigir a metadata, mas a proporção de 2 para 1)."""
    boa = original.volta("sem-meta.jpg", bytes_de_imagem(tamanho=(200, 100)))
    ruim = original.volta("quadrada.jpg", bytes_de_imagem(tamanho=(100, 100)))
    original.gravar(
        linha("Lugar Largo", image_vr_filename=boa),
        linha("Lugar Quadrado", image_vr_filename=ruim),
    )

    saida = importar(original)

    assert [(m.sitio.nome, m.tipo) for m in midias()] == [("Lugar Largo", "foto360")]
    assert sitios().count() == 2
    assert len(arquivos_no_disco(midia)) == 1
    assert "Lugar Quadrado" in saida


@pytest.mark.parametrize("onde", ["photo_filename", "image_vr_filename"])
@pytest.mark.parametrize(
    "caso", ["sobe", "subpasta", "absoluto", "atalho", "inexistente", "corrompida"]
)
def test_arquivo_recusado(original, midia, tmp_path, onde, caso):
    """Importação (design: o sítio entra sem a foto, e a saída avisa)."""
    pasta = original.fotos if onde == "photo_filename" else original.voltas
    fora = tmp_path / "fora.jpg"
    fora.write_bytes(foto_360())
    if caso == "sobe":
        nome = "../../../fora.jpg"
        assert (pasta / nome).resolve() == fora.resolve()
    elif caso == "subpasta":
        (pasta / "sub").mkdir()
        (pasta / "sub" / "a.jpg").write_bytes(foto_360())
        nome = "sub/a.jpg"
    elif caso == "absoluto":
        nome = str(fora)
    elif caso == "atalho":
        nome = "atalho.jpg"
        (pasta / nome).symlink_to(fora)
    elif caso == "inexistente":
        nome = "nao-existe.jpg"
    else:
        nome = "estragada.jpg"
        (pasta / nome).write_bytes(b"\xff\xd8\xff isto nao e uma imagem")
    original.gravar(linha("Lugar Problema", **{onde: nome}), linha("Lugar Bom"))

    saida = importar(original)

    assert {s.nome for s in sitios()} == {"Lugar Problema", "Lugar Bom"}
    assert not midias().exists()
    assert arquivos_no_disco(midia) == set()
    assert "Lugar Problema" in saida


@pytest.mark.parametrize(
    "campos",
    [
        {"name": ""},
        {"name": "   "},
        {"latitude": 91.0},
        {"latitude": -90.5},
        {"longitude": 181.0},
        {"longitude": float("-inf")},
    ],
    ids=["sem-nome", "so-espacos", "lat-91", "lat-90,5", "lon-181", "infinito"],
)
def test_linha_invalida_e_pulada(original, midia, campos):
    """Importação (design: nome vazio ou coordenada impossível é pulada)."""
    foto = original.foto("a.jpg")
    ruim = linha("Lugar Ruim", photo_filename=foto) | campos
    original.gravar(ruim, linha("Lugar Bom"))

    saida = importar(original)

    assert [s.nome for s in sitios()] == ["Lugar Bom"]
    assert not midias().exists() and arquivos_no_disco(midia) == set()
    if ruim["name"].strip():
        assert "Lugar Ruim" in saida


# YouTube e saída.


def test_youtube_nao_e_importado(original):
    """Importação, "Primeira importação": nenhum endereço do YouTube é importado."""
    endereco = "https://www.youtube.com/watch?v=inventado123"
    original.gravar(linha("Lugar Filmado", youtube_url=endereco), linha("Lugar Quieto"))

    saida = importar(original)

    gravado = str(list(sitios().values())) + str(list(midias().values()))
    assert "youtu" not in gravado and "inventado123" not in gravado
    assert not midias().exists()
    assert "Lugar Filmado" in saida and "Lugar Quieto" not in saida
    assert "inventado123" not in saida
    for sitio in sitios():
        pagina = Client().get(f"/dinotour/{sitio.slug}/").content.decode()
        assert "inventado123" not in pagina


def test_saida(original):
    """Importação (design: quantos criou, quantos já existiam e o lembrete)."""
    original.gravar(*[linha(f"Ponto {letra}") for letra in "ABCDE"])
    criar_sitio("Ponto A", slug="ponto-a")
    criar_sitio("Ponto B", slug="ponto-b")

    saida = importar(original)

    assert "3" in saida and "2" in saida
    assert "foto" in saida.lower() and "acento" in saida.lower()
    assert "já estão públicos" in saida


# Rodar de novo.


def test_rodar_de_novo_nao_duplica(original, midia):
    """Importação, "Rodar de novo": nada é duplicado."""
    original.gravar(
        linha(
            ERRADO,
            photo_filename=original.foto("a.jpg"),
            image_vr_filename=original.volta("v.jpg"),
        ),
        linha("Lugar B"),
    )
    importar(original)
    antes = retrato(midia)

    importar(original)

    assert retrato(midia) == antes


def test_o_que_mudou_no_painel_nao_e_desfeito(original, midia):
    """Importação, "Rodar de novo": o editado e o renomeado ficam como estão."""
    from dinotour import servicos

    original.gravar(
        linha("Lugar Editado", photo_filename=original.foto("a.jpg")),
        linha("Lugar Renomeado", image_vr_filename=original.volta("v.jpg")),
    )
    importar(original)
    quem = criar_pessoa("adm", ("administrador", "dinotour"))
    editado = sitios().get(nome="Lugar Editado")
    renomeado = sitios().get(nome="Lugar Renomeado")
    with efetivando():
        servicos.alterar_sitio(
            editado.pk,
            quem,
            {
                "descricao": "Texto do painel",
                "latitude": Decimal("-5.000000"),
                "ocultar_coordenadas": True,
            },
        )
        servicos.alterar_sitio(renomeado.pk, quem, {"nome": "Outro nome"})
        # A foto excluída no painel também não volta.
        for foto in midias().filter(sitio=editado):
            servicos.excluir_midia(foto.pk, quem)
    antes = retrato(midia)

    importar(original)

    assert retrato(midia) == antes


def test_cadastrado_a_mao_fica_como_esta(original, midia):
    """Importação, "Rodar de novo" (design: o cadastrado à mão não recebe foto)."""
    meu = criar_sitio(CERTO, slug="vale-dos-dinossauros", descricao="Escrito à mão")
    foto_do_sitio(midia, meu)
    criar_sitio("Lugar Manual", slug="lugar-manual")
    original.gravar(
        linha(ERRADO, photo_filename=original.foto("a.jpg")),
        linha("Lugar Manual", image_vr_filename=original.volta("v.jpg")),
    )
    antes = retrato(midia)

    importar(original)

    assert retrato(midia) == antes


@pytest.mark.parametrize("como", ["direto", "renomeado antes", "log antigo"])
def test_excluido_no_painel_nao_volta(original, midia, como):
    """Importação, "Rodar de novo": o sítio excluído não volta, e a saída avisa."""
    from dinotour import servicos
    from registro.models import Registro

    foto = original.foto("apagada.jpg")
    original.gravar(linha("Lugar Apagado", photo_filename=foto), linha("Lugar Mantido"))
    importar(original)
    quem = criar_pessoa("adm", ("administrador", "dinotour"))
    apagado = sitios().get(nome="Lugar Apagado")
    if como == "renomeado antes":
        sitios().filter(pk=apagado.pk).update(nome="Outro nome")
    with efetivando():
        servicos.excluir_sitio(apagado.pk, quem)
    if como == "log antigo":
        Registro.objects.update(detalhe="")

    saida = importar(original)

    assert [s.nome for s in sitios()] == ["Lugar Mantido"]
    assert arquivos_no_disco(midia) == set()
    assert "Lugar Apagado" in saida and "exclu" in saida.lower()
    assert "Lugar Mantido" not in saida


@pytest.mark.parametrize(
    "latitude, oculto, esperado",
    [
        ("-7.101500", True, True),
        ("-7.103000", True, False),
        ("-7.101010", False, False),
    ],
)
def test_lugar_escondido_no_turismo(original, latitude, oculto, esperado):
    """Importação, "Lugar com as coordenadas ocultas"."""
    criar_local(
        "Local do turismo",
        latitude=latitude,
        longitude="-37.202020",
        ocultar_coordenadas=oculto,
    )
    original.gravar(linha("Lugar Vizinho"))

    saida = importar(original)

    sitio = sitios().get()
    assert sitio.ocultar_coordenadas is esperado
    assert ("ocult" in saida.lower()) is esperado
    pagina = Client().get(DINOTOUR).content.decode()
    assert ("-37.20202" in pagina) is not esperado


@pytest.mark.parametrize("com_local", [False, True])
def test_lugar_de_outro_sitio_escondido(original, com_local):
    """Importação, "Lugar com as coordenadas ocultas": o sítio, ou o local ligado."""
    longe = {"latitude": "-7.5"} if com_local else {"latitude": "-7.101010"}
    outro = criar_sitio(
        "Outro nome", longitude="-37.202020", ocultar_coordenadas=True, **longe
    )
    if com_local:
        criar_local(
            "Local ligado", latitude="-7.101010", longitude="-37.202020", sitio=outro
        )
    original.gravar(linha("Lugar Vizinho"))

    saida = importar(original)

    assert sitios().get(nome="Lugar Vizinho").ocultar_coordenadas
    assert "ocult" in saida.lower()


def test_app_db_que_e_atalho(original, tmp_path, midia):
    """Importação (design: `app.db` que é um atalho é recusado)."""
    original.gravar(linha("Lugar"))
    banco = original.pasta / "app.db"
    banco.rename(tmp_path / "fora.db")
    banco.symlink_to(tmp_path / "fora.db")

    with pytest.raises(CommandError):
        importar(original)

    assert not sitios().exists()


@pytest.mark.parametrize("coluna", ["photo_filename", "image_vr_filename"])
def test_foto_passa_pelo_processo_separado(original, monkeypatch, coluna):
    """Importação (design: mesmo processo separado e mesmos limites do painel)."""
    from catalogo import imagens

    chamadas = []
    rodar = imagens.subprocess.run

    def espiar(*args, **kwargs):
        chamadas.append(kwargs)
        return rodar(*args, **kwargs)

    monkeypatch.setattr(imagens.subprocess, "run", espiar)
    gravar = original.foto if coluna == "photo_filename" else original.volta
    original.gravar(linha("Lugar", **{coluna: gravar("a.jpg")}))

    importar(original)

    assert midias().count() == 1
    assert len(chamadas) == 1
    assert chamadas[0]["env"] == {} and chamadas[0]["timeout"]


# Segurança da execução.


def test_sem_log(original):
    """Importação (design: sem log, como nos outros comandos)."""
    original.gravar(linha("Lugar A", photo_filename=original.foto("a.jpg")))

    importar(original)

    assert sitios().count() == 1
    assert itens_do_log() == []


def test_so_le_a_pasta(original):
    """Importação (design: o app.db e a pasta não são modificados)."""
    original.gravar(
        linha(
            ERRADO,
            photo_filename=original.foto("a.jpg"),
            image_vr_filename=original.volta("v.jpg"),
        )
    )
    antes = fotografia(original.pasta)

    importar(original)
    importar(original)

    assert fotografia(original.pasta) == antes


def test_falha_no_meio_nao_deixa_nada(original, midia):
    """Importação (design: tudo em uma transação, com os arquivos apagados)."""
    from dinotour.models import Sitio

    original.gravar(
        linha(
            "Lugar A",
            photo_filename=original.foto("a.jpg"),
            image_vr_filename=original.volta("v.jpg"),
        ),
        linha("Lugar que falha"),
    )
    tabela = connection.ops.quote_name(Sitio._meta.db_table)
    # A transação do teste desfaz a função e o gatilho.
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE FUNCTION falha_na_importacao() RETURNS trigger LANGUAGE plpgsql "
            "AS $$ BEGIN IF NEW.nome = 'Lugar que falha' THEN "
            "RAISE EXCEPTION 'falha de teste'; END IF; RETURN NEW; END $$"
        )
        cursor.execute(
            f"CREATE TRIGGER falha_na_importacao BEFORE INSERT ON {tabela} "
            "FOR EACH ROW EXECUTE FUNCTION falha_na_importacao()"
        )

    with pytest.raises(Exception, match="falha de teste"):
        importar(original)

    assert not sitios().exists() and not midias().exists()
    assert arquivos_no_disco(midia) == set()


# Recusas.


def recusar(original, midia, trecho):
    with pytest.raises(CommandError) as erro:
        importar(original)
    mensagem = str(erro.value)
    # "Unknown command" não é uma recusa do comando.
    assert "Unknown command" not in mensagem
    assert trecho in mensagem, mensagem
    assert not sitios().exists() and arquivos_no_disco(midia) == set()


def test_sem_app_db(original, midia):
    """Importação (design: sem o arquivo, recusa com o motivo, sem criá-lo)."""
    recusar(original, midia, "app.db")
    assert not (original.pasta / "app.db").exists()


def test_sem_a_tabela(original, midia):
    """Importação (design: sem a tabela, recusa com o motivo)."""
    original.gravar(linha("Lugar A"), tabela="outra")
    recusar(original, midia, "site")


@pytest.mark.parametrize("coluna", [c for c in COLUNAS if c != "id"])
def test_sem_uma_coluna(original, midia, coluna):
    """Importação (design: sem uma coluna, recusa com o motivo)."""
    original.gravar(linha("Lugar A"), sem=coluna)
    recusar(original, midia, coluna)


def test_banco_copiado_nao_entra_no_repositorio():
    """Importação (design: os dados do original não entram neste repositório)."""
    assert "*.db" in (RAIZ / ".gitignore").read_text(encoding="utf-8").split()
