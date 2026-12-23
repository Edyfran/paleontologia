#!/usr/bin/env python3
"""Trava de edição usada pelos agentes `codigo` e `testes`.

Modo "codigo": bloqueia testes, configuração de testes, .claude/ e spec.md.
Modo "so-testes": as ferramentas de arquivo só escrevem nos testes.

Sair com código 2 bloqueia a ação no Claude Code. A checagem de comandos de
terminal pega os casos comuns, mas não um script que grave o arquivo por conta
própria. A garantia de verdade é a conferência do diff no PR.
"""
import json
import re
import sys
from pathlib import Path

TESTES = re.compile(r"^(tests(/|$)|(.*/)?conftest\.py$|pytest\.ini$)")
PROTEGIDO = re.compile(r"^(\.claude(/|$)|openspec/.*spec\.md$)")
NO_COMANDO = re.compile(r"(^|[\s'\"=/])(tests(/|\b)|\.claude\b|conftest\.py|pytest\.ini|spec\.md)")
LEITURA = re.compile(
    r"^\s*(docker compose (exec|run)( -\S+)* \w+ )?(python3? -m )?"
    r"(pytest|cat|ls|head|tail|grep|rg|wc|ruff check|git (diff|log|show|status|add|commit))\b"
)


def bloquear(motivo):
    print(f"Bloqueado: {motivo}", file=sys.stderr)
    sys.exit(2)


def relativo(caminho):
    """Caminho a partir da raiz do repositório ou worktree que contém o arquivo."""
    caminho = Path(caminho).resolve()
    for pasta in caminho.parents:
        if (pasta / ".git").exists():
            return caminho.relative_to(pasta).as_posix()
    return caminho.as_posix()


def main():
    modo = sys.argv[1]
    dados = json.load(sys.stdin)
    entrada = dados["tool_input"]

    if dados["tool_name"] == "Bash":
        if modo != "codigo":
            return
        for trecho in re.split(r"&&|\|\||[;|\n]", entrada["command"]):
            if not NO_COMANDO.search(trecho):
                continue
            sem_erros = re.sub(r"2>&1|2>\s*/dev/null", "", trecho)
            if ">" in sem_erros or not LEITURA.search(trecho):
                bloquear("este agente só lê os testes. Se o teste está errado, abra uma contestação.")
        return

    caminho = relativo(entrada.get("file_path") or entrada["notebook_path"])
    eh_teste = bool(TESTES.search(caminho))
    if modo == "codigo" and (eh_teste or PROTEGIDO.search(caminho)):
        bloquear(f"{caminho} não pode ser alterado por este agente. Se o teste está errado, abra uma contestação.")
    if modo == "so-testes" and not eh_teste:
        bloquear(f"{caminho} não é teste. Este agente só escreve em tests/.")


try:
    main()
except Exception as erro:
    bloquear(f"a trava falhou ao ler a ação ({erro!r}).")
