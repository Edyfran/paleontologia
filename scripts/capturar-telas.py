"""
Tira screenshots das páginas em 375, 768 e 1440 px e lista erros do console.
Uso (com o servidor rodando em outra janela: npm run dev):
    python scripts/capturar-telas.py               # todas as páginas
    python scripts/capturar-telas.py / /acoes      # só algumas
As imagens vão para a pasta telas/.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:4321"
LARGURAS = {"celular": 375, "tablet": 768, "desktop": 1440}
PAGINAS = sys.argv[1:] or [
    "/", "/sobre", "/subprojetos", "/subprojetos/educacao-patrimonial", "/acoes",
    "/acoes/2026-11-oficina-pegada-fossil", "/equipe", "/visite-o-vale",
    "/catalogo-artesaos", "/contato", "/en", "/404",
]
FULL = "--viewport" not in sys.argv

saida = Path("telas")
saida.mkdir(exist_ok=True)

with sync_playwright() as p:
    nav = p.chromium.launch(headless=True)
    for nome, largura in LARGURAS.items():
        ctx = nav.new_context(viewport={"width": largura, "height": 860}, device_scale_factor=1)
        pagina = ctx.new_page()
        erros = []
        pagina.on("console", lambda m: m.type == "error" and erros.append(m.text))
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        for caminho in [c for c in PAGINAS if c.startswith("/")]:
            pagina.goto(BASE + caminho)
            pagina.wait_for_load_state("networkidle")
            pagina.wait_for_timeout(300)
            larg_doc = pagina.evaluate("document.documentElement.scrollWidth")
            arquivo = saida / f"{(caminho.strip('/') or 'inicio').replace('/', '_')}--{nome}.png"
            pagina.screenshot(path=str(arquivo), full_page=FULL)
            aviso = f"  ROLAGEM HORIZONTAL: {larg_doc}px" if larg_doc > largura else ""
            print(f"{nome:8} {caminho:45} ok{aviso}")
        for e in erros:
            print(f"  ERRO no console ({nome}): {e}")
        ctx.close()
    nav.close()
