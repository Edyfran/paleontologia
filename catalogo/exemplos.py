"""Os artesãos inventados de `carregar_exemplos` e as fotos deles."""

import io
import random

from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

# As cores do catálogo, pelo nome que a categoria usa.
CORES = {
    "terracota": "#a5533a",
    "ocre": "#d9a441",
    "verde": "#55604a",
    "azul": "#2f6f82",
    "roxo": "#7a3f63",
}
AREIA = "#e9e2d0"
ESCURO = "#1c1a17"

# (nome, cor, técnicas, os dois artesãos)
CATEGORIAS = (
    (
        "Têxtil",
        "terracota",
        "Crochê, Macramê, Bordado, Costura, Tricô",
        ("Ana Exemplo Mandacaru", "Bento Exemplo Juazeiro"),
    ),
    (
        "Escultura e Modelagem",
        "ocre",
        "Barro, Argila, Madeira, Biscuit",
        ("Clara Exemplo Umbuzeiro", "Davi Exemplo Xiquexique"),
    ),
    (
        "Reciclagem e Metais",
        "verde",
        "Reaproveitamento, Latas, Ferro, Arame",
        ("Elisa Exemplo Aroeira", "Fábio Exemplo Catingueira"),
    ),
    (
        "Artes Visuais",
        "azul",
        "Pintura, Desenho, Xilogravura, Mosaico",
        ("Gabi Exemplo Carnaúba", "Hugo Exemplo Oiticica"),
    ),
    (
        "Fibras Naturais",
        "roxo",
        "Palha, Cipó, Sisal, Cestaria",
        ("Iara Exemplo Macambira", "João Exemplo Angico"),
    ),
)

DESCRICAO = (
    "Artesão de exemplo, inventado para testar o portal. Trabalha com {tecnicas} "
    "e faz peças sob encomenda."
)


def usuario(numero):
    return f"exemplo-catalogo-{numero:02}"


def contato(numero):
    """O perfil de exemplo: telefone que não é de ninguém e e-mail reservado."""
    telefone = f"(83) 90000-{numero:04}"
    return {
        "telefone": telefone,
        "whatsapp": telefone,
        "email_publico": f"{usuario(numero)}@example.com",
        "redes": [f"https://example.com/exemplo{numero:02}"],
        "cidade": "Sousa - PB",
    }


def _escrever(desenho, largura, altura):
    """A palavra EXEMPLO em uma tarja, na parte de baixo."""
    fonte = ImageFont.load_default(size=largura // 8)
    topo = altura - largura // 5
    desenho.rectangle((0, topo, largura, topo + largura // 7), fill=AREIA)
    meio = (largura / 2, topo + largura / 14)
    desenho.text(meio, "EXEMPLO", font=fonte, fill=ESCURO, anchor="mm")


def _como_arquivo(imagem):
    saida = io.BytesIO()
    imagem.save(saida, "PNG")
    return ContentFile(saida.getvalue())


def avatar(cor):
    """Cabeça e ombros, sem rosto, no fundo da cor da categoria."""
    imagem = Image.new("RGB", (1200, 1500), CORES[cor])
    desenho = ImageDraw.Draw(imagem)
    desenho.ellipse((390, 250, 810, 720), fill=AREIA)
    desenho.ellipse((170, 790, 1030, 1900), fill=AREIA)
    _escrever(desenho, 1200, 1500)
    return _como_arquivo(imagem)


def produto(semente):
    """Um padrão geométrico. Sementes diferentes dão desenhos diferentes."""
    sorteio = random.Random(semente)
    fundo, *tintas = sorteio.sample([*CORES.values(), AREIA], 4)
    imagem = Image.new("RGB", (1200, 1000), fundo)
    desenho = ImageDraw.Draw(imagem)
    forma = semente % 3
    passo = sorteio.choice((150, 200, 250))
    for linha, y in enumerate(range(0, 1000, passo)):
        for coluna, x in enumerate(range(0, 1200, passo)):
            tinta = tintas[(linha + coluna) % len(tintas)]
            caixa = (x + 12, y + 12, x + passo - 12, y + passo - 12)
            if forma == 0:
                desenho.ellipse(caixa, fill=tinta)
            elif forma == 1:
                pontas = [(x, y + passo), (x + passo / 2, y), (x + passo, y + passo)]
                desenho.polygon(pontas, fill=tinta)
            else:
                desenho.rectangle(caixa, fill=tinta)
                desenho.line(caixa, fill=fundo, width=20)
    _escrever(desenho, 1200, 1000)
    return _como_arquivo(imagem)
