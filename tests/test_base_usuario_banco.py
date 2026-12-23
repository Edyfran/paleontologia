"""Mudança add-base-django: requisito "Usuário do banco sem superpoderes".

Só lê o compose.yaml, o .env.exemplo e docker/banco/. A prova com contêineres
de verdade fica no GitHub Actions.
"""

import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "docker" / "banco"
SENHA_ADMIN = "POSTGRES_SENHA_ADMIN"


def servicos():
    texto = (RAIZ / "compose.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(texto)["services"]


def ambiente(servico):
    declarado = servicos()[servico].get("environment") or {}
    if isinstance(declarado, list):
        declarado = dict(item.partition("=")[::2] for item in declarado)
    return {nome: str(valor or "") for nome, valor in declarado.items()}


def usa(valor, variavel):
    """O valor do Compose é interpolado a partir da variável dada."""
    return re.search(rf"\$\{{?{variavel}(?![A-Z0-9_])", valor) is not None


def scripts():
    arquivos = [
        a
        for a in (PASTA.rglob("*") if PASTA.is_dir() else [])
        if a.is_file() and a.suffix in (".sh", ".sql")
    ]
    assert arquivos, "não há script de inicialização em docker/banco/"
    linhas = []
    for arquivo in arquivos:
        for linha in arquivo.read_text(encoding="utf-8").splitlines():
            if not linha.lstrip().startswith(("#", "--")):
                linhas.append(linha)
    return "\n".join(linhas).replace("\\\n", " ")


def test_senha_do_superusuario_e_outra_variavel():
    """Usuário do banco, cenário "Senha do superusuário": só o banco a recebe."""
    senha = ambiente("banco").get("POSTGRES_PASSWORD", "")

    assert usa(senha, SENHA_ADMIN), "a senha do superusuário não é outra variável"
    assert not usa(senha, "POSTGRES_PASSWORD")
    assert ":-" not in senha, "a senha do superusuário tem valor padrão"


def test_senha_do_superusuario_nao_chega_aos_outros_servicos():
    """Usuário do banco, "Senha do superusuário": `web` não a recebe."""
    assert usa(ambiente("banco").get("POSTGRES_PASSWORD", ""), SENHA_ADMIN)

    for nome in ("web", "nginx"):
        servico = servicos()[nome]
        assert SENHA_ADMIN not in yaml.safe_dump(servico), f"{nome} recebe a senha"
        # Um env_file entregaria o .env inteiro ao contêiner.
        assert not servico.get("env_file"), f"{nome} usa env_file"


def test_usuario_do_portal_no_web():
    """Usuário do banco, "Usuário do portal": o portal usa `POSTGRES_USER`."""
    web = ambiente("web")

    assert usa(web.get("POSTGRES_USER", ""), "POSTGRES_USER")
    assert usa(web.get("POSTGRES_PASSWORD", ""), "POSTGRES_PASSWORD")
    assert usa(ambiente("banco").get("POSTGRES_PASSWORD", ""), SENHA_ADMIN)


def test_usuario_do_portal_nao_e_o_superusuario_da_imagem():
    """Usuário do banco, "Usuário do portal": a imagem cria só o `postgres`."""
    banco = ambiente("banco")

    # A imagem faz superusuário quem estiver em POSTGRES_USER no contêiner, e
    # cria com esse dono o banco de POSTGRES_DB.
    assert banco.get("POSTGRES_USER", "postgres") == "postgres"
    assert not usa(banco.get("POSTGRES_DB", ""), "POSTGRES_DB")
    # O script precisa receber usuário, senha e nome do banco do portal.
    for variavel in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        assert any(usa(valor, variavel) for valor in banco.values()), (
            f"o serviço banco não recebe {variavel}"
        )


def test_usuario_do_portal_script_na_inicializacao():
    """Usuário do banco, "banco novo": o script de docker/banco/ é executado."""
    scripts()
    banco = servicos()["banco"]
    montado = False
    for volume in banco.get("volumes") or []:
        if isinstance(volume, dict):
            origem, destino = volume.get("source", ""), volume.get("target", "")
        else:
            origem, destino = (volume.split(":") + [""])[:2]
        montado |= origem.removeprefix("./").startswith("docker/banco") and (
            destino.startswith("/docker-entrypoint-initdb.d")
        )
    construcao = banco.get("build")
    na_imagem = construcao is not None and "docker/banco" in str(construcao)

    assert montado or na_imagem, "o script não chega a /docker-entrypoint-initdb.d"


def test_usuario_do_portal_criado_e_dono_do_banco():
    """Usuário do banco, "Usuário do portal": o script cria usuário e banco."""
    texto = scripts()

    assert re.search(r"CREATE\s+(ROLE|USER)\b|\bcreateuser\b", texto, re.I)
    assert re.search(
        r"CREATE\s+DATABASE\b[^;]*\bOWNER\b|\bcreatedb\b.*(\s-O\b|--owner)",
        texto,
        re.I,
    ), "o banco não é criado com o usuário do portal como dono"
    assert SENHA_ADMIN not in texto, "o script usa a senha do superusuário"
    assert not re.search(r"PASSWORD\s+'[^'$:%{]+'", texto), "senha escrita no script"


def test_usuario_do_portal_sem_superpoderes():
    """Usuário do banco: sem superusuário, sem criar bancos nem usuários."""
    texto = scripts()

    comandos = re.findall(r"(?:CREATE|ALTER)\s+(?:ROLE|USER)\b[^;]*", texto, re.I)
    for comando in comandos:
        assert not re.search(
            r"(?<![A-Z])(SUPERUSER|CREATEDB|CREATEROLE)\b", comando, re.I
        ), "o script dá superpoder ao usuário"
    for linha in texto.splitlines():
        if re.search(r"\bcreateuser\s", linha):
            assert not re.search(
                r"\s(-[a-zA-Z]*[sdr][a-zA-Z]*|--superuser|--createdb|--createrole)\b",
                linha,
            )
    assert not re.search(r"\bGRANT\s+(pg_|postgres\b)", texto, re.I)


def test_senha_do_superusuario_no_env_de_exemplo():
    """Usuário do banco, "Senha do superusuário": a variável é documentada vazia."""
    linhas = (RAIZ / ".env.exemplo").read_text(encoding="utf-8").splitlines()

    assert f"{SENHA_ADMIN}=" in linhas
