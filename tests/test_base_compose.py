"""Mudança add-base-django: requisito "Três contêineres". Só lê o compose.yaml."""

from pathlib import Path, PurePosixPath

import yaml
from django.conf import settings

RAIZ = Path(__file__).resolve().parent.parent


def ler_compose():
    return yaml.safe_load((RAIZ / "compose.yaml").read_text(encoding="utf-8"))


def volumes_nomeados(compose, servico):
    """Destinos, dentro do contêiner, dos volumes nomeados de um serviço."""
    declarados = compose.get("volumes") or {}
    destinos = []
    for volume in compose["services"][servico].get("volumes") or []:
        if isinstance(volume, dict):
            origem, destino = volume.get("source"), volume.get("target")
            if volume.get("type") != "volume":
                continue
        else:
            partes = volume.split(":")
            if len(partes) < 2:
                continue
            origem, destino = partes[0], partes[1]
        if origem in declarados:
            destinos.append(PurePosixPath(destino))
    return destinos


def test_tres_conteineres_servicos():
    """Requisito "Três contêineres", cenário "Serviços"."""
    servicos = ler_compose()["services"]

    assert set(servicos) == {"banco", "web", "nginx"}
    assert servicos["nginx"].get("ports"), "o nginx não publica porta"
    for nome in ("banco", "web"):
        assert not servicos[nome].get("ports"), f"{nome} publica porta"
    for nome, servico in servicos.items():
        assert servico.get("network_mode") != "host", f"{nome} usa a rede do servidor"


def test_tres_conteineres_dados_preservados_do_banco():
    """Requisito "Três contêineres", cenário "Dados preservados": banco."""
    destinos = volumes_nomeados(ler_compose(), "banco")

    dados = PurePosixPath("/var/lib/postgresql")
    assert any(d == dados or dados in d.parents for d in destinos), (
        "os dados do PostgreSQL não estão em um volume nomeado"
    )


def test_tres_conteineres_dados_preservados_dos_arquivos_enviados():
    """Requisito "Três contêineres", cenário "Dados preservados": arquivos enviados."""
    assert settings.MEDIA_ROOT, "MEDIA_ROOT não está definido"
    pasta = Path(settings.MEDIA_ROOT)
    destinos = volumes_nomeados(ler_compose(), "web")

    if pasta.is_relative_to(RAIZ):
        # Dentro da imagem o projeto pode estar em outra pasta: compara o final.
        final = pasta.relative_to(RAIZ).parts
        guardado = (
            any(d.parts[-len(final) :] == final for d in destinos) if final else False
        )
    else:
        caminho = PurePosixPath(pasta.as_posix())
        guardado = any(d == caminho or d in caminho.parents for d in destinos)

    assert guardado, (
        "a pasta dos arquivos enviados não está em um volume nomeado do web"
    )
