"""Os dez artesãos inventados e o perfil que espera aprovação."""

import uuid

from django.contrib.contenttypes.models import ContentType

from aprovacao.models import Envio
from catalogo import imagens, servicos
from catalogo.models import Categoria, Portfolio
from contas.models import Perfil, Secao, Vinculo

from . import desenhos
from .comum import conta_de_exemplo, contato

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


TOTAL = sum(len(nomes) for *_, nomes in CATEGORIAS)


def usuario(numero):
    return f"exemplo-catalogo-{numero:02}"


def usuarios():
    return [usuario(n) for n in range(1, TOTAL + 1)]


def perfil(numero):
    dados = contato(numero)
    return dados | {
        "whatsapp": dados["telefone"],
        "email_publico": f"{usuario(numero)}@example.com",
        "cidade": "Sousa - PB",
    }


def _categoria(nome, cor, tecnicas):
    """A que já existe fica como está."""
    existente = Categoria.objects.filter(nome__iexact=nome).first()
    return existente or Categoria.objects.create(
        nome=nome, cor=cor, tecnicas=tecnicas, slug=servicos.slug_livre(nome)
    )


def primeira_categoria():
    return _categoria(*CATEGORIAS[0][:3])


def _criar(numero, nome, categoria, tecnicas, conta, arquivos):
    vinculo = Vinculo.objects.create(
        usuario=conta,
        papel=Vinculo.Papel.ARTESAO,
        secao=Secao.objects.get(slug=servicos.SECAO),
    )
    Perfil.objects.create(vinculo=vinculo, nome_publico=nome, **perfil(numero))
    portfolio = Portfolio.objects.create(
        vinculo=vinculo,
        categoria=categoria,
        descricao=DESCRICAO.format(tecnicas=tecnicas.lower()),
    )

    def gravar(desenho):
        # O mesmo caminho das imagens enviadas, com a miniatura.
        par = imagens.processar(desenho, miniatura=True)
        pk = str(uuid.uuid4())
        arquivos.gravar_no_portfolio(portfolio, pk, par)
        return pk

    portfolio.foto = gravar(desenhos.avatar(categoria.cor))
    portfolio.imagens = [
        {
            "id": gravar(desenhos.produto(numero * 3 + n)),
            "descricao": f"Peça de exemplo {n + 1}",
        }
        for n in range(3)
    ]
    portfolio.save(update_fields=["foto", "imagens"])


def carregar(arquivos, avisar):
    """Cria o que faltar. Devolve quantos artesãos foram criados."""
    criados = numero = 0
    for nome_da_categoria, cor, tecnicas, nomes in CATEGORIAS:
        categoria = _categoria(nome_da_categoria, cor, tecnicas)
        for nome in nomes:
            numero += 1
            conta, preencher = conta_de_exemplo(usuario(numero), avisar)
            if preencher:
                _criar(numero, nome, categoria, tecnicas, conta, arquivos)
                criados += 1
    return criados


def enviar_perfil_de_teste(conta):
    """O perfil da conta `teste-artesao`, esperando aprovação.

    Gravado direto, sem o serviço: o registro de atividades é de ações de pessoas.
    """
    vinculo = Vinculo.objects.filter(usuario=conta, papel=Vinculo.Papel.ARTESAO)
    alvo = Perfil.objects.filter(vinculo__in=vinculo, nome_publico="").first()
    if alvo is None:
        return
    tipo = ContentType.objects.get_for_model(Perfil)
    if Envio.objects.filter(autor=conta, tipo=tipo, alvo_id=alvo.pk).exists():
        return
    numero = 103
    dados = contato(numero) | {
        "nome_publico": "Artesã de Teste Exemplo",
        "apresentacao": "Perfil inventado para testar a fila de aprovação.",
        "whatsapp": contato(numero)["telefone"],
        "email_publico": "teste-artesao@example.com",
        "cidade": "Sousa - PB",
    }
    Envio.objects.create(autor=conta, secao=vinculo.get().secao, alvo=alvo, dados=dados)
